import { useState, useEffect } from 'react'
import { api } from '../api'

interface Mem {
  id: string
  content: string
  category: string
  created_at: string
  source_conversation_id: string | null
}

export default function Memory() {
  const [items, setItems] = useState<Mem[]>([])
  const [search, setSearch] = useState('')
  const [newContent, setNewContent] = useState('')
  const [newCategory, setNewCategory] = useState('manual')

  const load = () => api.getMemories(100, 0, search).then(d => setItems(d.items))

  useEffect(() => {
    load()
  }, [search])

  const add = async () => {
    if (!newContent.trim()) return
    await api.addMemory(newContent.trim(), newCategory)
    setNewContent('')
    load()
  }

  const remove = async (id: string) => {
    if (!confirm('确定删除这条记忆吗？')) return
    await api.deleteMemory(id)
    load()
  }

  const clearAll = async () => {
    if (!confirm('确定清空全部记忆吗？该操作无法恢复。')) return
    await api.clearAllMemories()
    load()
  }

  return (
    <div>
      <div className="flex-between mb-12">
        <h3 className="page-title">记忆库</h3>
        {items.length > 0 && <button className="danger" onClick={clearAll}>清空全部</button>}
      </div>

      <div className="card mb-12">
        <div style={{ fontWeight: 700, marginBottom: 8 }}>新增记忆</div>
        <textarea
          value={newContent}
          onChange={e => setNewContent(e.target.value)}
          rows={3}
          placeholder="输入需要长期保存的信息"
          className="mb-12"
        />
        <div className="flex">
          <select value={newCategory} onChange={e => setNewCategory(e.target.value)} style={{ width: 170 }}>
            <option value="manual">手动</option>
            <option value="preference">偏好</option>
            <option value="fact">事实</option>
            <option value="decision">决策</option>
            <option value="technical">技术</option>
            <option value="other">其他</option>
          </select>
          <button className="primary" onClick={add}>添加</button>
        </div>
      </div>

      <input
        value={search}
        onChange={e => setSearch(e.target.value)}
        placeholder="搜索记忆"
        className="mb-12"
      />

      {items.length === 0 && <div className="card text-dim">暂无记忆。</div>}

      {items.map(m => (
        <div key={m.id} className="card">
          <div className="flex-between">
            <div style={{ flex: 1 }}>
              <div>{m.content}</div>
              <div className="text-dim" style={{ marginTop: 6 }}>
                <span className="badge">{m.category}</span>
                {' · '}{m.created_at}
                {m.source_conversation_id && ` · 来源: ${m.source_conversation_id.slice(0, 8)}...`}
              </div>
            </div>
            <button className="danger" onClick={() => remove(m.id)}>删除</button>
          </div>
        </div>
      ))}
    </div>
  )
}
