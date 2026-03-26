import { useState } from 'react'
import TaskCard from './TaskCard'

const CATEGORY_COLORS = {
  'Entwässerungseinbauten': '#6366f1',
  'Gehölzpflege': '#10b981',
  'Heckenpflege': '#22d3ee',
  'Rasenpflege': '#84cc16',
  'Laubarbeiten': '#f59e0b',
  'Beetpflege': '#ec4899',
  'Spielplatzpflege': '#f97316',
  'Reinigungsarbeiten': '#8b5cf6',
  'Allgemein': '#64748b',
  'Sonstige': '#64748b',
}

export default function CategorySection({ category, tasks, checkedTasks, onToggleTask }) {
  const [collapsed, setCollapsed] = useState(false)
  const color = CATEGORY_COLORS[category] || '#64748b'
  const checkedInCat = tasks.filter(t => checkedTasks.has(t.id)).length

  return (
    <div className="mb-5">
      {/* Category Header */}
      <button
        className="w-full flex items-center gap-2 mb-2.5 pl-1 group"
        onClick={() => setCollapsed(!collapsed)}
      >
        <span className="w-1 h-5 rounded-full shrink-0" style={{ backgroundColor: color }} />
        <span className="text-xs font-bold uppercase tracking-wider text-slate-400 group-hover:text-slate-300 transition-colors">
          {category}
        </span>
        <span className="text-xs text-slate-600 font-medium">
          {checkedInCat > 0 && <span className="text-emerald-500">{checkedInCat}/</span>}
          {tasks.length}
        </span>
        <svg
          className={`w-4 h-4 text-slate-600 ml-auto transition-transform duration-200 ${collapsed ? '-rotate-90' : 'rotate-0'}`}
          fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {/* Tasks */}
      {!collapsed && (
        <div className="flex flex-col gap-2.5">
          {tasks.map(task => (
            <TaskCard
              key={task.id}
              task={task}
              isSelected={checkedTasks.has(task.id)}
              onToggle={() => onToggleTask(task.id)}
            />
          ))}
        </div>
      )}
    </div>
  )
}
