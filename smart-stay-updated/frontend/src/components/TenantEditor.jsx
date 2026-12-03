import { useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import api from '../api/axios'
import { apiErrorMessage } from '../api/errors'
import { localDate } from '../dates'

const fields = [
  { name: 'name', label: 'Full name', type: 'text', maxLength: 100, autoComplete: 'name' },
  { name: 'phone', label: 'Phone', type: 'tel', autoComplete: 'tel' },
  { name: 'aadhaar_number', label: 'Aadhaar number', type: 'text', inputMode: 'numeric' },
  { name: 'emergency_contact', label: 'Emergency contact', type: 'tel', optional: true },
]

export default function TenantEditor({ tenant, onClose, onSaved }) {
  const dialog = useRef(null)
  const [form, setForm] = useState({
    room_id: tenant?.room?.room_id?.toString() ?? '',
    name: tenant?.name ?? '',
    phone: tenant?.phone ?? '',
    aadhaar_number: tenant?.aadhaar_number ?? '',
    emergency_contact: tenant?.emergency_contact ?? '',
    joining_date: tenant?.joining_date ?? localDate(),
  })
  const [rooms, setRooms] = useState(null)
  const [roomsError, setRoomsError] = useState('')
  const [roomAttempt, setRoomAttempt] = useState(0)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const element = dialog.current
    element.showModal()
    return () => element.close()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    api.get('/rooms/', { signal: controller.signal })
      .then(({ data }) => setRooms(data))
      .catch(err => {
        if (!controller.signal.aborted) setRoomsError(apiErrorMessage(err, 'Could not load rooms'))
      })
    return () => controller.abort()
  }, [roomAttempt])

  const currentRoom = tenant?.room
  const roomOptions = (rooms || (currentRoom ? [currentRoom] : [])).filter(room =>
    room.room_id === currentRoom?.room_id || tenant?.status === 'Vacated' || room.vacant_beds > 0
  )

  const updateField = event => setForm(previous => ({ ...previous, [event.target.name]: event.target.value }))
  const save = async event => {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      if (tenant) {
        const original = {
          room_id: currentRoom?.room_id?.toString() ?? '',
          name: tenant.name, phone: tenant.phone, aadhaar_number: tenant.aadhaar_number,
          emergency_contact: tenant.emergency_contact ?? '', joining_date: tenant.joining_date,
        }
        const changes = Object.fromEntries(Object.entries(form).filter(([key, value]) => value !== original[key]))
        if (changes.room_id) changes.room_id = Number(changes.room_id)
        if (Object.keys(changes).length) await api.patch(`/tenants/${tenant.tenant_id}`, changes)
      } else {
        const data = new FormData(event.currentTarget)
        for (const key of ['photo', 'aadhaar_pdf']) {
          if (!data.get(key)?.size) data.delete(key)
        }
        await api.post('/tenants/', data)
      }
      toast.success(tenant ? 'Tenant details saved' : 'Tenant added')
      onSaved()
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not save tenant details'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <dialog ref={dialog} className="tenant-dialog" aria-labelledby="tenant-editor-title"
      onCancel={event => { event.preventDefault(); if (!saving) onClose() }}>
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 sm:px-7">
        <h2 id="tenant-editor-title" className="text-lg font-bold text-slate-950">{tenant ? 'Edit tenant' : 'Add tenant'}</h2>
        <button type="button" onClick={onClose} disabled={saving} className="btn-icon" aria-label="Close tenant editor"><X size={20}/></button>
      </div>
      <form onSubmit={save} className="space-y-4 p-5 sm:p-7">
        <fieldset disabled={saving} className="grid min-w-0 gap-4 sm:grid-cols-2">
          {fields.map(({ name, label, optional, ...attributes }) => (
            <label key={name}>
              <span className="label">{label}{optional && ' (optional)'}</span>
              <input {...attributes} name={name} required={!optional} value={form[name]} onChange={updateField} className="input"/>
            </label>
          ))}
          <label>
            <span className="label">Joining date</span>
            <input type="date" name="joining_date" required value={form.joining_date}
              max={tenant?.vacated_date || undefined} onChange={updateField} className="input"/>
          </label>
          <label>
            <span className="label">Room</span>
            <select name="room_id" value={form.room_id} onChange={updateField} className="input"
              required={!tenant} disabled={!rooms}>
              <option value="" disabled={Boolean(currentRoom)}>{rooms ? 'Select a room' : (roomsError ? 'Rooms unavailable' : 'Loading rooms…')}</option>
              {roomOptions.map(room => (
                <option key={room.room_id} value={room.room_id}>
                  Room {room.room_number}{room.room_id === currentRoom?.room_id ? ' (current)' : ` · ${room.vacant_beds} free`}
                </option>
              ))}
            </select>
          </label>
          {roomsError ? (
            <p role="status" className="text-sm text-rose-700 sm:col-span-2">
              {roomsError}{' '}
              <button type="button" className="font-semibold underline" onClick={() => { setRoomsError(''); setRoomAttempt(attempt => attempt + 1) }}>Retry</button>
            </p>
          ) : rooms && !tenant && roomOptions.length === 0 ? (
            <p className="text-sm text-slate-600 sm:col-span-2">Add a room with a vacant bed to register a tenant.</p>
          ) : null}
          {!tenant && (
            <>
              <label className="min-w-0">
                <span className="label">Photo (optional)</span>
                <input name="photo" type="file" accept="image/jpeg,image/png,image/webp" className="file-input"/>
              </label>
              <label className="min-w-0">
                <span className="label">Aadhaar PDF (optional)</span>
                <input name="aadhaar_pdf" type="file" accept="application/pdf" className="file-input"/>
              </label>
            </>
          )}
        </fieldset>
        {error && <p role="alert" className="rounded-xl bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-ghost" onClick={onClose} disabled={saving}>Cancel</button>
          <button type="submit" className="btn-primary" disabled={saving || (!tenant && !roomOptions.length)}>
            {saving ? 'Saving…' : tenant ? 'Save changes' : 'Add tenant'}
          </button>
        </div>
      </form>
    </dialog>
  )
}
