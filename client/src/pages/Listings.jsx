import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Flag, Loader2, MapPin, MessageSquare, Plus, Store } from 'lucide-react'
import { ListingForm } from '../components/ListingForm'
import { MarketTabs } from '../components/MarketTabs'
import { ReportModal } from '../components/ReportModal'
import { apiRequest, API_ENDPOINTS } from '../config/api'
import { useAuth } from '../hooks/useAuth'
import { daysLeft, describeAmount, formatKes, openingMessage } from '../utils/listings'

const VIEWS = [
  ['', 'All'],
  ['sell', 'For sale'],
  ['buy', 'Wanted'],
  ['mine', 'Mine'],
]

const EMPTY = {
  '': 'Nothing on the market yet. Post what you have, or what you need.',
  sell: 'Nobody is selling right now.',
  buy: 'No buyers are looking right now.',
  mine: 'You have not posted anything yet.',
}

const filterClass =
  'mt-1 w-full px-3 py-2.5 text-sm border border-gray-300 dark:border-slate-600 dark:bg-slate-800 text-gray-900 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500/40'

export function Listings() {
  const { user } = useAuth()
  const [view, setView] = useState('')
  const [crop, setCrop] = useState('')
  const [location, setLocation] = useState('')
  const [page, setPage] = useState(1)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [form, setForm] = useState(null)
  const [reporting, setReporting] = useState(null)

  const load = useCallback(
    async (isStale = () => false) => {
      const params = new URLSearchParams({ page: String(page) })
      if (view === 'mine') params.set('mine', '1')
      else if (view) params.set('kind', view)
      if (crop.trim()) params.set('crop', crop.trim())
      if (location.trim()) params.set('location', location.trim())
      try {
        const data = await apiRequest(`${API_ENDPOINTS.listings.list}?${params}`)
        if (isStale()) return
        setResult(data)
        setError(null)
      } catch (err) {
        if (!isStale()) setError(err.message || 'Could not load the market')
      }
    },
    [page, view, crop, location]
  )

  // The pause keeps typing in a filter from sending a request for every letter.
  useEffect(() => {
    let stale = false
    const timer = setTimeout(() => load(() => stale), 250)
    return () => {
      stale = true
      clearTimeout(timer)
    }
  }, [load])

  const act = async (listing, url, method, question) => {
    if (question && !window.confirm(question)) return
    try {
      await apiRequest(url, { method })
      await load()
    } catch (err) {
      setError(err.message || `Could not change the ${listing.crop} listing`)
    }
  }

  const filter = (set) => (e) => {
    setPage(1)
    set(e.target.value)
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-slate-900 pb-24">
      <header className="sticky top-0 z-40 bg-white dark:bg-slate-900 border-b border-gray-100 dark:border-slate-800 px-4 py-3 flex items-center justify-between gap-3">
        <h1 className="font-bold text-lg text-gray-900 flex items-center gap-2">
          <Store size={20} className="text-green-600" aria-hidden="true" />
          Market
        </h1>
        <button
          type="button"
          onClick={() => setForm('new')}
          className="flex items-center gap-1.5 min-h-10 bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-3 rounded-xl transition-colors"
        >
          <Plus size={16} aria-hidden="true" />
          Post listing
        </button>
      </header>
      <MarketTabs />

      <div className="px-4 pt-4 flex gap-2 overflow-x-auto" role="group" aria-label="Show">
        {VIEWS.map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={view === value}
            onClick={() => {
              setPage(1)
              setView(value)
              setResult(null)
            }}
            className={`shrink-0 min-h-10 rounded-full px-4 text-sm font-medium border ${
              view === value
                ? 'border-green-600 bg-green-50 text-green-800 dark:bg-green-900/40 dark:text-green-200'
                : 'border-gray-300 dark:border-slate-600 text-gray-700'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="px-4 py-4 grid grid-cols-2 gap-3 text-sm text-gray-700">
        <label>
          Crop
          <input value={crop} onChange={filter(setCrop)} className={filterClass} autoComplete="off" />
        </label>
        <label>
          Place
          <input value={location} onChange={filter(setLocation)} className={filterClass} autoComplete="off" />
        </label>
      </div>

      <div className="px-4 space-y-3 lg:grid lg:grid-cols-2 lg:gap-3 lg:space-y-0 lg:items-start">
        {error && (
          <p role="alert" className="text-red-700 bg-red-50 border border-red-200 rounded-lg px-3 py-2 text-sm lg:col-span-2">
            {error}
          </p>
        )}
        {!result && !error && (
          <div className="flex justify-center py-12 lg:col-span-2">
            <Loader2 className="w-6 h-6 text-green-600 animate-spin" aria-label="Loading" />
          </div>
        )}
        {result?.listings.length === 0 && (
          <p className="text-center py-14 text-gray-600 lg:col-span-2">
            {crop.trim() || location.trim() ? 'Nothing matches that search.' : EMPTY[view]}
          </p>
        )}
        {result?.listings.map((listing) => (
          <ListingCard
            key={listing.id}
            listing={listing}
            isOwn={user?.id === listing.user_id}
            onEdit={() => setForm(listing)}
            onReport={() => setReporting(listing.id)}
            onClose={() => act(listing, API_ENDPOINTS.listings.close(listing.id), 'POST')}
            onReopen={() => act(listing, API_ENDPOINTS.listings.reopen(listing.id), 'POST')}
            onDelete={() =>
              act(
                listing,
                API_ENDPOINTS.listings.byId(listing.id),
                'DELETE',
                `Delete your ${listing.crop} listing? This cannot be undone.`
              )
            }
          />
        ))}
      </div>

      {result && result.pages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-5 text-sm">
          <button
            type="button"
            onClick={() => setPage(page - 1)}
            disabled={page <= 1}
            className="min-h-10 px-3 rounded-lg border border-gray-300 dark:border-slate-600 text-gray-700 disabled:opacity-40"
          >
            Newer
          </button>
          <span className="text-gray-600">
            Page {page} of {result.pages}
          </span>
          <button
            type="button"
            onClick={() => setPage(page + 1)}
            disabled={page >= result.pages}
            className="min-h-10 px-3 rounded-lg border border-gray-300 dark:border-slate-600 text-gray-700 disabled:opacity-40"
          >
            Older
          </button>
        </div>
      )}

      {form && (
        <ListingForm
          listing={form === 'new' ? undefined : form}
          onClose={() => setForm(null)}
          onSaved={() => {
            setForm(null)
            load()
          }}
        />
      )}
      {reporting && (
        <ReportModal targetType="listing" targetId={reporting} onClose={() => setReporting(null)} />
      )}
    </div>
  )
}

const actionClass = 'min-h-10 rounded-lg px-3 text-sm font-medium'

function ListingCard({ listing, isOwn, onEdit, onReport, onClose, onReopen, onDelete }) {
  const left = daysLeft(listing)
  return (
    <article className="bg-white dark:bg-slate-800 rounded-2xl border border-gray-100 dark:border-slate-700 shadow-sm overflow-hidden">
      {listing.image_url && (
        <img
          src={listing.image_url}
          alt={`${listing.crop} from ${listing.location}`}
          loading="lazy"
          className="h-40 w-full object-cover"
        />
      )}
      <div className="p-4">
        <div className="flex items-start justify-between gap-3">
          <h2 className="min-w-0 break-words font-bold text-gray-900">{listing.crop}</h2>
          <span
            className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              listing.status !== 'open'
                ? 'bg-gray-200 text-gray-700 dark:bg-slate-700 dark:text-slate-200'
                : listing.kind === 'sell'
                  ? 'bg-green-100 text-green-800'
                  : 'bg-amber-100 text-amber-900'
            }`}
          >
            {listing.status === 'closed'
              ? 'Closed'
              : listing.status === 'expired'
                ? 'Expired'
                : listing.kind === 'sell'
                  ? 'For sale'
                  : 'Wanted'}
          </span>
        </div>
        <p className="mt-1 text-gray-900">
          {describeAmount(listing)}
          {listing.price ? (
            <>
              {' '}
              at <strong>{formatKes(listing.price)}</strong> each
            </>
          ) : (
            ', price to be agreed'
          )}
        </p>
        {listing.notes && (
          <p className="mt-2 whitespace-pre-line break-words text-sm text-gray-600">{listing.notes}</p>
        )}
        <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-600">
          <span className="flex items-center gap-1">
            <MapPin size={13} aria-hidden="true" />
            {listing.location}
          </span>
          <span>{isOwn ? 'You' : listing.username}</span>
          {isOwn && listing.status === 'open' && (
            <span>
              Shows for {left} more {left === 1 ? 'day' : 'days'}
            </span>
          )}
        </p>

        <div className="mt-3 flex flex-wrap gap-2">
          {isOwn ? (
            <>
              {listing.status === 'open' ? (
                <button type="button" onClick={onClose} className={`${actionClass} bg-green-600 text-white`}>
                  {listing.kind === 'sell' ? 'Mark as sold' : 'Mark as found'}
                </button>
              ) : (
                <button type="button" onClick={onReopen} className={`${actionClass} bg-green-600 text-white`}>
                  Post again
                </button>
              )}
              <button
                type="button"
                onClick={onEdit}
                className={`${actionClass} border border-gray-300 dark:border-slate-600 text-gray-700`}
              >
                Edit
              </button>
              <button type="button" onClick={onDelete} className={`${actionClass} text-red-600`}>
                Delete
              </button>
            </>
          ) : (
            <>
              <Link
                to={`/chat/${listing.user_id}`}
                state={{ draft: openingMessage(listing) }}
                className={`${actionClass} flex items-center gap-2 bg-green-600 text-white`}
              >
                <MessageSquare size={16} aria-hidden="true" />
                Message {listing.username}
              </Link>
              <button
                type="button"
                onClick={onReport}
                className={`${actionClass} flex items-center gap-1.5 text-gray-600`}
              >
                <Flag size={14} aria-hidden="true" />
                Report
              </button>
            </>
          )}
        </div>
      </div>
    </article>
  )
}
