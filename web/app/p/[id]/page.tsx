import { Comments } from '@/components/Comments'
import { api, UNAVAILABLE, type Author, type CommentsBlock, type Post } from '@/lib/api'

type Props = { params: Promise<{ id: string }> }

export default async function PostPage({ params }: Props) {
  const { id } = await params
  // Все три запроса стартуют сразу, по id поста
  const author = api<Author>(`/posts/${id}/author`, 500).catch(() => null)
  const comments = api<CommentsBlock>(`/posts/${id}/comments`, 700).catch(() => UNAVAILABLE)
  const post = await api<Post>(`/posts/${id}`, 800) // без поста страницы нет: ошибка уходит в nginx
  const [who, block] = [await author, await comments]
  return (
    <main>
      <h1>{post.title}</h1>
      <p>{who ? <a href={`/u/${who.id}`}>{who.name}</a> : post.author_name}</p>
      <p>{post.body}</p>
      <Comments postId={post.id} initial={block} />
    </main>
  )
}
