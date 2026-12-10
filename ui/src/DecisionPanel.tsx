/** The side panel for one decision: the prompt, what the model is shown, the policy, and every run. */
import { decide, formatCertainty, policyFor, REASK_COUNT, ROUTE_WORD, SURE_ENOUGH, VERDICT_LETTER } from './gate'
import { asPrompt, DECISIONS } from './pipeline'
import { SAMPLES } from './sampleData'

interface DecisionPanelProps {
  decisionId: string
  gateOn: boolean
  onClose: () => void
}

/** The policy's settings, after its name, as label and value pairs; the thresholds only apply with the gate on. */
function policySettings(gateOn: boolean): [string, string][] {
  const policy = policyFor(gateOn)
  const settings: [string, string][] = []
  if (gateOn) {
    settings.push(['Acceptance Threshold', formatCertainty(SURE_ENOUGH)])
    settings.push(['Re-Ask Count', String(REASK_COUNT)])
  }
  settings.push(['Policy Description', policy.description])
  return settings
}

export function DecisionPanel({ decisionId, gateOn, onClose }: DecisionPanelProps) {
  const spec = DECISIONS[decisionId]
  const sample = SAMPLES[decisionId]
  const policy = policyFor(gateOn)

  return (
    <aside className="panel">
      <div className="panel-header">
        <h3 className="panel-kicker">Decision</h3>
        <button className="panel-close" onClick={onClose} aria-label="Close">
          ×
        </button>
      </div>
      <h2 className="panel-title">{asPrompt(spec.question)}</h2>

      <h3 className="panel-kicker">Model Input</h3>
      <div className="panel-state-title">{sample.stateTitle}</div>
      <pre className="panel-state">{sample.state}</pre>

      <h3 className="panel-kicker">Runs</h3>
      <dl className="panel-settings">
        <div className="panel-setting">
          <dt>Policy</dt>
          <dd>
            {policy.code} · <code>{policy.tag}</code>
          </dd>
        </div>
        {policySettings(gateOn).map(([label, value]) => (
          <div key={label} className="panel-setting">
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="panel-runs">
        <table className="panel-table">
          <thead>
            <tr>
              <th>Run</th>
              <th>First Answer</th>
              <th>Token Probability</th>
              <th>Route</th>
              {gateOn && <th>Re-Asks</th>}
            </tr>
          </thead>
          <tbody>
            {sample.runs.map((run, index) => {
              const outcome = decide(run, gateOn)
              const reasks = outcome.calls > 1 ? run.reasks.map((verdict) => VERDICT_LETTER[verdict]).join('/') : '—'
              return (
                <tr key={index}>
                  <td>{index + 1}</td>
                  <td>
                    <span className={`verdict verdict-${run.first.verdict}`}>{VERDICT_LETTER[run.first.verdict]}</span>
                  </td>
                  <td>{formatCertainty(run.first.certainty)}</td>
                  <td>
                    <span className={`verdict verdict-${outcome.route}`}>{ROUTE_WORD[outcome.route]}</span>
                  </td>
                  {gateOn && <td className="muted">{reasks}</td>}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="panel-footnote">Sample data for the prototype, not study results.</p>
    </aside>
  )
}
