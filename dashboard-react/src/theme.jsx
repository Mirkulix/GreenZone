import { createContext, useContext, useState, useEffect } from 'react'

const ThemeContext = createContext({ theme: 'dark', toggle: () => {}, t: {} })

// Farbpaletten
const DARK = {
  bg: '#0a0e1a',
  bgCard: '#1f2937',
  bgDeep: '#111827',
  bgInput: '#111827',
  bgHover: '#1a2236',
  bgPopup: 'rgba(31,41,55,0.9)',
  border: '#374151',
  borderLight: '#1e293b',
  text: '#e5e7eb',
  textSecondary: '#d1d5db',
  textMuted: '#9ca3af',
  textDim: '#6b7280',
  textFaint: '#4b5563',
  accent: '#10b981',
  accentDark: '#065f46',
  accentBg: '#064e3b',
  blue: '#3b82f6',
  blueDark: '#1e3a5f',
  blueBg: '#1d4ed8',
  purple: '#8b5cf6',
  purpleBg: '#1e1b4b',
  yellow: '#f59e0b',
  yellowBg: '#422006',
  red: '#ef4444',
  redBg: '#7f1d1d',
  redText: '#fca5a5',
  greenText: '#6ee7b7',
  blueText: '#93c5fd',
  successBg: '#064e3b',
  errorBg: '#7f1d1d',
  infoBg: '#1e3a5f',
  warnBg: '#78350f',
  warnText: '#fbbf24',
  tableBg: '#1f2937',
  tableRowBorder: '#111827',
  badgeBg: (color) => color + '22',
}

const LIGHT = {
  bg: '#f1f5f9',
  bgCard: '#ffffff',
  bgDeep: '#f8fafc',
  bgInput: '#f1f5f9',
  bgHover: '#f8fafc',
  bgPopup: 'rgba(255,255,255,0.95)',
  border: '#e2e8f0',
  borderLight: '#f1f5f9',
  text: '#1e293b',
  textSecondary: '#334155',
  textMuted: '#64748b',
  textDim: '#94a3b8',
  textFaint: '#cbd5e1',
  accent: '#059669',
  accentDark: '#d1fae5',
  accentBg: '#ecfdf5',
  blue: '#2563eb',
  blueDark: '#dbeafe',
  blueBg: '#2563eb',
  purple: '#7c3aed',
  purpleBg: '#ede9fe',
  yellow: '#d97706',
  yellowBg: '#fef3c7',
  red: '#dc2626',
  redBg: '#fef2f2',
  redText: '#dc2626',
  greenText: '#059669',
  blueText: '#2563eb',
  successBg: '#ecfdf5',
  errorBg: '#fef2f2',
  infoBg: '#eff6ff',
  warnBg: '#fffbeb',
  warnText: '#d97706',
  tableBg: '#ffffff',
  tableRowBorder: '#f1f5f9',
  badgeBg: (color) => color + '18',
}

export function useTheme() {
  return useContext(ThemeContext)
}

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('gz_theme') || 'dark')

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('gz_theme', theme)
  }, [theme])

  const toggle = () => setTheme(t => t === 'dark' ? 'light' : 'dark')
  const t = theme === 'dark' ? DARK : LIGHT

  return (
    <ThemeContext.Provider value={{ theme, toggle, t }}>
      {children}
    </ThemeContext.Provider>
  )
}
