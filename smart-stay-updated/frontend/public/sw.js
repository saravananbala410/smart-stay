// Keep authenticated pages, API responses and tenant files out of service-worker storage.
self.addEventListener('fetch', event => {
  if (event.request.mode !== 'navigate') return
  const { pathname } = new URL(event.request.url)
  if (/^\/(?:api|auth|uploads|assets)(?:\/|$)/.test(pathname)) return
  event.respondWith(fetch(event.request).catch(() => new Response(
    '<!doctype html><html lang="en"><meta charset="UTF-8"><meta name="viewport" content="width=device-width"><title>Smart Stay</title><main style="font:1rem system-ui;max-width:28rem;margin:4rem auto;padding:1rem"><h1>You’re offline</h1><p>Reconnect to view or update your property records.</p><button onclick="location.reload()">Try again</button></main></html>',
    { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } },
  )))
})
