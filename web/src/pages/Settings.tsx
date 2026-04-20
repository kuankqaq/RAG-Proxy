import { useState, useEffect } from 'react'
import { api, setApiKey } from '../api'

export default function Settings() {
  const [config, setConfig] = useState<any>(null)
  const [stats, setStats] = useState<any>(null)
  const [key, setKey] = useState(localStorage.getItem('rag_api_key') || '')
  const [ragForm, setRagForm] = useState({ enabled: true, top_k: 20, top_n: 5, auto_memory: true })

  useEffect(() => {
    api.getConfig().then(c => {
      setConfig(c)
      setRagForm({
        enabled: c.rag_enabled,
        top_k: c.rag_top_k,
        top_n: c.rag_top_n,
        auto_memory: c.auto_memory,
      })
    }).catch(() => {})

    api.getStats().then(setStats).catch(() => {})
  }, [])

  const saveRag = async () => {
    await api.updateRAGConfig(ragForm)
    alert('RAG 配置已保存')
  }

  return (
    <div>
      <h3 className="page-title mb-12">系统设置</h3>

      {stats && (
        <div className="stat-grid mb-24">
          <div className="card stat-card">
            <div className="value">{stats.conversations}</div>
            <div className="label">会话数</div>
          </div>
          <div className="card stat-card">
            <div className="value">{stats.memories_db}</div>
            <div className="label">记忆条目</div>
          </div>
          <div className="card stat-card">
            <div className="value">{stats.memories_vector}</div>
            <div className="label">记忆向量</div>
          </div>
          <div className="card stat-card">
            <div className="value">{stats.documents}</div>
            <div className="label">知识文档</div>
          </div>
          <div className="card stat-card">
            <div className="value">{stats.knowledge_vectors}</div>
            <div className="label">知识向量</div>
          </div>
        </div>
      )}

      <div className="card mb-12">
        <div style={{ fontWeight: 700, marginBottom: 8 }}>API Key</div>
        <div className="flex">
          <input
            type="password"
            value={key}
            onChange={e => setKey(e.target.value)}
            placeholder="输入 Bearer Token"
          />
          <button className="primary" onClick={() => setApiKey(key)}>保存</button>
        </div>
      </div>

      {config && (
        <div className="card mb-12">
          <div style={{ fontWeight: 700, marginBottom: 8 }}>服务信息</div>
          <div className="text-dim">上游接口: {config.upstream_base_url}</div>
          <div className="text-dim">默认模型: {config.upstream_model}</div>
          <div className="text-dim">摘要模型: {config.summarizer_model}</div>
          <div className="text-dim">嵌入模型: {config.embedding_model}</div>
          <div className="text-dim">重排模型: {config.reranker_provider} / {config.reranker_model}</div>
        </div>
      )}

      <div className="card">
        <div style={{ fontWeight: 700, marginBottom: 12 }}>RAG 参数</div>

        <label className="flex mb-12">
          <input
            type="checkbox"
            checked={ragForm.enabled}
            onChange={e => setRagForm({ ...ragForm, enabled: e.target.checked })}
            style={{ width: 'auto' }}
          />
          启用 RAG 检索
        </label>

        <label className="flex mb-12">
          <input
            type="checkbox"
            checked={ragForm.auto_memory}
            onChange={e => setRagForm({ ...ragForm, auto_memory: e.target.checked })}
            style={{ width: 'auto' }}
          />
          自动提取记忆
        </label>

        <div className="flex mb-12">
          <label style={{ minWidth: 160 }}>初筛数量 (top_k)</label>
          <input
            type="number"
            value={ragForm.top_k}
            onChange={e => setRagForm({ ...ragForm, top_k: +e.target.value })}
            style={{ width: 90 }}
          />
        </div>

        <div className="flex mb-12">
          <label style={{ minWidth: 160 }}>重排保留 (top_n)</label>
          <input
            type="number"
            value={ragForm.top_n}
            onChange={e => setRagForm({ ...ragForm, top_n: +e.target.value })}
            style={{ width: 90 }}
          />
        </div>

        <button className="primary" onClick={saveRag}>保存 RAG 配置</button>
      </div>
    </div>
  )
}
