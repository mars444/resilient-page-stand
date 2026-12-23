import type { ReactNode } from 'react'
import { BOOT, FOLLOW } from '@/lib/head-scripts'
import { StandBar } from '@/components/StandBar'
import './globals.css'

export const metadata = { title: 'Стенд' }

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: BOOT + FOLLOW }} />
      </head>
      <body>
        <StandBar />
        {children}
      </body>
    </html>
  )
}
