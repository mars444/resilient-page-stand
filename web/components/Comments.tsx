'use client'

import { useCallback, useEffect, useState } from 'react'
import type { CommentsBlock } from '@/lib/api'

/** Комментарии из HTML. Не успели на сервере – браузер запрашивает их сам. */
export function Comments({ postId, initial }: { postId: string; initial: CommentsBlock }) {
  const [block, setBlock] = useState(initial)
  const [failed, setFailed] = useState(false)

  const load = useCallback(async () => {
    setFailed(false)
    // Первый запрос запускает фоновое обновление на сервере, второй забирает результат
    for (const pause of [0, 3000]) {
      await new Promise((done) => setTimeout(done, pause))
      try {
        const res = await fetch(`/api/v1/posts/${postId}/comments`, { signal: AbortSignal.timeout(3000) })
        const next: CommentsBlock = await res.json()
        if (res.ok && next.status !== 'unavailable') return setBlock(next)
      } catch {}
    }
    setFailed(true)
  }, [postId])

  useEffect(() => {
    if (initial.status === 'unavailable') void load()
  }, [initial.status, load])

  if (block.status !== 'unavailable')
    return (
      <ul data-comments={block.status}>
        {block.items.map((c) => (
          <li key={c.id}>
            <b>{c.author}</b>: {c.text}
          </li>
        ))}
      </ul>
    )
  if (failed)
    return (
      <p data-comments="failed">
        Комментарии не загрузились. <button onClick={load}>Повторить</button>
      </p>
    )
  return <p data-comments="unavailable">Загружаем комментарии</p>
}
