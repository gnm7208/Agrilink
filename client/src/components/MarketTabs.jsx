import React from 'react'
import { NavLink } from 'react-router-dom'

/** The two halves of the market: people trading, and what prices are doing. */
export function MarketTabs() {
  return (
    <nav aria-label="Market" className="flex gap-1 px-4 pt-3">
      {[
        ['/market', 'Buy and sell'],
        ['/market/prices', 'Prices'],
      ].map(([to, label]) => (
        <NavLink
          key={to}
          to={to}
          end
          className={({ isActive }) =>
            `flex-1 text-center text-sm font-medium px-3 py-2.5 rounded-xl transition-colors ${
              isActive
                ? 'bg-green-600 text-white'
                : 'bg-white dark:bg-slate-800 text-gray-700 border border-gray-200 dark:border-slate-700'
            }`
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
