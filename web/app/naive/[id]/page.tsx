import type { CommentsBlock, Post } from '@/lib/api'

const API_URL = process.env.API_URL ?? 'http://api:8000/api/v1'

/** Та же страница без сроков и запасных вариантов. Только для сравнения в замерах. */
export default async function NaivePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  const get = (path: string) => fetch(API_URL + path, { cache: 'no-store' }).then((r) => r.json())
  const [post, comments]: [Post, CommentsBlock] = await Promise.all([
    get(`/posts/${id}`),
    get(`/naive/posts/${id}/comments`),
  ])
  return (
    <main>
      <h1>{post.title}</h1>
      <p>{post.body}</p>
      <ul>{comments.items.map((c) => <li key={c.id}>{c.text}</li>)}</ul>
    </main>
  )
}
