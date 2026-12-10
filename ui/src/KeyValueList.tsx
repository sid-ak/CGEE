/** A list of labelled values, label on the left and value on the right. */
import type { ReactNode } from 'react'

export type KeyValueRow = [label: string, value: ReactNode]

/** A list of labelled values, one per row. */
export function KeyValueList({ rows, className }: { rows: KeyValueRow[]; className?: string }) {
  return (
    <dl className={`key-values ${className ?? ''}`}>
      {rows.map(([label, value]) => (
        <div key={label} className="key-value">
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}
