import { useMemo } from 'react'
import CategorySection from './CategorySection'
import PhotoCapture from './PhotoCapture'
import MailNotify from './MailNotify'

export default function TasksPage({
  customers, properties, tasks,
  customer, property, loading,
  checkedTasks, generalNote,
  onCustomerChange, onPropertyChange,
  onToggleTask, onNoteChange, onSubmit,
  workerName,
  photos, setPhotos
}) {
  const groupedTasks = useMemo(() => {
    return tasks.reduce((acc, task) => {
      const cat = task.kategorie || 'Sonstige'
      if (!acc[cat]) acc[cat] = []
      acc[cat].push(task)
      return acc
    }, {})
  }, [tasks])

  const selectedCustomerName = customers.find(c => c.id.toString() === customer)?.name || ''
  const selectedPropObj = properties.find(p => p.id.toString() === property) || null

  const canSubmit = (checkedTasks.size > 0 || generalNote.trim().length > 0) && workerName.trim().length > 0

  return (
    <div className="page-content">

      {/* Customer Selection */}
      <div className="select-card">
        <label className="select-label">
          <svg className="w-4 h-4 text-indigo-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
          </svg>
          Auftraggeber
        </label>
        <div className="select-wrapper">
          <select
            className="select-field"
            value={customer}
            onChange={(e) => onCustomerChange(e.target.value)}
          >
            <option value="" disabled>Kunden auswählen...</option>
            {customers.map(c => (
              <option key={c.id} value={c.id.toString()}>{c.name}</option>
            ))}
          </select>
          <ChevronIcon />
        </div>
      </div>

      {/* Property Selection */}
      {customer && (
        <div className="select-card animate-slideUp">
          <label className="select-label">
            <svg className="w-4 h-4 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            Einsatzort
          </label>
          <div className="select-wrapper">
            <select
              className="select-field"
              value={property}
              onChange={(e) => onPropertyChange(e.target.value)}
            >
              <option value="" disabled>Liegenschaft auswählen...</option>
              {properties.map(p => (
                <option key={p.id} value={p.id.toString()}>{p.name}</option>
              ))}
            </select>
            <ChevronIcon />
          </div>

          {property && selectedPropObj && (
            <>
              <PropertyInfoCard
                property={selectedPropObj}
                customerName={selectedCustomerName}
                taskCount={tasks.length}
                checkedCount={checkedTasks.size}
              />
              <MailNotify
                customerId={customer}
                propertyId={property}
                customerName={selectedCustomerName}
                propertyName={selectedPropObj.name}
                propertyDistrict={selectedPropObj.district}
                workerName={workerName}
              />
            </>
          )}
        </div>
      )}

      {/* Loading Skeleton */}
      {loading && (
        <div className="flex flex-col gap-3 mt-6">
          {[1,2,3,4].map(i => (
            <div key={i} className="skeleton-card" style={{ animationDelay: `${i * 100}ms` }} />
          ))}
        </div>
      )}

      {/* Tasks */}
      {property && !loading && (
        <div className="mt-6 animate-slideUp">
          <div className="flex items-center justify-between mb-5 pl-1">
            <h2 className="text-lg font-bold font-[Outfit] tracking-tight text-white">Aufgaben</h2>
            <span className="text-xs bg-white/5 text-slate-400 px-3 py-1 rounded-full font-medium border border-white/5">
              {tasks.length} gesamt
            </span>
          </div>

          {tasks.length === 0 ? (
            <div className="empty-state">
              <div className="w-14 h-14 bg-white/5 rounded-full flex items-center justify-center mx-auto mb-3">
                <svg className="w-7 h-7 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M5 13l4 4L19 7" />
                </svg>
              </div>
              <p className="text-slate-500 font-medium text-sm">Keine Aufgaben hinterlegt.</p>
            </div>
          ) : (
            <>
              {Object.entries(groupedTasks).map(([category, catTasks]) => (
                <CategorySection
                  key={category}
                  category={category}
                  tasks={catTasks}
                  checkedTasks={checkedTasks}
                  onToggleTask={onToggleTask}
                />
              ))}

              {/* Notes */}
              <div className="mt-6 mb-4">
                <label className="select-label mb-2">
                  <svg className="w-4 h-4 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                  </svg>
                  Protokoll
                </label>
                <textarea
                  rows="3"
                  className="note-field"
                  placeholder="Freitext für Besonderheiten vor Ort..."
                  value={generalNote}
                  onChange={(e) => onNoteChange(e.target.value)}
                />
              </div>

              {/* Photos */}
              <PhotoCapture
                propertyId={property}
                workerName={workerName}
                photos={photos}
                setPhotos={setPhotos}
              />

              {/* Submit */}
              <div className="submit-area">
                <button
                  onClick={onSubmit}
                  disabled={!canSubmit}
                  className={`submit-btn ${canSubmit ? 'submit-btn--active' : 'submit-btn--disabled'}`}
                >
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2.5">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                  <span>Speichern & Abschließen</span>
                  {checkedTasks.size > 0 && (
                    <span className="submit-count">{checkedTasks.size}</span>
                  )}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}

function PropertyInfoCard({ property, customerName, taskCount, checkedCount }) {
  const progress = taskCount > 0 ? (checkedCount / taskCount) * 100 : 0

  return (
    <div className="property-info-card">
      {/* Address row */}
      <div className="property-info-header">
        <div className="property-info-dot" />
        <div className="property-info-address">
          <span className="property-info-name">{property.name}</span>
          <span className="property-info-district">{property.district}</span>
        </div>
      </div>

      {/* Stats row */}
      <div className="property-info-stats">
        <div className="property-info-stat">
          <svg className="w-3.5 h-3.5 text-indigo-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
          </svg>
          <span>{customerName}</span>
        </div>
        <div className="property-info-stat">
          <svg className="w-3.5 h-3.5 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
            <path strokeLinecap="round" strokeLinejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
          </svg>
          <span>{taskCount} Aufgaben</span>
        </div>
      </div>

      {/* Progress bar */}
      {taskCount > 0 && (
        <div className="property-info-progress">
          <div className="property-info-progress-bar">
            <div
              className="property-info-progress-fill"
              style={{ width: `${progress}%` }}
            />
          </div>
          <span className="property-info-progress-label">
            {checkedCount}/{taskCount}
          </span>
        </div>
      )}
    </div>
  )
}

function ChevronIcon() {
  return (
    <div className="absolute right-4 top-1/2 -translate-y-1/2 pointer-events-none text-slate-500">
      <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
        <path strokeLinecap="round" strokeLinejoin="round" d="M8 9l4-4 4 4m0 6l-4 4-4-4" />
      </svg>
    </div>
  )
}
