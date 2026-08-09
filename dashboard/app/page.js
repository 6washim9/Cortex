'use client'

import { useEffect, useRef, useState } from 'react'

const EVENT_LABELS = {
  'session.replay': 'Reconnected',
  'session.started': 'Session started',
  'agent.plan': 'Planner produced a plan',
  'agent.builder': 'Builder finished a step',
  'agent.review': 'Reviewer finished',
  'tool.requested': 'Tool requested',
  'tool.result': 'Tool executed',
  'session.approval_required': 'Approval required',
  'session.approval': 'Approval resolved',
  'session.facts': 'Facts extracted',
  'session.message': 'Message',
  'session.completed': 'Completed',
  'session.error': 'Error',
  'session.failed': 'Blocked'
}

function fmtTime(ts) {
  const d = new Date(ts * 1000)
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export default function Page() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [status, setStatus] = useState('ready')
  const [logs, setLogs] = useState([])
  const [approvals, setApprovals] = useState({})
  const wsRef = useRef(null)
  const endRef = useRef(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, logs])

  useEffect(() => {
    return () => wsRef.current?.close()
  }, [])

  function connect(sessionId) {
    setStatus('running')
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/sessions/${sessionId}`)
    wsRef.current = ws
    ws.onmessage = (evt) => {
      const event = JSON.parse(evt.data)
      if (event.type === 'session.replay') {
        const d = event.data
        setStatus(d.status)
        setLogs(
          (d.events || []).map((e) => ({
            ...e,
            label: EVENT_LABELS[e.type] || e.type
          }))
        )
        setMessages((prev) => [
          ...prev,
          ...(d.messages || []).map((m) => ({ role: m.role, content: m.content }))
        ])
        const pending = {}
        for (const a of d.approvals || []) {
          let args = a.args
          try {
            args = JSON.parse(a.args)
          } catch (_) {}
          pending[a.id] = { tool: a.tool, args, status: 'pending' }
        }
        setApprovals(pending)
        if (d.status === 'completed' || d.status === 'failed') ws.close()
        return
      }
      setLogs((prev) => [...prev, { ...event, label: EVENT_LABELS[event.type] || event.type }])
      if (event.type === 'session.approval_required') {
        setApprovals((prev) => ({
          ...prev,
          [event.data.approval_id]: { tool: event.data.tool, args: event.data.args, status: 'pending' }
        }))
      }
      if (event.type === 'session.approval') {
        setApprovals((prev) => ({
          ...prev,
          [event.data.approval_id]: { ...prev[event.data.approval_id], status: event.data.action }
        }))
      }
      if (event.type === 'session.message') {
        setMessages((prev) => [...prev, { role: 'assistant', content: event.data.content }])
      }
      if (event.type === 'session.completed') {
        setStatus('completed')
        ws.close()
      }
      if (event.type === 'session.failed' || event.type === 'session.error') {
        setStatus('failed')
        ws.close()
      }
    }
  }

  async function send() {
    const text = input.trim()
    if (!text || status === 'running') return
    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: text }])
    setLogs([])
    setApprovals({})
    try {
      const resp = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text })
      })
      const body = await resp.json()
      if (body.escalated) {
        setStatus('escalating')
        connect(body.session_id)
      } else {
        setMessages((prev) => [...prev, { role: 'assistant', content: body.answer }])
        setStatus('ready')
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${err.message}` }])
      setStatus('ready')
    }
  }

  async function resolveApproval(id, action) {
    await fetch(`/api/approvals/${id}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action })
    })
  }

  return (
    <div className="shell">
      <header className="titlebar">
        <span className="dot red" />
        <span className="dot yellow" />
        <span className="dot green" />
        <span className="title">Agent OS</span>
        <span className={`status status-${status}`}>{status}</span>
      </header>

      <main className="main">
        <section className="chat">
          {messages.length === 0 && (
            <p className="hint">
              One surface. Ask anything — quick answers come straight back; real work escalates to an agent.
              Try: <em>&quot;Create a file called report.txt with a summary of the project&quot;</em>
            </p>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg msg-${m.role}`}>
              <div className="role">{m.role}</div>
              <pre>{m.content}</pre>
            </div>
          ))}
          <div ref={endRef} />
        </section>

        {status !== 'ready' && (
          <section className="logs">
            <h3>Live agent activity</h3>
            {logs.length === 0 && <p className="dim">waiting for events…</p>}
            {logs.map((l, i) => (
              <div key={i} className="log-row">
                <span className="log-time">{fmtTime(l.ts)}</span>
                <span className="log-type">{l.label}</span>
                <span className="log-data">
                  {l.type === 'tool.requested' && `${l.data.name}(${JSON.stringify(l.data.args)})`}
                  {l.type === 'agent.plan' && l.data.plan?.split('\n').slice(0, 2).join(' / ')}
                  {l.type === 'agent.review' && l.data.review}
                  {l.type === 'session.facts' &&
                    (l.data.facts || []).map((f) => `${f.subject} ${f.predicate} ${f.object}`).join(' · ')}
                  {l.type === 'session.failed' && l.data.reason}
                  {l.type === 'session.error' && l.data.error}
                  {!['tool.requested', 'agent.plan', 'agent.review', 'session.facts', 'session.failed', 'session.error'].includes(l.type) && ''}
                </span>
              </div>
            ))}
          </section>
        )}

        {Object.entries(approvals).some(([, a]) => a.status === 'pending') && (
          <section className="approvals">
            <h3>Approvals required</h3>
            {Object.entries(approvals).map(
              ([id, a]) =>
                a.status === 'pending' && (
                  <div key={id} className="approval-row">
                    <span>
                      Tool <code>{a.tool}</code> with args <code>{JSON.stringify(a.args)}</code>
                    </span>
                    <button onClick={() => resolveApproval(id, 'approve')}>Approve</button>
                    <button onClick={() => resolveApproval(id, 'deny')}>Deny</button>
                  </div>
                )
            )}
          </section>
        )}

        <footer className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && send()}
            placeholder="Ask anything…"
            disabled={status === 'running' || status === 'escalating'}
          />
          <button onClick={send} disabled={status === 'running' || status === 'escalating' || !input.trim()}>
            Send
          </button>
        </footer>
      </main>
    </div>
  )
}
