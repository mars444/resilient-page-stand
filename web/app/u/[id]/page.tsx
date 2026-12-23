import { Follow } from '@/components/Follow'
import { api, postUrl, type Author } from '@/lib/api'

export default async function ProfilePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params
  const author = await api<Author>(`/authors/${encodeURIComponent(id)}`, 500)
  const posts = [author.id + 100, author.id + 200, author.id + 300]
  return (
    <main>
      <h1>{author.name}</h1>
      <p>Подписчиков: {author.followers}</p>
      <Follow authorId={author.id} />
      <h2>Посты</h2>
      <ul className="list">
        {posts.map((n) => (
          <li key={n}>
            <a href={postUrl(n)}>Пост {n}</a>
          </li>
        ))}
      </ul>
    </main>
  )
}
