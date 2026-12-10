/**
 * Sample answers for the prototype, loaded from data/sample/hexfall.json at the repository root:
 * ten runs of each decision from the same pipeline state, and ten more for the state the decision
 * sees after its fix step has run.
 *
 * The file is illustrative, not measured results. It is checked as it loads, so a mistake in it stops
 * the app with a message naming the field, rather than showing wrong figures.
 */
import sampleFile from '../../data/sample/hexfall.json'

export type Verdict = 'yes' | 'no'

/** One answer from the model: the verdict it gave and the probability of that verdict's token (0 to 1). */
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

/** Stop loading with a message that names the field at fault. */
function fail(where: string, problem: string): never {
  throw new Error(`data/sample/hexfall.json, ${where}: ${problem}`)
}

/** Read a field that must be text. */
function readText(value: unknown, where: string): string {
  if (typeof value !== 'string') {
    fail(where, 'expected text')
  }
  return value
}

/** Read a field that must be a list. */
function readList(value: unknown, where: string): unknown[] {
  if (!Array.isArray(value)) {
    fail(where, 'expected a list')
  }
  return value
}

/** Read a field that must be an object with named fields. */
function readObject(value: unknown, where: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    fail(where, 'expected an object')
  }
  return value as Record<string, unknown>
}

/** Read a verdict: "yes" or "no". */
function readVerdict(value: unknown, where: string): Verdict {
  if (value !== 'yes' && value !== 'no') {
    fail(where, 'expected "yes" or "no"')
  }
  return value
}

/** Read one run: its first answer, with a token probability between 0 and 1, and its re-asks. */
function readRun(value: unknown, where: string): DecisionRun {
  const run = readObject(value, where)
  const first = readObject(run.first_answer, `${where}.first_answer`)
  const probability = first.token_probability
  if (typeof probability !== 'number' || probability < 0 || probability > 1) {
    fail(`${where}.first_answer.token_probability`, 'expected a number from 0 to 1')
  }
  const reasks: Verdict[] = []
  const listed = readList(run.reasks, `${where}.reasks`)
  for (let index = 0; index < listed.length; index++) {
    reasks.push(readVerdict(listed[index], `${where}.reasks[${index}]`))
  }
  return { first: { verdict: readVerdict(first.verdict, `${where}.first_answer.verdict`), certainty: probability }, reasks }
}

/** Read one round: the title and lines of what the model is shown, and every run. */
function readRound(value: unknown, where: string): RoundSample {
  const round = readObject(value, where)
  const lines = readList(round.state, `${where}.state`)
  const state: string[] = []
  for (let index = 0; index < lines.length; index++) {
    state.push(readText(lines[index], `${where}.state[${index}]`))
  }
  const listed = readList(round.runs, `${where}.runs`)
  const runs: DecisionRun[] = []
  for (let index = 0; index < listed.length; index++) {
    runs.push(readRun(listed[index], `${where}.runs[${index}]`))
  }
  return { stateTitle: readText(round.state_title, `${where}.state_title`), state: state.join('\n'), runs }
}

/** Read the whole file, and check every round of every decision has the same number of runs. */
function readSampleFile(value: unknown) {
  const file = readObject(value, 'the file')
  const product = readObject(file.product, 'product')
  const decisions = readObject(file.decisions, 'decisions')
  const samples: Record<string, DecisionSample> = {}
  let runCount: number | undefined
  for (const [decisionId, entry] of Object.entries(decisions)) {
    const decision = readObject(entry, `decisions.${decisionId}`)
    const sample = {
      first: readRound(decision.first_round, `decisions.${decisionId}.first_round`),
      afterFix: readRound(decision.after_fix, `decisions.${decisionId}.after_fix`),
    }
    for (const round of [sample.first, sample.afterFix]) {
      runCount ??= round.runs.length
      if (round.runs.length !== runCount) {
        fail(`decisions.${decisionId}`, `every round needs ${runCount} runs, one per sample run`)
      }
    }
    samples[decisionId] = sample
  }
  if (runCount === undefined || runCount === 0) {
    fail('decisions', 'expected at least one decision with at least one run')
  }
  return {
    product: {
      name: readText(product.name, 'product.name'),
      slug: readText(product.slug, 'product.slug'),
      description: readText(product.description, 'product.description'),
    },
    samples,
    runCount,
  }
}

const loaded = readSampleFile(sampleFile)

/** The product the factory is building, named on its page; its slug is its part of the factory's address. */
export const PRODUCT = loaded.product

export const SAMPLES: Record<string, DecisionSample> = loaded.samples

/** How many sample runs each decision has. */
export const RUN_COUNT = loaded.runCount

/** The sample answer for one round of a decision in one run: the first round, or a round after the fix. */
export function answerFor(decisionId: string, runIndex: number, round: number): DecisionRun {
  const sample = SAMPLES[decisionId]
  return round === 1 ? sample.first.runs[runIndex] : sample.afterFix.runs[runIndex]
}
