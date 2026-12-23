'use client'

import { useEffect, useState } from 'react'

const CACHE: Record<string, string> = {
  HIT: 'из кэша nginx',
  STALE: 'из кэша nginx, старая копия',
  UPDATING: 'из кэша nginx, старая копия',
  MISS: 'не из кэша, отрендерил Next',
  EXPIRED: 'не из кэша, отрендерил Next',
  BYPASS: 'не из кэша, отрендерил Next',
}

const time = (ms: number) => (ms < 1000 ? `${Math.round(ms)} мс` : `${(ms / 1000).toFixed(1).replace('.', ',')} с`)

/** Полоска стенда: за сколько пришла страница, откуда она и когда заработал React */
export function StandBar() {
  const [info, setInfo] = useState<string[] | null>(null)

  useEffect(() => {
    const ready = performance.now()
    const [nav] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[]
    if (!nav) return
    const cache = nav.serverTiming.find((t) => t.name === 'cache')?.description ?? ''
    setInfo([
      `Ответ сервера: ${time(nav.responseStart - nav.requestStart)}`,
      CACHE[cache] ?? 'без кэша nginx',
      `React заработал через ${time(ready)}`,
    ])
  }, [])

  return (
    <nav className="bar">
      <a href="/">Стенд</a>
      <span>{info ? info.join(' · ') : 'React ещё загружается, обычные кнопки не отвечают'}</span>
    </nav>
  )
}
