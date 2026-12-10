/**
 * The side panel for one decision: the prompt, what the model is shown in each round, the policy,
 * and every round of every run.
 */
import { formatCertainty, policyFor, REASK_COUNT, ROUTE_WORD, SURE_ENOUGH, VERDICT_LETTER, type Outcome } from './gate'
import { KeyValueList, type KeyValueRow } from './KeyValueList'
import { asPrompt, DECISIONS, MAX_ROUNDS, walk, type Layout } from './pipeline'
import { answerFor, RUN_COUNT, SAMPLES, type DecisionRun } from './sampleData'

interface DecisionPanelProps {
  decisionId: string
  layout: Layout
  gateOn: boolean
  onClose: () => void
}

/** One round of the decision in one run: the run, the round, the answer asked for, and the outcome. */
interface RoundRow {
  runIndex: number
  round: number
  /** Absent past the round cap, where the run goes to human review without asking again. */
  answer?: DecisionRun
  outcome: Outcome
}

/** The policy's name and settings as labelled rows; the thresholds only apply with the gate on. */
function policyRows(gateOn: boolean): KeyValueRow[] {
  const policy = policyFor(gateOn)
  const settings: KeyValueRow[] = [
    [
      'Policy',
      <>
        {policy.code} · <code>{policy.tag}</code>
      </>,
    ],
  ]
  if (gateOn) {
    settings.push(['Acceptance Threshold', formatCertainty(SURE_ENOUGH)])
    settings.push(['Re-Ask Count', String(REASK_COUNT)])
  }
  settings.push(['Round Limit', String(MAX_ROUNDS)])
  settings.push(['Policy Description', policy.description])
  return settings
}

/** Every time a run reached this decision, in run order, by walking each sample run. */
function roundRows(decisionId: string, layout: Layout, gateOn: boolean): RoundRow[] {
  const rows: RoundRow[] = []
  for (let runIndex = 0; runIndex < RUN_COUNT; runIndex++) {
    for (const visit of walk(layout, runIndex, gateOn).visits) {
      if (visit.decisionId !== decisionId) {
        continue
      }
      const asked = visit.round <= MAX_ROUNDS
      rows.push({
        runIndex,
        round: visit.round,
        answer: asked ? answerFor(decisionId, runIndex, visit.round) : undefined,
        outcome: visit.outcome,
      })
    }
  }
  return rows
}

export function DecisionPanel({ decisionId, layout, gateOn, onClose }: DecisionPanelProps) {
  const spec = DECISIONS[decisionId]
  const sample = SAMPLES[decisionId]
  const inputs = [
    { round: 'Round 1', ...sample.first },
    { round: 'Later Rounds', ...sample.afterFix },
  ]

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
      {inputs.map((input) => (
        <div key={input.round} className="panel-input">
          <div className="panel-state-title">
            {input.round} · {input.stateTitle}
          </div>
          <pre className="panel-state">{input.state}</pre>
        </div>
      ))}

      <h3 className="panel-kicker">Runs</h3>
      <KeyValueList rows={policyRows(gateOn)} className="panel-settings" />
      <div className="panel-runs">
        <table className="panel-table">
          <thead>
            <tr>
              <th>Run</th>
              <th>Round</th>
              <th>First Answer</th>
              <th>Token Probability</th>
              <th>Route</th>
              {gateOn && <th>Re-Asks</th>}
            </tr>
          </thead>
          <tbody>
            {roundRows(decisionId, layout, gateOn).map((row) => {
              const answer = row.answer
              const reasks =
                answer !== undefined && row.outcome.calls > 1
                  ? answer.reasks.map((verdict) => VERDICT_LETTER[verdict]).join('/')
                  : '—'
              return (
                <tr key={`${row.runIndex}-${row.round}`}>
                  <td>{row.runIndex + 1}</td>
                  <td>{row.round}</td>
                  <td>
                    {answer === undefined ? (
                      '—'
                    ) : (
                      <span className={`verdict verdict-${answer.first.verdict}`}>
                        {VERDICT_LETTER[answer.first.verdict]}
                      </span>
                    )}
                  </td>
                  <td>{answer === undefined ? '—' : formatCertainty(answer.first.certainty)}</td>
                  <td>
                    <span className={`verdict verdict-${row.outcome.route}`}>{ROUTE_WORD[row.outcome.route]}</span>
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
