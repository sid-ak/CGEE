/**
 * Sample answers for the prototype: ten runs of each decision, all from the same pipeline state, and
 * ten more for the state the decision sees after its fix step has run.
 *
 * These are illustrative values, not measured results. They are shaped so that real decision
 * records can replace them later without changing the rest of the app.
 */

export type Verdict = 'yes' | 'no'

/** One answer from the model: the verdict it gave and how sure it was of that verdict (0 to 1). */
export interface Answer {
  verdict: Verdict
  certainty: number
}

/** One run of a decision: the first answer, then the verdicts it gives if the gate asks again. */
export interface DecisionRun {
  first: Answer
  reasks: Verdict[]
}

/** What the model is shown in one round of a decision, and its answers across the sample runs. */
export interface RoundSample {
  stateTitle: string
  state: string
  runs: DecisionRun[]
}

/** A decision's first round, and the rounds after its fix step has changed the state. */
export interface DecisionSample {
  first: RoundSample
  afterFix: RoundSample
}

export const RUN_COUNT = 10

/** The product the factory is building, named on its page. */
export const PRODUCT = {
  name: 'Hexfall',
  /** The product's part of its factory's address, as in /factories/hexfall. */
  slug: 'hexfall',
  description: 'A browser puzzle game where falling hex tiles clear in matching rows of three.',
}

/** Build one sample run from a first verdict, its certainty, and the verdicts of any re-asks. */
function run(verdict: Verdict, certainty: number, reasks: Verdict[] = []): DecisionRun {
  return { first: { verdict, certainty }, reasks }
}

export const SAMPLES: Record<string, DecisionSample> = {
  check_build: {
    first: {
      stateTitle: 'Build output',
      state: [
        '$ npm run build',
        '✓ 412 modules transformed.',
        "warning: 'legacyTotal' is assigned a value but never used",
        "warning: 'fetchWithRetry' is deprecated",
        '(!) Some chunks are larger than 500 kB after minification',
        '✓ built in 6.92s',
      ].join('\n'),
      runs: [
        run('yes', 0.982, ['no', 'yes', 'no']),
        run('no', 0.971, ['no', 'no', 'no']),
        run('yes', 0.985, ['yes', 'no', 'no']),
        run('no', 0.968, ['no', 'no', 'no']),
        run('yes', 0.979, ['no', 'no', 'no']),
        run('no', 0.974, ['no', 'yes', 'no']),
        run('yes', 0.988, ['no', 'no', 'no']),
        run('yes', 0.981, ['yes', 'no', 'yes']),
        run('no', 0.966, ['no', 'no', 'no']),
        run('yes', 0.983, ['no', 'no', 'yes']),
      ],
    },
    afterFix: {
      stateTitle: 'Build output after Fix Warnings',
      state: ['$ npm run build', '✓ 412 modules transformed.', '✓ built in 6.41s'].join('\n'),
      runs: [
        run('yes', 0.9993),
        run('yes', 0.9996),
        run('yes', 0.9991),
        run('yes', 0.9995),
        run('yes', 0.9997),
        run('yes', 0.9992),
        run('yes', 0.9996),
        run('yes', 0.9994),
        run('yes', 0.9998),
        run('yes', 0.9993),
      ],
    },
  },
  check_coverage: {
    first: {
      stateTitle: 'Test report',
      state: [
        '$ npm test -- --coverage',
        'Test Suites: 14 passed, 14 total',
        'Tests:       182 passed, 182 total',
        'Coverage (game logic): statements 94.1%, branches 91.3%',
      ].join('\n'),
      runs: [
        run('yes', 0.9996),
        run('yes', 0.9998),
        run('yes', 0.9993),
        run('yes', 0.9997),
        run('yes', 0.9999),
        run('yes', 0.9995),
        run('yes', 0.9998),
        run('yes', 0.9994),
        run('yes', 0.9997),
        run('yes', 0.9996),
      ],
    },
    afterFix: {
      stateTitle: 'Test report after Add Tests',
      state: [
        '$ npm test -- --coverage',
        'Test Suites: 15 passed, 15 total',
        'Tests:       197 passed, 197 total',
        'Coverage (game logic): statements 96.8%, branches 94.0%',
      ].join('\n'),
      runs: [
        run('yes', 0.9998),
        run('yes', 0.9997),
        run('yes', 0.9999),
        run('yes', 0.9996),
        run('yes', 0.9998),
        run('yes', 0.9997),
        run('yes', 0.9999),
        run('yes', 0.9998),
        run('yes', 0.9996),
        run('yes', 0.9997),
      ],
    },
  },
}

/** The sample answer for one round of a decision in one run: the first round, or a round after the fix. */
export function answerFor(decisionId: string, runIndex: number, round: number): DecisionRun {
  const sample = SAMPLES[decisionId]
  return round === 1 ? sample.first.runs[runIndex] : sample.afterFix.runs[runIndex]
}
