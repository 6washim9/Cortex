import './globals.css'

export const metadata = {
  title: 'Agent OS',
  description: 'Local-first AI agent operating system'
}

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
