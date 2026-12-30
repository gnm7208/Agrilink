import React, { useEffect, useState } from 'react'
import { ImagePlus, Loader2, X } from 'lucide-react'
import { apiRequest, API_ENDPOINTS } from '../config/api'
import { useImageUpload } from '../hooks/useImageUpload'
import { formatKes } from '../utils/listings'

const inputClass =
  'mt-1 w-full px-3 py-2.5 border border-gray-300 dark:border-slate-600 dark:bg-slate-900 text-gray-900 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500/40'

function Labelled({ label, children }) {
  return (
    <label className="block text-sm font-medium text-gray-700">
      {label}
      {children}
    </label>
  )
}

/** Post a new listing, or edit `listing` when one is given. */
export function ListingForm({ listing, onClose, onSaved }) {
  const [kind, setKind] = useState(listing?.kind ?? 'sell')
  const [values, setValues] = useState({
    crop: listing?.crop ?? '',
    quantity: listing ? String(listing.quantity) : '',
    unit: listing?.unit ?? '90kg bag',
    price: listing?.price ? String(listing.price) : '',
    location: listing?.location ?? '',
    notes: listing?.notes ?? '',
  })
  const [imageUrl, setImageUrl] = useState(listing?.image_url ?? null)
  const [reported, setReported] = useState([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const photo = useImageUpload()

  const field = (name) => ({
    value: values[name],
    onChange: (e) => setValues((old) => ({ ...old, [name]: e.target.value })),
    className: inputClass,
  })

  // What others say this crop fetches, so nobody has to guess a fair price.
  const crop = values.crop.trim()
  useEffect(() => {
    if (crop.length < 3) return undefined
    let stale = false
    const timer = setTimeout(async () => {
      const params = new URLSearchParams({ crop, per_page: '3' })
      const data = await apiRequest(`${API_ENDPOINTS.market.list}?${params}`).catch(() => null)
      if (!stale) setReported(data?.prices ?? [])
    }, 400)
    return () => {
      stale = true
      clearTimeout(timer)
    }
  }, [crop])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      const image_url = photo.file ? await photo.upload() : imageUrl
      const body = JSON.stringify({
        kind,
        crop,
        quantity: Number(values.quantity),
        unit: values.unit.trim(),
        price: values.price ? Number(values.price) : null,
        location: values.location.trim(),
        notes: values.notes.trim() || null,
        image_url,
      })
      const saved = listing
        ? await apiRequest(API_ENDPOINTS.listings.byId(listing.id), { method: 'PUT', body })
        : await apiRequest(API_ENDPOINTS.listings.list, { method: 'POST', body })
      onSaved(saved)
    } catch (err) {
      setError(err.message || 'Could not save the listing')
      setSaving(false)
    }
  }

  const shownPhoto = photo.preview ?? imageUrl

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="listing-form-title"
      onKeyDown={(e) => e.key === 'Escape' && !saving && onClose()}
      className="fixed inset-0 z-[60] overflow-y-auto bg-black/50 p-4"
    >
      <div className="mx-auto w-full max-w-md bg-white dark:bg-slate-800 rounded-2xl shadow-lg p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 id="listing-form-title" className="text-lg font-semibold text-gray-900">
            {listing ? 'Edit listing' : 'New listing'}
          </h2>
          <button
            type="button"
            aria-label="Close"
            onClick={onClose}
            className="p-2 -m-2 text-gray-500 hover:text-gray-700"
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {!listing && (
            <fieldset className="grid grid-cols-2 gap-2">
              <legend className="sr-only">Are you selling or buying?</legend>
              {[
                ['sell', 'I am selling'],
                ['buy', 'I want to buy'],
              ].map(([value, label], i) => (
                <label
                  key={value}
                  className={`flex items-center justify-center gap-2 rounded-lg border px-3 py-2.5 text-sm font-medium cursor-pointer has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-green-500 ${
                    kind === value
                      ? 'border-green-600 bg-green-600 text-white'
                      : 'border-gray-300 dark:border-slate-600 text-gray-700'
                  }`}
                >
                  <input
                    type="radio"
                    name="kind"
                    value={value}
                    checked={kind === value}
                    onChange={() => setKind(value)}
                    autoFocus={i === 0}
                    className="sr-only"
                  />
                  {label}
                </label>
              ))}
            </fieldset>
          )}

          <Labelled label="Crop or produce">
            <input {...field('crop')} required maxLength={60} autoComplete="off" />
          </Labelled>
          <div className="grid grid-cols-2 gap-3">
            <Labelled label="How many">
              <input {...field('quantity')} required type="number" min="0.01" step="any" />
            </Labelled>
            <Labelled label="Unit">
              <input {...field('unit')} required maxLength={40} />
            </Labelled>
          </div>
          <div>
            <Labelled label={`Price for one ${values.unit.trim() || 'unit'} (KES), if set`}>
              <input {...field('price')} type="number" min="0.01" step="any" />
            </Labelled>
            {crop.length >= 3 && reported.length > 0 && (
              <p className="mt-1.5 text-xs text-gray-600">
                Reported lately:{' '}
                {reported
                  .map((p) => `${p.crop} ${formatKes(p.price)} ${p.unit}, ${p.location}`)
                  .join('; ')}
              </p>
            )}
          </div>
          <Labelled label="Where">
            <input {...field('location')} required maxLength={100} />
          </Labelled>
          <Labelled label="Anything else (optional)">
            <textarea {...field('notes')} rows={2} maxLength={500} />
          </Labelled>

          <div>
            {shownPhoto && (
              <img
                src={shownPhoto}
                alt="Your chosen produce"
                className="mb-2 h-32 w-full rounded-lg object-cover"
              />
            )}
            <div className="flex gap-2">
              <label className="flex flex-1 items-center justify-center gap-2 rounded-lg border border-dashed border-gray-400 px-3 py-2.5 text-sm text-gray-700 cursor-pointer has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-green-500">
                <ImagePlus size={18} aria-hidden="true" />
                {shownPhoto ? 'Change photo' : 'Add a photo'}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={photo.handleFileSelect}
                  className="sr-only"
                />
              </label>
              {shownPhoto && (
                <button
                  type="button"
                  onClick={() => {
                    photo.clearFile()
                    setImageUrl(null)
                  }}
                  className="rounded-lg px-3 text-sm font-medium text-red-600"
                >
                  Remove
                </button>
              )}
            </div>
          </div>

          {(error || photo.error) && (
            <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2">
              {error || photo.error}
            </p>
          )}
          <button
            type="submit"
            disabled={saving}
            className="w-full min-h-11 bg-green-600 hover:bg-green-700 disabled:opacity-60 text-white font-medium text-sm rounded-lg flex items-center justify-center gap-2"
          >
            {saving && <Loader2 size={16} className="animate-spin" />}
            {saving ? 'Saving' : listing ? 'Save changes' : 'Post listing'}
          </button>
          {!listing && (
            <p className="text-xs text-gray-600">
              It shows for 30 days. People reach you through Agrilink chat.
            </p>
          )}
        </form>
      </div>
    </div>
  )
}
