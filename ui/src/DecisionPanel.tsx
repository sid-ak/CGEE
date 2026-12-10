/**
 * The side panel for one decision: its prompt, what the model is shown, the policy and where the
 * records come from, and every time a recorded run reached it. Everything is read from the factory's
 * exported data.
 */
import { useState } from 'react'
import type { Decision, FactoryView } from './factoryData'
import { formatCertainty, ROUTE_WORD, verdictLetter } from './gate'
import { KeyValueList, type KeyValueRow } from './KeyValueList'
import { asPrompt, decisionRoute } from './pipeline'

interface DecisionPanelProps {
  factory: FactoryView
  node: string
  gateOn: boolean
  onClose: () => void
}

/** One time a run reached this decision. */
interface Row {
  runIndex: number
  decision: Decision
}

/** Every time a recorded run reached the decision, in run order. */
function rowsFor(factory: FactoryView, node: string, gateOn: boolean): Row[] {
  const policy = gateOn ? factory.policies.on : factory.policies.off
  const rows: Row[] = []
  policy.passes.forEach((pass, runIndex) => {
    for (const decision of pass.decisions) {
      if (decision.node === node) rows.push({ runIndex, decision })
    }
  })
  return rows
}

/** The policy's code, tag and settings, the pipeline's limit on this step, and the description. */
function policyRows(factory: FactoryView, node: string, gateOn: boolean): KeyValueRow[] {
  const policy = gateOn ? factory.policies.on : factory.policies.off
  const rows: KeyValueRow[] = [
    [
      'Policy',
      <>
        {policy.code} · <code>{policy.tag}</code>
      </>,
    ],
  ]
  for (const [label, value] of Object.entries(policy.settings)) {
    rows.push([label, value])
  }
  const limit = factory.graph.routing[node]?.visit_limit
  if (limit !== undefined && limit !== null) {
    rows.push(['Visit Limit', String(limit)])
  }
  rows.push(['Policy Description', policy.description])
  return rows
}

/** Where the records come from: the model and conditions they were made under, and their files. */
function sourceRows(factory: FactoryView, rows: Row[], gateOn: boolean): KeyValueRow[] {
  const policy = gateOn ? factory.policies.on : factory.policies.off
  const sources: KeyValueRow[] = []
  const first = rows[0]?.decision
  if (first !== undefined) {
    sources.push(['Model', first.model])
    if (first.load !== null) sources.push(['Load', first.load])
    if (first.answer_format !== null) sources.push(['Answer Format', first.answer_format])
  }
  sources.push([
    'Records',
    <>
      {policy.records.map((path) => (
        <div key={path}>
          <code>{path}</code>
        </div>
      ))}
    </>,
  ])
  return sources
}

/** The re-asks' verdicts as letters, as in Y/Y/N, or a dash when there were none. */
function reaskLetters(decision: Decision): string {
  if (decision.reasks.length === 0) return '—'
  return decision.reasks.map((verdict) => verdictLetter(verdict)).join('/')
}

export function DecisionPanel({ factory, node, gateOn, onClose }: DecisionPanelProps) {
  const [openRow, setOpenRow] = useState<number | null>(null)
  const rows = rowsFor(factory, node, gateOn)
  const edgeIds = factory.graph.routing[node]?.edge_ids ?? []
  const firstEdge = factory.edges[edgeIds[0]]
  const showReasks = rows.some((row) => row.decision.reasks.length > 0)
  const opened = openRow === null ? undefined : rows[openRow]

  return (
    <aside className="panel">
      <div className="panel-header">
        <h3 className="panel-kicker">Decision</h3>
        <button className="panel-close" onClick={onClose} aria-label="Close">
          ×
        </button>
      </div>
      <h2 className="panel-title">{firstEdge === undefined ? node : asPrompt(firstEdge.condition)}</h2>

      <h3 className="panel-kicker">Model Input</h3>
      {edgeIds.map((edgeId) => (
        <div key={edgeId} className="panel-input">
          <div className="panel-state-title">{factory.edges[edgeId].title}</div>
          <pre className="panel-state">{factory.edges[edgeId].snapshot}</pre>
        </div>
      ))}

      <h3 className="panel-kicker">Runs</h3>
      <KeyValueList rows={policyRows(factory, node, gateOn)} className="panel-settings" />
      <div className="panel-runs">
        <table className="panel-table">
          <thead>
            <tr>
              <th>Run</th>
              <th>Round</th>
              <th>First Answer</th>
              <th>Token Probability</th>
              <th>Route</th>
              {showReasks && <th>Re-Asks</th>}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => {
              const decision = row.decision
              const route = decisionRoute(decision)
              const verdictClass = decision.first_decision === null ? '' : decision.first_decision ? 'yes' : 'no'
              return (
                <tr
                  key={`${row.runIndex}-${decision.round}`}
                  className={openRow === index ? 'is-open' : ''}
                  onClick={() => setOpenRow(openRow === index ? null : index)}
                >
                  <td>{row.runIndex + 1}</td>
                  <td>{decision.round}</td>
                  <td>
                    <span className={`verdict verdict-${verdictClass}`}>{verdictLetter(decision.first_decision)}</span>
                  </td>
                  <td>{decision.first_probability === null ? '—' : formatCertainty(decision.first_probability)}</td>
                  <td>
                    <span className={`verdict verdict-${route}`}>{ROUTE_WORD[route]}</span>
                  </td>
                  {showReasks && <td className="muted">{reaskLetters(decision)}</td>}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {opened !== undefined && opened.decision.answer_text !== null && (
        <div className="panel-answer">
          <div className="panel-state-title">
            Run {opened.runIndex + 1}, round {opened.decision.round}: first answer
          </div>
          <pre className="panel-state">{opened.decision.answer_text}</pre>
        </div>
      )}

      <h3 className="panel-kicker">Source</h3>
      <KeyValueList rows={sourceRows(factory, rows, gateOn)} className="panel-settings" />
      <p className="panel-footnote">{factory.data_label}.</p>
    </aside>
  )
}
