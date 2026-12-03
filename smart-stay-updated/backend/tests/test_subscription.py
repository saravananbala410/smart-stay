import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class SubscriptionAndVerificationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.temp_db.close()
        from app.main import app
        from app.database import Base, get_db
        self.app = app
        self.engine = create_engine(f"sqlite:///{self.temp_db.name}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

        def override_get_db():
            session = self.Session()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")
        self.env = patch.dict(os.environ, {
            "PLATFORM_ADMIN_EMAILS": "owner@platform-example.com", "PLATFORM_UPI_ID": "platform@upi",
        })
        self.env.start()

    async def asyncTearDown(self):
        self.env.stop()
        await self.client.aclose()
        self.app.dependency_overrides.clear()
        self.engine.dispose()
        try:
            os.unlink(self.temp_db.name)
        except OSError:
            pass

    async def register(self, email):
        r = await self.client.post("/auth/register", json={
            "name": "Plan Stay", "owner_name": "Owner", "email": email, "password": "StrongPassword123!",
        })
        self.assertEqual(r.status_code, 201, r.text)
        return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["hostel_id"]

    def set_plan(self, hostel_id, plan, expires):
        from app import models
        with self.Session() as s:
            h = s.get(models.Hostel, hostel_id)
            h.subscription_plan, h.plan_expires_at = plan, expires
            s.commit()

    async def test_new_signup_gets_trial_then_free_plan_is_limited(self):
        headers, hid = await self.register("trial@example.com")
        me = (await self.client.get("/api/subscription/", headers=headers)).json()
        self.assertEqual(me["plan"], "pro")
        self.assertIsNotNone(me["expires_at"])

        # Trial expired -> free: payments locked, rooms capped at 5.
        self.set_plan(hid, "pro", datetime.utcnow() - timedelta(days=1))
        r = await self.client.get("/api/payments/", headers=headers)
        self.assertEqual(r.status_code, 402)
        self.assertIn("Basic", r.json()["detail"])
        self.assertEqual((await self.client.get("/api/reports/defaulters", headers=headers)).status_code, 402)
        for n in range(5):
            r = await self.client.post("/api/rooms/", headers=headers, json={
                "room_number": f"R{n}", "sharing_type": "2", "base_rent": 5000, "total_beds": 2})
            self.assertEqual(r.status_code, 201, r.text)
        r = await self.client.post("/api/rooms/", headers=headers, json={
            "room_number": "R9", "sharing_type": "2", "base_rent": 5000, "total_beds": 2})
        self.assertEqual(r.status_code, 402)

    async def test_basic_plan_allows_payments_but_not_reports(self):
        headers, hid = await self.register("basic@example.com")
        self.set_plan(hid, "basic", datetime.utcnow() + timedelta(days=10))
        self.assertEqual((await self.client.get("/api/payments/", headers=headers)).status_code, 200)
        self.assertEqual((await self.client.get("/api/reports/defaulters", headers=headers)).status_code, 402)
        self.assertEqual((await self.client.post("/api/payments/reminders/2026-08", headers=headers)).status_code, 402)

    async def test_purchase_and_platform_approval_activates_plan(self):
        headers, hid = await self.register("buyer@example.com")
        admin_headers, _ = await self.register("owner@platform-example.com")
        self.set_plan(hid, "free", None)

        quote = (await self.client.get("/api/subscription/quote?plan=basic&months=12", headers=headers)).json()
        self.assertEqual(quote["amount"], round(299 * 12 * 0.85))
        qr = await self.client.get(quote["qr_image_url"], headers=headers)
        self.assertEqual(qr.headers["content-type"], "image/png")

        r = await self.client.post("/api/subscription/payments", headers=headers,
                                   json={"plan": "basic", "months": 12, "reference": "UTR998877665544"})
        self.assertEqual(r.status_code, 201, r.text)
        pid = r.json()["sub_payment_id"]
        # A second pending purchase and a reused reference are both refused.
        r = await self.client.post("/api/subscription/payments", headers=headers,
                                   json={"plan": "pro", "months": 1, "reference": "UTR111122223333"})
        self.assertEqual(r.status_code, 409)

        # Hostel admins cannot approve their own payment.
        r = await self.client.patch(f"/api/platform/subscription-payments/{pid}", headers=headers, json={"status": "APPROVED"})
        self.assertEqual(r.status_code, 403)
        pending = (await self.client.get("/api/platform/subscription-payments?status=PENDING", headers=admin_headers)).json()
        self.assertEqual([p["sub_payment_id"] for p in pending], [pid])
        r = await self.client.patch(f"/api/platform/subscription-payments/{pid}", headers=admin_headers, json={"status": "APPROVED"})
        self.assertEqual(r.status_code, 200, r.text)

        me = (await self.client.get("/api/subscription/", headers=headers)).json()
        self.assertEqual(me["plan"], "basic")
        expires = datetime.fromisoformat(me["expires_at"])
        self.assertGreater(expires, datetime.utcnow() + timedelta(days=359))
        self.assertEqual((await self.client.get("/api/payments/", headers=headers)).status_code, 200)

    async def test_tenant_payment_shows_in_pending_list_with_reference_and_date(self):
        headers, _ = await self.register("pg@example.com")
        await self.client.patch("/api/dashboard/hostel-info?upi_id=pg%40upi&payment_due_day=5", headers=headers)
        room = (await self.client.post("/api/rooms/", headers=headers, json={
            "room_number": "A1", "sharing_type": "2", "base_rent": 6000, "total_beds": 2})).json()["room_id"]
        tenant = (await self.client.post("/api/tenants/", headers=headers, data={
            "room_id": str(room), "name": "Ravi", "phone": "9876543210",
            "aadhaar_number": "123456789012", "joining_date": date.today().replace(day=1).isoformat(),
        })).json()["tenant_id"]

        link = (await self.client.get(f"/api/payments/tenant-link/{tenant}", headers=headers)).json()
        self.assertIn("/t/", link["url"])
        self.assertIn("wa.me/919876543210", link["whatsapp_url"])
        pay_token = link["url"].rsplit("/", 1)[1]

        # Tenant opens their permanent link (no login) and pays.
        portal = (await self.client.get(f"/api/payments/tenant-portal/{pay_token}")).json()
        public = portal["public_token"]
        paid_on = (date.today() - timedelta(days=1)).isoformat()
        r = await self.client.post(f"/api/payments/payment-request/{public}/submit",
                                   json={"payer_reference": "412345678901", "paid_on": paid_on})
        self.assertEqual(r.status_code, 200, r.text)

        pending = (await self.client.get("/api/payments/pending-verifications", headers=headers)).json()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["tenant_name"], "Ravi")
        self.assertEqual(pending[0]["payer_reference"], "412345678901")
        self.assertEqual(pending[0]["paid_on"], paid_on)
        self.assertIsNotNone(pending[0]["submitted_at"])
        # Re-opening the permanent link returns the same submitted request, not a new one.
        again = (await self.client.get(f"/api/payments/tenant-portal/{pay_token}")).json()
        self.assertEqual(again["public_token"], public)

        r = await self.client.patch(f"/api/payments/payment-requests/{pending[0]['request_id']}/review",
                                    headers=headers, json={"status": "VERIFIED"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((await self.client.get("/api/payments/pending-verifications", headers=headers)).json(), [])
        txns = (await self.client.get("/api/payments/transactions", headers=headers)).json()
        self.assertEqual(txns[0]["transaction_id"], "412345678901")
        self.assertTrue(txns[0]["paid_at"].startswith(paid_on))
        self.assertEqual(txns[0]["source"], "UPI_REQUEST")

        done = (await self.client.get(f"/api/payments/tenant-portal/{pay_token}")).json()
        self.assertTrue(done["fully_paid"])

    async def test_reset_link_ignores_untrusted_origin(self):
        await self.register("reset@example.com")
        sent = {}

        def fake_send(to, token, origin=None):
            sent["origin"] = origin
            return True

        with patch("app.routers.hostels.email_is_configured", return_value=True), \
             patch("app.routers.hostels.send_reset_email", side_effect=fake_send), \
             patch.dict(os.environ, {"ALLOWED_ORIGINS": "https://app.example"}):
            await self.client.post("/auth/forgot-password", json={"email": "reset@example.com"},
                                   headers={"Origin": "https://evil.example"})
            self.assertIsNone(sent["origin"])
            await self.client.post("/auth/forgot-password", json={"email": "reset@example.com"},
                                   headers={"Origin": "https://app.example"})
            self.assertEqual(sent["origin"], "https://app.example")


if __name__ == "__main__":
    unittest.main()
