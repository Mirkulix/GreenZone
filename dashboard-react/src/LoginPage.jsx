import { useState, useEffect, useRef } from 'react'
import { api } from './api'

export default function LoginPage({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [totpCode, setTotpCode] = useState('')
  const [needs2FA, setNeeds2FA] = useState(false)
  const [has2FA, setHas2FA] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const totpRef = useRef(null)

  // 2FA-Status wird nach Login-Versuch erkannt (per requires_2fa Response)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const data = await api.login(username, password, totpCode)
      if (data.requires_2fa) {
        setNeeds2FA(true)
        setLoading(false)
        setTimeout(() => totpRef.current?.focus(), 100)
        return
      }
      sessionStorage.setItem('dashboard_token', data.token)
      onLogin(data.username)
    } catch (err) {
      if (needs2FA) {
        setError('Ungültiger 2FA-Code')
        setTotpCode('')
      } else {
        setError('Benutzername oder Passwort falsch')
      }
    } finally {
      setLoading(false)
    }
  }

  const inputStyle = {
    width: '100%',
    padding: '0.6rem 0.75rem',
    borderRadius: 6,
    border: '1px solid var(--border)',
    background: 'var(--bg-input)',
    color: 'var(--text)',
    fontSize: '1rem',
    marginBottom: '1rem',
    boxSizing: 'border-box',
  }

  return (
    <div style={{
      minHeight: '100vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      background: 'var(--bg)',
    }}>
      <form onSubmit={handleSubmit} style={{
        background: 'var(--bg-card)',
        borderRadius: 12,
        padding: '2.5rem 2rem',
        width: 360,
        boxShadow: '0 8px 32px rgba(0,0,0,0.2)',
        border: '1px solid var(--border)',
      }}>
        <h1 style={{ color: 'var(--accent)', textAlign: 'center', marginBottom: 8, fontSize: '1.5rem' }}>
          GreenZone
        </h1>
        <p style={{ color: 'var(--text-muted)', textAlign: 'center', marginBottom: '1.5rem', fontSize: '0.875rem' }}>
          Dashboard Login
        </p>

        {error && (
          <div style={{
            background: '#7f1d1d',
            color: '#fca5a5',
            padding: '0.5rem 0.75rem',
            borderRadius: 6,
            marginBottom: '1rem',
            fontSize: '0.875rem',
          }}>{error}</div>
        )}

        {!needs2FA ? (
          <>
            <label style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', display: 'block', marginBottom: 4 }}>
              Benutzername
            </label>
            <input
              type="text"
              value={username}
              onChange={e => setUsername(e.target.value)}
              autoFocus
              required
              style={inputStyle}
            />

            <label style={{ color: 'var(--text-secondary)', fontSize: '0.875rem', display: 'block', marginBottom: 4 }}>
              Passwort
            </label>
            <input
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
              style={{ ...inputStyle, marginBottom: '1.5rem' }}
            />
          </>
        ) : (
          <>
            <div style={{
              textAlign: 'center',
              marginBottom: '1.5rem',
            }}>
              <div style={{
                width: 56, height: 56, borderRadius: '50%',
                background: '#065f46', display: 'flex', alignItems: 'center', justifyContent: 'center',
                margin: '0 auto 12px',
              }}>
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#10b981" strokeWidth="2">
                  <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                  <path d="M7 11V7a5 5 0 0110 0v4"/>
                </svg>
              </div>
              <div style={{ color: '#e5e7eb', fontSize: '1rem', fontWeight: 600, marginBottom: 4 }}>
                2FA-Verifizierung
              </div>
              <div style={{ color: '#9ca3af', fontSize: '0.8rem' }}>
                Geben Sie den Code aus Ihrer Authenticator-App ein
              </div>
            </div>

            <input
              ref={totpRef}
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              placeholder="000000"
              value={totpCode}
              onChange={e => {
                const v = e.target.value.replace(/\D/g, '').slice(0, 6)
                setTotpCode(v)
              }}
              required
              style={{
                ...inputStyle,
                textAlign: 'center',
                fontSize: '1.8rem',
                letterSpacing: '0.5em',
                fontFamily: 'monospace',
                marginBottom: '1.5rem',
              }}
            />

            <button
              type="button"
              onClick={() => { setNeeds2FA(false); setTotpCode(''); setError('') }}
              style={{
                background: 'none', border: 'none', color: '#9ca3af',
                fontSize: '0.8rem', cursor: 'pointer', display: 'block',
                margin: '-0.5rem auto 1rem', textDecoration: 'underline',
              }}
            >Zurück zum Login</button>
          </>
        )}

        <button
          type="submit"
          disabled={loading}
          style={{
            width: '100%',
            padding: '0.7rem',
            borderRadius: 6,
            border: 'none',
            background: loading ? '#065f46' : '#10b981',
            color: '#fff',
            fontSize: '1rem',
            fontWeight: 600,
            cursor: loading ? 'wait' : 'pointer',
          }}
        >
          {loading ? 'Prüfe...' : needs2FA ? 'Bestätigen' : 'Anmelden'}
        </button>
      </form>
    </div>
  )
}
