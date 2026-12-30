import { describe, it, expect, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { Listings } from '../pages/Listings'
import { apiRequest } from '../config/api'
import { daysLeft, describeAmount, openingMessage } from '../utils/listings'

vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ user: { id: 1 } }) }))
vi.mock('../config/api', async (original) => ({ ...(await original()), apiRequest: vi.fn() }))

const maize = {
  id: 7,
  user_id: 2,
  username: 'wanjiru',
  kind: 'sell',
  crop: 'Maize',
  quantity: 20,
  unit: '90kg bag',
  price: 3200,
  location: 'Nakuru',
  notes: null,
  image_url: null,
  status: 'open',
  expires_at: '2027-01-30T00:00:00',
}

const answerWith = (...listings) =>
  apiRequest.mockImplementation(async (url) =>
    url.includes('market-prices') ? { prices: [] } : { listings, pages: 1, total: listings.length }
  )

describe('listing words', () => {
  it('describes amounts and opens the conversation', () => {
    expect(describeAmount(maize)).toBe('20 x 90kg bag')
    expect(describeAmount({ quantity: 1, unit: 'crate' })).toBe('1 crate')
    expect(openingMessage(maize)).toBe(
      'Hello, is your Maize (20 x 90kg bag, Nakuru) still available?'
    )
    expect(openingMessage({ ...maize, kind: 'buy' })).toContain('looking for Maize')
  })

  it('counts days in UTC, with or without a zone on the date', () => {
    const now = Date.parse('2027-01-20T00:00:00Z')
    expect(daysLeft(maize, now)).toBe(10)
    expect(daysLeft({ expires_at: '2027-01-30T00:00:00Z' }, now)).toBe(10)
    expect(daysLeft({ expires_at: '2027-01-01T00:00:00' }, now)).toBe(0)
  })
})

describe('Listings page', () => {
  beforeEach(() => {
    apiRequest.mockReset()
  })
  const open = () =>
    render(
      <MemoryRouter>
        <Listings />
      </MemoryRouter>
    )

  it("offers a message on someone else's listing, and no way to change it", async () => {
    answerWith(maize)
    open()
    const link = await screen.findByRole('link', { name: 'Message wanjiru' })
    expect(link).toHaveAttribute('href', '/chat/2')
    expect(screen.queryByRole('button', { name: 'Edit' })).toBeNull()
  })

  it('lets the owner mark a listing as sold', async () => {
    answerWith({ ...maize, user_id: 1 })
    open()
    fireEvent.click(await screen.findByRole('button', { name: 'Mark as sold' }))
    await waitFor(() =>
      expect(apiRequest).toHaveBeenCalledWith(expect.stringMatching(/listings\/7\/close$/), {
        method: 'POST',
      })
    )
  })

  it('sends numbers and leaves out an empty price', async () => {
    answerWith()
    open()
    await screen.findByText(/Nothing on the market yet/)
    fireEvent.click(screen.getByRole('button', { name: 'Post listing' }))
    const type = (label, value) =>
      fireEvent.change(screen.getByLabelText(label), { target: { value } })
    fireEvent.click(screen.getByLabelText('I want to buy'))
    type('Crop or produce', ' Beans ')
    type('How many', '5')
    type('Where', 'Eldoret')
    fireEvent.submit(screen.getByRole('dialog').querySelector('form'))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    const [, options] = apiRequest.mock.calls.find(([, o]) => o?.method === 'POST')
    expect(JSON.parse(options.body)).toEqual({
      kind: 'buy',
      crop: 'Beans',
      quantity: 5,
      unit: '90kg bag',
      price: null,
      location: 'Eldoret',
      notes: null,
      image_url: null,
    })
  })
})
