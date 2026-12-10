/** The confidence gate's rule, applied to one run of one decision. */
import type { DecisionRun, Verdict } from './sampleData'

/** An answer at least this sure is accepted as it is (99.75%). */
export const SURE_ENOUGH = 0.9975

/** How many more times the gate asks when the first answer is not sure enough. */
export const REASK_COUNT = 3

/**
 * What the same decisions would cost if every one were re-asked, uncertain or not: the first call and
 * the re-asks for each. The confidence gate exists to stay well below this.
 */
export function callsIfAlwaysReAsked(decisionsAsked: number): number {
  return decisionsAsked * (1 + REASK_COUNT)
}

/** Where a decision sends the run: down its yes or no edge, or to a person. */
export type Route = Verdict | 'person'

/** The word shown for each route. */
export const ROUTE_WORD: Record<Route, string> = {
  yes: 'yes',
  no: 'no',
  person: 'review',
}

/** A verdict as one letter, for compact tables. */
export const VERDICT_LETTER: Record<Verdict, string> = {
  yes: 'Y',
  no: 'N',
}

/**
 * The routing policy in force: its code in the study's documents (shown in the UI only, as an
 * exception to keeping those codes out of code), its tag as the study's records name it, and what it does.
 */
export interface PolicyInfo {
  code: string
  tag: string
  description: string
}

/** The policy a decision is routed by, with the gate off or on. */
export function policyFor(gateOn: boolean): PolicyInfo {
  if (!gateOn) {
    return { code: 'P1', tag: 'single_shot', description: 'Asks the model once and follows its first answer.' }
  }
  return {
    code: 'P5',
    tag: 'confidence_gated',
    description:
      'Follows the first answer if its token probability reaches the acceptance threshold. Otherwise re-asks the ' +
      'model; if every re-ask agrees, that answer stands, and if not, the decision goes to human review.',
  }
}

/** What the gate did with the decision. */
export type GateStep = 'not gated' | 'accepted' | 'settled' | 'sent to a person' | 'round limit'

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
