import { useEffect, useState } from 'react'

type Health = { status: string; service: string }

function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/health')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<Health>
      })
      .then(setHealth)
      .catch((err: Error) => setError(err.message))
  }, [])

  return (
    <main style={{ fontFamily: 'sans-serif', padding: 24 }}>
      <h1>Money News</h1>
      <p>
        app-server:{' '}
        {error ? `연결 실패 (${error})` : health ? `${health.service} ${health.status}` : '확인 중…'}
      </p>
    </main>
  )
}

export default App
