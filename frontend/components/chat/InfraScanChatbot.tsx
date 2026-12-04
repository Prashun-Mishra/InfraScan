'use client'

import React, { useState, useRef, useEffect } from 'react'
import { X, Send, Database, Loader2, Bot, User, RotateCcw } from 'lucide-react'
import { apiFetch } from '@/lib/api/client'

interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: string[]
  mode?: string
}

interface ChatApiResponse {
  answer: string
  sources: string[]
  mode: string
}

const SUGGESTED_QUERIES = [
  'Which assets are Critical or Poor?',
  'Summarize recent inspections and crack widths',
  'Show open maintenance work orders',
  'How does severity scoring work?',
]

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={i} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={i} className="italic text-slate-800">
          {part.slice(1, -1)}
        </em>
      )
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={i}
          className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[10px] text-blue-700"
        >
          {part.slice(1, -1)}
        </code>
      )
    }
    return <React.Fragment key={i}>{part}</React.Fragment>
  })
}

function FormattedMessage({ content }: { content: string }) {
  const lines = content.split('\n')
  return (
    <div className="space-y-1.5">
      {lines.map((rawLine, idx) => {
        const line = rawLine.trim()
        if (!line) return <div key={idx} className="h-0.5" />
        if (line.startsWith('### ') || line.startsWith('## ')) {
          return (
            <div key={idx} className="font-semibold text-slate-900 pt-1">
              {renderInlineMarkdown(line.replace(/^#+\s*/, ''))}
            </div>
          )
        }
        if (line.startsWith('- ') || line.startsWith('* ')) {
          return (
            <div key={idx} className="flex gap-1.5 pl-1">
              <span className="text-blue-500 font-bold shrink-0">•</span>
              <span className="leading-relaxed">{renderInlineMarkdown(line.slice(2))}</span>
            </div>
          )
        }
        return (
          <p key={idx} className="leading-relaxed">
            {renderInlineMarkdown(line)}
          </p>
        )
      })}
    </div>
  )
}

export function InfraScanChatbot() {
  const [open, setOpen] = useState(false)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content:
        'Hi! I am the **InfraScan RAG Assistant**. Ask me anything about the platform or live database records (assets, inspections, crack measurements, work orders, or reports).',
      sources: ['Docs: Platform Overview', 'Live Database'],
    },
  ])
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages, open, loading])

  const sendMessage = async (textOverride?: string) => {
    const query = (textOverride ?? input).trim()
    if (!query || loading) return

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: query,
    }
    const nextMessages = [...messages, userMsg]
    setMessages(nextMessages)
    if (!textOverride) setInput('')
    setLoading(true)

    try {
      const history = nextMessages
        .filter((m) => m.id !== 'welcome')
        .slice(-6)
        .map((m) => ({ role: m.role, content: m.content }))

      const res = await apiFetch<ChatApiResponse>('/api/v1/chat', {
        method: 'POST',
        body: JSON.stringify({ query, history }),
      })

      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: res.data.answer,
          sources: res.data.sources,
          mode: res.data.mode,
        },
      ])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content: `Could not reach the RAG assistant right now (${err instanceof Error ? err.message : 'network error'}). Please ensure the backend service is online.`,
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Open InfraScan AI Bot"
          className="group fixed bottom-5 right-5 z-50 flex items-center gap-2.5 rounded-full bg-gradient-to-br from-slate-900 via-slate-800 to-blue-950 p-1.5 pr-4 text-white shadow-xl hover:shadow-2xl hover:scale-[1.03] transition-all border border-slate-700/80"
        >
          <div className="relative flex h-10 w-10 items-center justify-center rounded-full bg-blue-600 shadow-inner">
            <Bot className="w-5 h-5 text-white" />
            <span className="absolute -top-0.5 -right-0.5 flex h-3 w-3">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-400 border-2 border-slate-900" />
            </span>
          </div>
          <div className="text-left">
            <div className="text-xs font-semibold leading-tight">InfraScan Bot</div>
            <div className="text-[10px] text-blue-300 leading-tight">AI + Live DB</div>
          </div>
        </button>
      )}

      {open && (
        <div className="fixed bottom-5 right-5 z-50 flex flex-col w-[390px] max-w-[calc(100vw-2rem)] h-[550px] max-h-[calc(100vh-3rem)] rounded-2xl bg-white border border-slate-200 shadow-2xl overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-gradient-to-r from-slate-900 to-slate-800 text-white">
            <div className="flex items-center gap-2.5">
              <div className="relative w-9 h-9 rounded-full bg-blue-600/25 border border-blue-400/40 flex items-center justify-center">
                <Bot className="w-5 h-5 text-blue-300" />
                <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-emerald-400 border-2 border-slate-900" />
              </div>
              <div>
                <div className="text-sm font-semibold leading-tight">InfraScan AI Bot</div>
                <div className="flex items-center gap-1 text-[10px] text-slate-300">
                  <Database className="w-3 h-3 text-emerald-400" />
                  <span>Docs + Live PostgreSQL Data</span>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                onClick={() =>
                  setMessages([
                    {
                      id: 'welcome',
                      role: 'assistant',
                      content:
                        'Hi! I am the **InfraScan RAG Assistant**. Ask me anything about the platform or live database records (assets, inspections, crack measurements, work orders, or reports).',
                      sources: ['Docs: Platform Overview', 'Live Database'],
                    },
                  ])
                }
                aria-label="Reset chat"
                title="Clear chat"
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-700/60"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setOpen(false)}
                aria-label="Close chat"
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-700/60"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div ref={scrollRef} className="flex-1 overflow-y-auto p-3.5 space-y-3 bg-slate-50">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex gap-2 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {m.role === 'assistant' && (
                  <div className="w-6 h-6 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center shrink-0 mt-0.5">
                    <Bot className="w-3.5 h-3.5" />
                  </div>
                )}
                <div
                  className={`max-w-[85%] rounded-xl px-3 py-2.5 text-xs leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-slate-900 text-white whitespace-pre-wrap'
                      : 'bg-white text-slate-700 border border-slate-200 shadow-xs'
                  }`}
                >
                  {m.role === 'assistant' ? (
                    <FormattedMessage content={m.content} />
                  ) : (
                    m.content
                  )}
                  {m.role === 'assistant' && (m.mode || (m.sources && m.sources.length > 0)) && (
                    <div className="mt-2 pt-1.5 border-t border-slate-100 flex flex-wrap items-center gap-1">
                      {m.mode && (
                        <span
                          className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                            m.mode === 'llm-rag'
                              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                              : 'bg-amber-50 text-amber-700 border border-amber-200'
                          }`}
                        >
                          {m.mode === 'llm-rag' ? 'Gemini AI' : 'Local RAG'}
                        </span>
                      )}
                      {m.sources?.map((src, idx) => (
                        <span
                          key={idx}
                          className="inline-block rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600"
                        >
                          {src}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-6 h-6 rounded-full bg-slate-200 text-slate-700 flex items-center justify-center shrink-0 mt-0.5">
                    <User className="w-3.5 h-3.5" />
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex items-center gap-2 text-xs text-slate-500 pl-8">
                <Loader2 className="w-3.5 h-3.5 animate-spin text-blue-600" />
                <span>Querying database & docs...</span>
              </div>
            )}
          </div>

          <div className="px-3 py-2 border-t border-slate-100 bg-white flex flex-wrap gap-1.5">
            {SUGGESTED_QUERIES.map((q) => (
              <button
                key={q}
                onClick={() => sendMessage(q)}
                disabled={loading}
                className="shrink-0 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-medium text-slate-700 hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              sendMessage()
            }}
            className="flex items-center gap-2 p-2.5 border-t border-slate-200 bg-white"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about assets, cracks, work orders..."
              className="flex-1 rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:border-blue-500"
            />
            <button
              type="submit"
              disabled={!input.trim() || loading}
              className="rounded-lg bg-blue-600 p-2 text-white hover:bg-blue-700 disabled:opacity-40 transition-colors"
              aria-label="Send message"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}
    </>
  )
}
