export default function TaskCard({ task, isSelected, onToggle }) {
  const freqNum = task.soll_frequenz ? parseInt(task.soll_frequenz) || 0 : 0
  const progress = freqNum > 0 ? Math.min(task.done_count / freqNum, 1) : 0
  const isComplete = freqNum > 0 && task.done_count >= freqNum

  return (
    <div
      className={`task-card ${isSelected ? 'task-card--selected' : ''} ${isComplete ? 'task-card--complete' : ''}`}
      onClick={onToggle}
    >
      <div className="flex items-start gap-3">
        {/* Checkbox */}
        <div className={`task-checkbox ${isSelected ? 'task-checkbox--checked' : ''}`}>
          {isSelected && (
            <svg className="w-3.5 h-3.5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          )}
        </div>

        <div className="flex-1 min-w-0">
          {/* Title */}
          <div className={`text-[15px] font-semibold leading-tight transition-colors ${isSelected ? 'text-emerald-50' : 'text-slate-200'}`}>
            {task.title}
          </div>

          {/* Badges */}
          <div className="flex flex-wrap items-center gap-1.5 mt-2">
            {task.soll_frequenz && (
              <span className="badge badge--freq">
                {task.soll_frequenz}
              </span>
            )}
            <span className={`badge ${task.done_count > 0 ? 'badge--done' : 'badge--zero'}`}>
              {task.done_count}x erledigt
            </span>
          </div>

          {/* Anmerkung */}
          {task.anmerkung && (
            <div className="text-xs text-slate-500 mt-1.5 italic leading-relaxed truncate">
              {task.anmerkung}
            </div>
          )}
        </div>

        {/* Mini progress ring */}
        {freqNum > 0 && (
          <div className="shrink-0 mt-1">
            <svg className="w-9 h-9 -rotate-90" viewBox="0 0 36 36">
              <circle cx="18" cy="18" r="14" fill="none" stroke="rgba(255,255,255,0.05)" strokeWidth="3" />
              <circle
                cx="18" cy="18" r="14" fill="none"
                stroke={isComplete ? '#10b981' : '#6366f1'}
                strokeWidth="3"
                strokeDasharray={`${progress * 87.96} 87.96`}
                strokeLinecap="round"
                className="transition-all duration-500"
              />
            </svg>
            <div className="text-[9px] text-center text-slate-500 mt-0.5 font-medium">
              {task.done_count}/{freqNum}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
