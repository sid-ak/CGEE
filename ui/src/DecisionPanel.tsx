/** The side panel for one decision: what the model is shown, and every sample answer. */
import { decide, formatCertainty, REASK_COUNT, ROUTE_WORD, SURE_ENOUGH } from './gate'
import { DECISIONS } from './pipeline'
import { SAMPLES } from './sampleData'

interface DecisionPanelProps {
  decisionId: string
  gateOn: boolean
  onClose: () => void
}

/** Explain the rule that turns answers into a route, in the words the panel's table uses. */
function RuleText({ gateOn }: { gateOn: boolean }) {
  if (!gateOn) {
    return <p className="panel-rule">Gate off: the first answer is used as it is.</p>
  }
  return (
    <p className="panel-rule">
      Accepted at {formatCertainty(SURE_ENOUGH)} sure or more. Otherwise re-asked {REASK_COUNT} times: if all agree,
      that answer stands; if not, it goes to human review.
    </p>
  )
}

export function DecisionPanel({ decisionId, gateOn, onClose }: DecisionPanelProps) {
  const spec = DECISIONS[decisionId]
  const sample = SAMPLES[decisionId]

  return (
    <aside className="panel">
      <div className="panel-header">
        <div className="panel-kicker">Decision</div>
        <button className="panel-close" onClick={onClose} aria-label="Close">
          ×
        </button>
      </div>
      <h2 className="panel-title">{spec.question}</h2>

      <h3>What the model is shown</h3>
      <div className="panel-state-title">{sample.stateTitle}</div>
      <pre className="panel-state">{sample.state}</pre>

      <h3>Its answers, run by run</h3>
      <RuleText gateOn={gateOn} />
      <table className="panel-table">
        <thead>
          <tr>
            <th>Run</th>
            <th>First answer</th>
            {gateOn && <th>Asked again</th>}
            <th>Route</th>
          </tr>
        </thead>
        <tbody>
          {sample.runs.map((run, index) => {
            const outcome = decide(run, gateOn)
            const askedAgain = outcome.calls > 1 ? run.reasks.join(', ') : '—'
            return (
              <tr key={index}>
                <td>{index + 1}</td>
                <td>
                  <span className={`verdict verdict-${run.first.verdict}`}>{run.first.verdict}</span>{' '}
                  <span className="muted">{formatCertainty(run.first.certainty)} sure</span>
                </td>
                {gateOn && <td className="muted">{askedAgain}</td>}
                <td>
                  <span className={`verdict verdict-${outcome.route}`}>
                    {ROUTE_WORD[outcome.route]}
                  </span>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="panel-footnote">Sample data for the prototype, not study results.</p>
    </aside>
  )
}
