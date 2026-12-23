import { cookies } from 'next/headers'
import { Follow } from '@/components/Follow'
import { PlainFollow } from '@/components/PlainFollow'
import { postUrl } from '@/lib/api'

const API_URL = process.env.API_URL ?? 'http://api:8000/api/v1'
const POSTS = [101, 102, 103, 104, 105]
const AUTHORS = [1, 2, 3, 4, 5]

type State = { comments: 'normal' | 'slow' | 'stuck' | 'off'; breaker: 'closed' | 'open' | 'half-open' }

async function standState(): Promise<State | null> {
  try {
    const res = await fetch(`${API_URL}/stand/state`, { cache: 'no-store', signal: AbortSignal.timeout(1500) })
    return res.ok ? await res.json() : null
  } catch {
    return null
  }
}

/** Переключатели – обычные формы: работают и тогда, когда React ещё не загрузился */
function Switch({ action, active, children }: { action: string; active: boolean; children: string }) {
  return (
    <form method="post" action={`/api/v1/stand/${action}`}>
      <button className={active ? 'active' : undefined} aria-pressed={active}>
        {children}
      </button>
    </form>
  )
}

export default async function Home() {
  const jar = await cookies()
  const slowJs = jar.get('slow_js')?.value === '1'
  const signed = jar.has('signed')
  const state = await standState()

  return (
    <main>
      <h1>Стенд: сайт при сбоях</h1>
      {!state && <p className="warn">FastAPI не отвечает. Посты, которые уже открывали, всё равно откроются из кэша.</p>}

      <section>
        <h2>1. Медленные комментарии</h2>
        <div className="row">
          <Switch action="comments/normal" active={state?.comments === 'normal'}>Отвечают быстро</Switch>
          <Switch action="comments/slow" active={state?.comments === 'slow'}>Тормозят</Switch>
          <Switch action="comments/stuck" active={state?.comments === 'stuck'}>Зависли</Switch>
        </div>
        <p>
          «Тормозят» – обычно около секунды, иногда больше трёх. «Зависли» – 10 секунд. Включите и откройте новый пост <a href="/api/v1/stand/new-post">с защитой</a> и{' '}
          <a href="/api/v1/stand/new-post?unsafe=1">без защиты</a>. Каждый раз откроется другой пост, которого нет в кэше.
          Время ответа видно в полоске сверху.
        </p>
        {state?.breaker === 'open' && <p className="warn">Предохранитель разомкнут: к комментариям сейчас не ходим.</p>}
      </section>

      <section>
        <h2>2. Кнопка «Подписаться»</h2>
        <div className="row">
          <Switch action="js/normal" active={!slowJs}>JS грузится сразу</Switch>
          <Switch action="js/slow" active={slowJs}>JS грузится 5 секунд</Switch>
        </div>
        <p>
          Включите «5 секунд» и сразу нажимайте обе кнопки. Стенд заодно войдёт за вас. Верхняя ответит мгновенно, нижняя молчит, пока не загрузится
          React.
        </p>
        <ul className="list">
          <li>
            Автор 9: форма и скрипт в head <Follow authorId={9} />
          </li>
          <li>
            Обычная кнопка на onClick <PlainFollow />
          </li>
        </ul>
        <div className="row">
          {signed ? (
            <>
              <span>Вы вошли, подписки сохраняются.</span>
              <form method="post" action="/api/v1/stand/logout"><button>Выйти</button></form>
            </>
          ) : (
            <span>
              Вы гость, кнопка отправит вас на вход. <a href="/api/v1/demo-login?next=/">Войти</a>
            </span>
          )}
        </div>
      </section>

      <section>
        <h2>Посты</h2>
        <ul className="list">
          {POSTS.map((n) => (
            <li key={n}>
              <a href={postUrl(n)}>Пост {n}</a> <a href={`/u/${n % 100}`}>Автор {n % 100}</a>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2>Авторы</h2>
        <ul className="list">
          {AUTHORS.map((n) => (
            <li key={n}>
              <a href={`/u/${n}`}>Автор {n}</a> <Follow authorId={n} />
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
