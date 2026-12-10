import React from 'react'

/**
 * Clean lightweight Markdown-to-JSX renderer so chat bubbles never show raw `**` or `` ` `` marks.
 */
export function RichText({ text }: { text: string }) {
  const lines = text.split('\n')

  const renderInline = (line: string) => {
    const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return (
          <strong key={i} className="font-semibold text-gray-900">
            {part.slice(2, -2)}
          </strong>
        )
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return (
          <span
            key={i}
            className="mx-0.5 rounded bg-gray-100 px-1.5 py-0.5 font-mono text-[13px] text-gray-800"
          >
            {part.slice(1, -1)}
          </span>
        )
      }
      return <React.Fragment key={i}>{part}</React.Fragment>
    })
  }

  return (
    <div className="space-y-2 text-[15px] leading-7">
      {lines.map((raw, idx) => {
        const line = raw.trim()
        if (!line) return null
        if (line.startsWith('- ') || line.startsWith('• ')) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-500" />
              <span className="flex-1">{renderInline(line.slice(2))}</span>
            </div>
          )
        }
        return <p key={idx}>{renderInline(line)}</p>
      })}
    </div>
  )
}
