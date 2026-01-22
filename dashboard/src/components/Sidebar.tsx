'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'

const navItems = [
  { href: '/', label: 'Dashboard', icon: '🏠' },
  { href: '/workflows', label: 'Workflows', icon: '⚡' },
  { href: '/sessions', label: 'Recordings', icon: '🎬' },
]

export default function Sidebar() {
  const pathname = usePathname()

  return (
    <aside className="w-64 bg-black/20 backdrop-blur-sm border-r border-white/10 p-6">
      {/* Logo */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold gradient-text">Geodo</h1>
        <p className="text-xs text-gray-500 mt-1">Watch. Learn. Do.</p>
      </div>

      {/* Navigation */}
      <nav className="space-y-2">
        {navItems.map((item) => {
          const isActive = pathname === item.href
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 px-4 py-3 rounded-lg transition-all ${
                isActive
                  ? 'bg-primary/20 text-primary'
                  : 'text-gray-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
            </Link>
          )
        })}
      </nav>

      {/* Status */}
      <div className="mt-auto pt-8">
        <div className="bg-white/5 rounded-lg p-4">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full bg-green-500"></div>
            <span className="text-sm text-gray-400">Backend Connected</span>
          </div>
          <p className="text-xs text-gray-500 mt-2">localhost:8765</p>
        </div>
      </div>
    </aside>
  )
}
