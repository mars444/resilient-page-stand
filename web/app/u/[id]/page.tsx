import { api, type Author } from '@/lib/api'

export default async function ProfilePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  const author = await api<Author>(`/authors/${encodeURIComponent(id)}`, 500)
  return (
    <main>
      <h1>{author.name}</h1>
      <p>Подписчиков: {author.followers}</p>
      <form
        data-follow={author.id}
        data-state="off"
        method="post"
        action={`/api/v1/subscriptions/authors/${author.id}`}
        suppressHydrationWarning
      >
        <input type="hidden" name="want" value="on" />
        <button type="submit">
          <span className="off">Подписаться</span>
          <span className="on">Вы подписаны</span>
        </button>
      </form>
    </main>
  )
}
