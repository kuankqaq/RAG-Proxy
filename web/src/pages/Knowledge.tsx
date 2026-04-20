import { useState, useEffect, useRef } from 'react'
import { api } from '../api'

interface Doc {
  id: string
  filename: string
  file_size: number
  chunk_count: number
  status: string
  error: string | null
  created_at: string
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function Knowledge() {
  const [items, setItems] = useState<Doc[]>([])
  const [uploading, setUploading] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const timerRef = useRef<number | null>(null)

  const load = () => api.getDocuments(100, 0).then(d => setItems(d.items))

  useEffect(() => {
    load()
    return () => {
      if (timerRef.current) clearInterval(timerRef.current)
    }
  }, [])

  useEffect(() => {
    const hasPending = items.some(d => d.status === 'pending' || d.status === 'processing')
    if (hasPending && !timerRef.current) {
      timerRef.current = window.setInterval(load, 3000)
    } else if (!hasPending && timerRef.current) {
      clearInterval(timerRef.current)
      timerRef.current = null
    }
  }, [items])

  const upload = async () => {
    const files = fileRef.current?.files
    if (!files?.length) return

    setUploading(true)
    try {
      for (const file of Array.from(files)) {
        await api.uploadDocument(file)
      }
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
      load()
    }
  }

  const remove = async (id: string) => {
    if (!confirm('确定删除这个文档吗？')) return
    await api.deleteDocument(id)
    load()
  }

  const clearAll = async () => {
    if (!confirm('确定清空全部知识库文档吗？该操作无法恢复。')) return
    await api.clearAllDocuments()
    load()
  }

  const statusStyle = (status: string) => {
    if (status === 'done') return { background: '#e8f8ef', color: '#2e8b57' }
    if (status === 'error') return { background: '#ffecee', color: '#c9414f' }
    if (status === 'processing') return { background: '#eaf1ff', color: '#3a86ff' }
    return { background: '#fff', color: '#665f60' }
  }

  return (
    <div>
      <div className="flex-between mb-12">
        <h3 className="page-title">知识库</h3>
        {items.length > 0 && <button className="danger" onClick={clearAll}>清空全部</button>}
      </div>

      <div className="card mb-12">
        <div style={{ marginBottom: 8, fontWeight: 700 }}>上传文档</div>
        <div className="flex">
          <input ref={fileRef} type="file" accept=".txt,.md,.pdf" multiple style={{ flex: 1 }} />
          <button className="primary" onClick={upload} disabled={uploading}>
            {uploading ? '上传中...' : '上传'}
          </button>
        </div>
        <div className="text-dim" style={{ marginTop: 8 }}>支持 .txt / .md / .pdf，单文件不超过 50MB</div>
      </div>

      {items.length === 0 && <div className="card text-dim">暂无知识文档。</div>}

      {items.map(d => (
        <div key={d.id} className="card">
          <div className="flex-between">
            <div style={{ flex: 1 }}>
              <div>{d.filename}</div>
              <div className="text-dim" style={{ marginTop: 6 }}>
                <span className="badge" style={statusStyle(d.status)}>{d.status}</span>
                {' · '}{formatSize(d.file_size)}
                {d.chunk_count > 0 && ` · ${d.chunk_count} 个切片`}
                {' · '}{d.created_at}
                {d.error && <span style={{ color: '#c9414f' }}>{` · ${d.error}`}</span>}
              </div>
            </div>
            <button className="danger" onClick={() => remove(d.id)}>删除</button>
          </div>
        </div>
      ))}
    </div>
  )
}
