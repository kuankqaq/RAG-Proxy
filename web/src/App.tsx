import { Routes, Route, NavLink } from 'react-router-dom'
import Chat from './pages/Chat'
import History from './pages/History'
import Memory from './pages/Memory'
import Knowledge from './pages/Knowledge'
import Settings from './pages/Settings'

export default function App() {
  return (
    <div className="layout app-shell">
      <div className="ambient-bg" />

      <aside className="sidebar">
        <h1 className="brand-title">RAG Nexus</h1>
        <p className="brand-subtitle">Low-Latency Agent Middleware</p>

        <nav>
          <NavLink to="/" end className={({ isActive }) => (isActive ? 'active' : '')}>
            聊天
          </NavLink>
          <NavLink to="/history" className={({ isActive }) => (isActive ? 'active' : '')}>
            记录
          </NavLink>
          <NavLink to="/memory" className={({ isActive }) => (isActive ? 'active' : '')}>
            记忆库
          </NavLink>
          <NavLink to="/knowledge" className={({ isActive }) => (isActive ? 'active' : '')}>
            知识库
          </NavLink>
          <NavLink to="/settings" className={({ isActive }) => (isActive ? 'active' : '')}>
            设置
          </NavLink>
        </nav>
      </aside>

      <main className="main">
        <header className="main-header">
          <h2>Control Console</h2>
          <span className="badge">v0.1</span>
        </header>

        <Routes>
          <Route path="/" element={<Chat />} />
          <Route path="/history" element={<History />} />
          <Route path="/memory" element={<Memory />} />
          <Route path="/knowledge" element={<Knowledge />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </main>
    </div>
  )
}
