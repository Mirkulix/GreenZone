import { useState, useRef } from 'react'
import { API_BASE, SERVER_BASE, apiFetch } from '../config'

export default function PhotoCapture({ propertyId, workerName, photos, setPhotos }) {
  const [uploading, setUploading] = useState(false)
  const [preview, setPreview] = useState(null)
  const fileInputRef = useRef(null)
  const cameraInputRef = useRef(null)

  const handleFiles = async (files) => {
    if (!files || files.length === 0 || !propertyId) return
    setUploading(true)

    try {
      const formData = new FormData()
      for (const file of files) {
        formData.append('files', file)
      }
      formData.append('liegenschaft_id', propertyId)
      formData.append('mitarbeiter', workerName || '')

      const res = await apiFetch(`${API_BASE}/upload_photos_batch`, {
        method: 'POST',
        body: formData
      })
      if (!res.ok) throw new Error(`Upload fehlgeschlagen (${res.status})`)
      const data = await res.json()

      if (data.photos) {
        setPhotos(prev => [...prev, ...data.photos.map(p => ({
          ...p,
          url: `${SERVER_BASE}${p.url}`
        }))])
      }
    } catch (err) {
      console.error('Upload error:', err)
      alert('Fehler beim Hochladen der Fotos.')
    } finally {
      setUploading(false)
      // Reset inputs
      if (fileInputRef.current) fileInputRef.current.value = ''
      if (cameraInputRef.current) cameraInputRef.current.value = ''
    }
  }

  const removePhoto = (index) => {
    setPhotos(prev => prev.filter((_, i) => i !== index))
  }

  return (
    <div className="photo-capture">
      <label className="select-label mb-2">
        <svg className="w-4 h-4 text-amber-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
          <path strokeLinecap="round" strokeLinejoin="round" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" />
          <path strokeLinecap="round" strokeLinejoin="round" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
        Fotos
      </label>

      {/* Photo grid */}
      {photos.length > 0 && (
        <div className="photo-grid">
          {photos.map((photo, index) => (
            <div key={photo.id || index} className="photo-thumb" onClick={() => setPreview(photo)}>
              <img src={photo.url} alt={photo.original_name} />
              <button
                className="photo-remove"
                onClick={(e) => { e.stopPropagation(); removePhoto(index) }}
              >
                <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="3">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Upload buttons */}
      <div className="photo-actions">
        <button
          type="button"
          className="photo-btn"
          onClick={() => cameraInputRef.current?.click()}
          disabled={uploading}
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
            <path strokeLinecap="round" strokeLinejoin="round" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" />
          </svg>
          <span>Kamera</span>
        </button>

        <button
          type="button"
          className="photo-btn"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
        >
          <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8">
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
          </svg>
          <span>Galerie</span>
        </button>
      </div>

      {/* Loading indicator */}
      {uploading && (
        <div className="photo-uploading">
          <div className="photo-spinner" />
          <span>Hochladen...</span>
        </div>
      )}

      {/* Hidden inputs */}
      <input
        ref={cameraInputRef}
        type="file"
        accept="image/*"
        capture="environment"
        multiple
        style={{ display: 'none' }}
        onChange={(e) => handleFiles(e.target.files)}
      />
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        multiple
        style={{ display: 'none' }}
        onChange={(e) => handleFiles(e.target.files)}
      />

      {/* Preview modal */}
      {preview && (
        <div className="photo-preview-overlay" onClick={() => setPreview(null)}>
          <div className="photo-preview-content" onClick={(e) => e.stopPropagation()}>
            <img src={preview.url} alt={preview.original_name} />
            <button className="photo-preview-close" onClick={() => setPreview(null)}>
              <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
            <div className="photo-preview-info">
              <span>{preview.original_name}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
