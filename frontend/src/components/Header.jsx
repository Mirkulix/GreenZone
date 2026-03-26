import { useState } from 'react'

export default function Header({ workerName, setWorkerName, checkedCount, totalTasks, hasProperty, hasCustomer, onLogout }) {
  const [showInput, setShowInput] = useState(false)
  const [showMenu, setShowMenu] = useState(false)
  const initials = workerName ? workerName.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2) : '??'

  const statusText = hasProperty
    ? `${checkedCount} / ${totalTasks} erledigt`
    : hasCustomer
      ? 'Liegenschaft wählen'
      : 'Kunde wählen'

  const progressPct = totalTasks > 0 ? (checkedCount / totalTasks) * 100 : 0

  return (
    <header className="header-bar">
      <div className="flex justify-between items-center mb-4">
        <div>
          <p className="text-emerald-400 text-[11px] font-bold uppercase tracking-[0.2em] mb-1 font-[Outfit] flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            Gartenpflege
          </p>
          <h1 className="text-2xl font-bold font-[Outfit] text-white tracking-tight">
            {workerName ? `Moin, ${workerName.split(' ')[0]}!` : 'Moin!'}
          </h1>
        </div>
        <div className="relative">
          <div
            className="w-11 h-11 bg-white/5 border border-white/10 rounded-full flex items-center justify-center font-semibold text-sm backdrop-blur-md cursor-pointer hover:bg-white/10 transition-colors"
            onClick={() => setShowMenu(!showMenu)}
            title={workerName}
          >
            {initials}
          </div>
          {showMenu && (
            <div className="worker-menu">
              <div className="worker-menu-name">{workerName}</div>
              <button className="worker-menu-item" onClick={() => { setShowInput(!showInput); setShowMenu(false) }}>
                ✏️ Name aendern
              </button>
              {onLogout && (
                <button className="worker-menu-item worker-menu-logout" onClick={() => { onLogout(); setShowMenu(false) }}>
                  🚪 Abmelden
                </button>
              )}
            </div>
          )}
        </div>
      </div>

      {showInput && (
        <input
          type="text"
          className="w-full p-3 mb-3 rounded-xl border border-white/10 bg-white/5 text-white outline-none focus:border-emerald-500/50 focus:bg-white/8 transition-all text-sm placeholder-slate-500"
          placeholder="Dein Name eingeben..."
          value={workerName}
          onChange={(e) => setWorkerName(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && workerName.trim()) setShowInput(false) }}
        />
      )}

      {/* Status bar */}
      <div className="flex items-center gap-3">
        <div className="status-pill">
          <span className={`w-2 h-2 rounded-full ${hasProperty ? 'bg-emerald-400' : 'bg-slate-500'}`} />
          <span>{statusText}</span>
        </div>
        {hasProperty && totalTasks > 0 && (
          <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
            <div
              className="h-full bg-emerald-500 rounded-full transition-all duration-500"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        )}
      </div>
    </header>
  )
}
