export const formatKes = (amount) =>
  `KES ${Number(amount).toLocaleString('en-KE', { maximumFractionDigits: 2 })}`

/** "20 x 90kg bag", or "1 crate" when there is only one. */
export function describeAmount({ quantity, unit }) {
  const number = Number(quantity).toLocaleString('en-KE', { maximumFractionDigits: 2 })
  return Number(quantity) === 1 ? `1 ${unit}` : `${number} x ${unit}`
}

/** The first message to the person who posted it, ready to edit and send. */
export function openingMessage(listing) {
  const amount = `${listing.crop} (${describeAmount(listing)}, ${listing.location})`
  return listing.kind === 'sell'
    ? `Hello, is your ${amount} still available?`
    : `Hello, I saw you are looking for ${amount}. I may have some.`
}

/** Whole days until a listing stops showing. The API sends UTC without saying so. */
export function daysLeft(listing, now = Date.now()) {
  const stamp = /Z|[+-]\d\d:\d\d$/.test(listing.expires_at)
    ? listing.expires_at
    : `${listing.expires_at}Z`
  return Math.max(0, Math.ceil((Date.parse(stamp) - now) / 86_400_000))
}
