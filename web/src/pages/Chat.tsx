import { useState, useRef, useEffect } from 'react'
import { api, chatStream } from '../api'

interface Msg {
  role: string
  content: string
}

export default function Chat() {
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [model, setModel] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    api.getConfig().then(c => setModel(c.upstream_model)).catch(() => {})
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = () => {
    if (!input.trim() || loading) return

    const userMsg: Msg = { role: 'user', content: input.trim() }
    const newMessages = [...messages, userMsg]
    setMessages(newMessages)
    setInput('')
    setLoading(true)

    const assistantMsg: Msg = { role: 'assistant', content: '' }
    setMessages([...newMessages, assistantMsg])

    chatStream(
      newMessages,
      model,
      chunk => {
        assistantMsg.content += chunk
        setMessages([...newMessages, { ...assistantMsg }])
      },
      () => setLoading(false),
    )
  }

  return (
    <div className="chat-area">
      <div className="flex-between mb-12">
        <h3 className="page-title">实时对话</h3>
        <div className="flex">
          <input
            value={model}
            onChange={e => setModel(e.target.value)}
            style={{ width: 220 }}
            placeholder="模型名称"
          />
          <button onClick={() => setMessages([])}>清空</button>
        </div>
      </div>

      <div className="chat-stream">
        {messages.length === 0 && (
          <div className="card text-dim">开始聊天吧。这里会显示会话上下文和流式回答。</div>
        )}

        {messages.map((m, index) => (
          <div key={index} className={`msg ${m.role === 'user' ? 'user' : 'assistant'}`}>
            <span className="badge">{m.role === 'user' ? '你' : 'Agent'}</span>
            <div style={{ marginTop: 8 }}>{m.content}</div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      <div className="chat-input">
        <textarea
          value={input}
          rows={3}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              send()
            }
          }}
          placeholder="输入消息... Enter 发送，Shift+Enter 换行"
          style={{ resize: 'none' }}
        />
        <button className="primary" onClick={send} disabled={loading}>
          {loading ? '发送中...' : '发送'}
        </button>
      </div>
    </div>
  )
}
