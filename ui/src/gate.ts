/** The confidence gate's rule, applied to one run of one decision. */
import type { DecisionRun, Verdict } from './sampleData'

/** An answer at least this sure is accepted as it is (99.75%). */
export const SURE_ENOUGH = 0.9975

/** How many more times the gate asks when the first answer is not sure enough. */
export const REASK_COUNT = 3

/** Where a decision sends the run: down its yes or no edge, or to a person. */
export type Route = Verdict | 'person'

/** The word shown for each route. */
export const ROUTE_WORD: Record<Route, string> = {
  yes: 'yes',
  no: 'no',
  person: 'review',
}

/** What the gate did with the decision. */
export type GateStep = 'not gated' | 'accepted' | 'settled' | 'sent to a person'

export interface Outcome {
  route: Route
  step: GateStep
  calls: number
}

/**
 * Decide one run.
 *
 * Without the gate, the first answer is used as it is. With the gate, a first answer that is sure
 * enough is accepted. Otherwise the model is asked again; if every re-ask agrees, that verdict
 * stands, and if not, the decision goes to a person.
 */
export function decide(run: DecisionRun, gateOn: boolean): Outcome {
  if (!gateOn) {
    return { route: run.first.verdict, step: 'not gated', calls: 1 }
  }
  if (run.first.certainty >= SURE_ENOUGH) {
    return { route: run.first.verdict, step: 'accepted', calls: 1 }
  }
  const votes = run.reasks.slice(0, REASK_COUNT)
  const calls = 1 + votes.length
  const everyVoteAgrees = votes.length === REASK_COUNT && votes.every((vote) => vote === votes[0])
  if (everyVoteAgrees) {
    return { route: votes[0], step: 'settled', calls }
  }
  return { route: 'person', step: 'sent to a person', calls }
}

/** Format a certainty as a percentage, with enough digits to tell 99.6% from 99.8%. */
export function formatCertainty(certainty: number): string {
  return `${(certainty * 100).toFixed(certainty >= 0.99 ? 2 : 1)}%`
}
