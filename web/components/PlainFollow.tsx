'use client'

import { useState } from 'react'

/** Для сравнения: обычная кнопка React. До гидрации нажатия теряются */
export function PlainFollow() {
  const [on, setOn] = useState(false)
  return <button onClick={() => setOn(!on)}>{on ? 'Вы подписаны' : 'Подписаться'}</button>
}
