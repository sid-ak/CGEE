/** How the gate's results are written on screen: verdicts, routes and token probabilities. */
import type { Decision } from './factoryData'
import type { Route } from './pipeline'

/** The word shown for each route. */
export const ROUTE_WORD: Record<Route, string> = {
  yes: 'yes',
  no: 'no',
  person: 'review',
}

/** A verdict as one letter, for compact tables: Y, N, or a dash for an answer with no verdict. */
export function verdictLetter(verdict: boolean | null): string {
  if (verdict === null) return '—'
  return verdict ? 'Y' : 'N'
}

/** Format a token probability as a percentage, with enough digits to tell 99.6% from 99.8%. */
export function formatCertainty(certainty: number): string {
  return `${(certainty * 100).toFixed(certainty >= 0.99 ? 2 : 1)}%`
}

/** The token probability of a decision's first answer, or a dash when it gave none. */
export function firstProbability(decision: Decision): string {
  return decision.first_probability === null ? '—' : formatCertainty(decision.first_probability)
}
