/** Кнопка без onClick: нажатие обрабатывает скрипт из <head>, а без JS – обычная отправка формы */
export function Follow({ authorId }: { authorId: number }) {
  return (
    <form
      data-follow={authorId}
      data-state="off"
      method="post"
      action={`/api/v1/subscriptions/authors/${authorId}`}
      suppressHydrationWarning
    >
      <input type="hidden" name="want" value="on" />
      <button type="submit">
        <span className="off">Подписаться</span>
        <span className="on">Вы подписаны</span>
      </button>
    </form>
  )
}
