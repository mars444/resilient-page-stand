import { notFound } from 'next/navigation'
import { cache } from 'react'

const API_URL = process.env.API_URL ?? 'http://api:8000/api/v1'

/** Срок один на весь рендер: cache() из React живёт в пределах одного запроса */
const deadline = cache(() => Date.now() + 1200)

export async function api<T>(path: string, ownMs: number): Promise<T> {
  const ms = Math.min(ownMs, deadline() - Date.now())
  if (ms < 150) throw new Error('Бюджет рендера исчерпан')
  const res = await fetch(API_URL + path, {
    cache: 'no-store', // страницы кэширует nginx, второй слой не нужен
    signal: AbortSignal.timeout(ms),
    headers: { 'X-Deadline-Ms': String(ms - 100) },
  })
  if (res.status === 404) notFound()
  if (!res.ok) throw new Error(`${path}: ${res.status}`)
  return res.json()
}

export type Post = { id: string; title: string; body: string; author_name: string }
export type Author = { id: number; name: string; followers: number }
export type CommentsBlock = {
  status: 'fresh' | 'stale' | 'unavailable'
  items: { id: number; author: string; text: string }[]
}
export const UNAVAILABLE: CommentsBlock = { status: 'unavailable', items: [] }
