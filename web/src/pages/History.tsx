import { useState, useEffect } from 'react'
import { api } from '../api'

interface Conv {
  id: string
  title: string
  model: string
  created_at: string
}

export default function History() {
  const [items, setItems] = useState<Conv[]>([])
  const [search, setSearch] = useState('')
  const [detail, setDetail] = useState<any>(null)

  const load = () => api.getConversations(50, 0, search).then(d => setItems(d.items))

  useEffect(() => {
    load()
  }, [search])

  const remove = async (id: string) => {
    if (!confirm('确定删除这条会话记录吗？')) return
    await api.deleteConversation(id)
    setDetail(null)
    load()
  }

  const view = async (id: string) => {
    const data = await api.getConversation(id)
    setDetail(data)
  }

  const clearAll = async () => {
    if (!confirm('确定清空全部会话记录吗？该操作无法恢复。')) return
    await api.clearAllConversations()
    setDetail(null)
    load()
  }

  if (detail) {
    return (
      <div>
        <div className="flex-between mb-12">
          <button onClick={() => setDetail(null)}>返回列表</button>
          <button className="danger" onClick={() => remove(detail.id)}>删除</button>
        </div>

        <div className="card">
          <h3 className="page-title mb-12">{detail.title || '未命名会话'}</h3>
          <div className="text-dim mb-12">{detail.model} · {detail.created_at}</div>

          {detail.messages.map((m: any, i: number) => (
            <div key={i} className="msg" style={{ marginBottom: 10 }}>
              <span className="badge">{m.role}</span>
              <div style={{ marginTop: 6, whiteSpace: 'pre-wrap' }}>{m.content}</div>
            </div>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div>
      <div className="flex-between mb-12">
        <h3 className="page-title">会话记录</h3>
        {items.length > 0 && <button className="danger" onClick={clearAll}>清空全部</button>}
      </div>

      <input
        value={search}
        onChange={e => setSearch(e.target.value)}
        placeholder="按标题搜索"
        className="mb-12"
      />

      {items.length === 0 && <div className="card text-dim">暂无会话记录。</div>}

      {items.map(c => (
        <div key={c.id} className="card list-card" onClick={() => view(c.id)}>
          <div className="flex-between">
            <div>
              <div>{c.title || '未命名会话'}</div>
              <div className="text-dim">{c.model} · {c.created_at}</div>
            </div>
            <button className="danger" onClick={e => { e.stopPropagation(); remove(c.id) }}>
              删除
            </button>
          </div>
        </div>
      ))}
    </div>
  )
}
