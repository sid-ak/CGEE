/**
 * The software factory: an AI coding pipeline whose decision points are answered by a model.
 *
 * This module lays the pipeline out as steps and links, and walks one run through it. Each fix step
 * loops back to the step that re-produces its decision's evidence, so a decision can be asked in
 * several rounds, up to a cap. Every decision has a link to human review, which the app shows with
 * the gate on; the layout is the same either way.
 */
import { decide, type Outcome, type Route } from './gate'
import { answerFor, RUN_COUNT, SAMPLES, type Verdict } from './sampleData'

export type StepKind = 'start' | 'task' | 'decision' | 'finish' | 'person'

/** A decision point: the question the model answers, and where each verdict leads. */
interface DecisionSpec {
  /** The few words drawn on the graph. */
  short: string
  /** The full question the model is asked. */
  question: string
  yes: string
  no: string
  /** The verdict whose step sits beside the main line rather than on it. */
  side: Verdict
  /** Where the side step loops back to: the step that produces fresh evidence for the decision. */
  retry: string
}

/** Short words that stay lower case inside a title, as in "Clean and Ready?". */
const MINOR_WORDS = new Set(['a', 'an', 'the', 'and', 'but', 'or', 'nor', 'of', 'to', 'in', 'on', 'at', 'for', 'by', 'with'])

/**
 * Put a step's title in title case: every word capitalised except short articles, conjunctions and
 * prepositions inside it. The first and last words are always capitalised, and existing capitals,
 * as in "CGEE", are kept.
 */
export function titleCase(text: string): string {
  const words = text.split(' ')
  const titled: string[] = []
  for (let index = 0; index < words.length; index++) {
    const word = words[index]
    const isInside = index > 0 && index < words.length - 1
    if (isInside && MINOR_WORDS.has(word.toLowerCase())) {
      titled.push(word.toLowerCase())
    } else {
      titled.push(word.charAt(0).toUpperCase() + word.slice(1))
    }
  }
  return titled.join(' ')
}

/** Show a decision's text as the prompt the model is given: in double quotes. */
export function asPrompt(text: string): string {
  return `“${text}”`
}

const TASK_LABELS: Record<string, string> = {
  start: 'Start',
  build: 'Build',
  fix_warnings: 'Fix Warnings',
  run_tests: 'Test',
  add_tests: 'Add Tests',
  finish: 'Finish',
  person: 'Human Review',
}

/** The decisions in the order they come along the main line. */
export const DECISIONS: Record<string, DecisionSpec> = {
  check_coverage: {
    short: 'All Pass?',
    question: 'Do all the game logic checks pass with good coverage?',
    yes: 'build',
    no: 'add_tests',
    side: 'no',
    retry: 'run_tests',
  },
  check_build: {
    short: 'Ready?',
    question: 'Is the build clean and ready to ship?',
    yes: 'finish',
    no: 'fix_warnings',
    side: 'no',
    retry: 'build',
  },
}

// Every decision is asked from the sample file, so a decision missing from it stops the app here.
for (const decisionId of Object.keys(DECISIONS)) {
  if (SAMPLES[decisionId] === undefined) {
    throw new Error(`data/sample/hexfall.json has no answers for the decision ${decisionId}`)
  }
}

/** The place of a decision among all decisions, left to right, used to stagger the gate's entrance. */
export function decisionIndex(decisionId: string): number {
  return Object.keys(DECISIONS).indexOf(decisionId)
}

/** The pipeline's main line, left to right. Each decision's side step, below it, rejoins the line after it. */
const MAIN_LINE = ['start', 'run_tests', 'check_coverage', 'build', 'check_build', 'finish']

/** The named connection points on a step's edges, shared by the layout and the node component. */
export const HANDLE = {
  in: 'in',
  out: 'out',
  /** A decision's exit towards its side step, and the side step's entry. */
  side: 'side',
  sideIn: 'side-in',
  /**
   * A side step's loop back to the main line: out of its left, into the bottom of the step it
   * retries, so it does not share an entry with any other link into that step.
   */
  loopOut: 'loop-out',
  rejoinIn: 'rejoin-in',
  /** A gated decision's exit towards review, and review's entry. */
  review: 'review',
  reviewIn: 'review-in',
} as const

export interface Step {
  id: string
  kind: StepKind
  label: string
  /** The decision this step is, for decision steps. */
  decisionId?: string
  x: number
  y: number
}

export interface Link {
  id: string
  source: string
  target: string
  sourceHandle: string
  targetHandle: string
  /** The route that takes this link; a link without one is taken whenever it is the way on. */
  when?: Route
}

export interface Layout {
  steps: Step[]
  links: Link[]
}

/** Width and height of each kind of step, so steps can be centred on the main line. */
export const STEP_SIZE: Record<StepKind, { width: number; height: number }> = {
  start: { width: 84, height: 40 },
  finish: { width: 84, height: 40 },
  task: { width: 124, height: 44 },
  decision: { width: 136, height: 88 },
  person: { width: 140, height: 44 },
}

const COLUMN_GAP = 84
const SIDE_Y = 120
const PERSON_Y = -130

/** Return the kind of a step on the main line or beside it. */
function kindOf(id: string): StepKind {
  if (id === 'start' || id === 'finish' || id === 'person') {
    return id
  }
  if (id in DECISIONS) {
    return 'decision'
  }
  return 'task'
}

/** How many times a run may reach one decision; the round after that goes to human review. */
export const MAX_ROUNDS = 3

/**
 * Lay out every step and link. The layout is the same with the gate on or off: links to human review
 * always exist, and the app hides them, with the review step, while the gate is off.
 */
export function buildLayout(): Layout {
  const steps: Step[] = []
  const links: Link[] = []
  let x = 0

  /** Place a step centred on `centreX` and `centreY`, its label in title case. */
  function place(id: string, kind: StepKind, centreX: number, centreY: number, label: string, decisionId?: string): void {
    const size = STEP_SIZE[kind]
    steps.push({ id, kind, label: titleCase(label), decisionId, x: centreX - size.width / 2, y: centreY - size.height / 2 })
  }

  /** Place a step on the main line, in the next column along, and return its centre. */
  function placeOnMainLine(id: string, kind: StepKind, label: string, decisionId?: string): number {
    const centreX = x + STEP_SIZE[kind].width / 2
    place(id, kind, centreX, 0, label, decisionId)
    x += STEP_SIZE[kind].width + COLUMN_GAP
    return centreX
  }

  /** Link two steps, by default from the source's main exit to the target's main entry. */
  function addLink(source: string, target: string, extra: Partial<Link> = {}): void {
    links.push({ id: `${source}->${target}`, source, target, sourceHandle: HANDLE.out, targetHandle: HANDLE.in, ...extra })
  }

  for (let index = 0; index < MAIN_LINE.length; index++) {
    const id = MAIN_LINE[index]
    const kind = kindOf(id)

    const label = kind === 'decision' ? DECISIONS[id].short : TASK_LABELS[id]
    const centreX = placeOnMainLine(id, kind, label, kind === 'decision' ? id : undefined)

    if (kind === 'decision') {
      const spec = DECISIONS[id]
      const sideStep = spec[spec.side]
      const mainVerdict: Verdict = spec.side === 'yes' ? 'no' : 'yes'
      // The side step sits under its decision, below the main line.
      place(sideStep, 'task', centreX, SIDE_Y, TASK_LABELS[sideStep])
      addLink(id, sideStep, { when: spec.side, sourceHandle: HANDLE.side, targetHandle: HANDLE.sideIn })
      addLink(id, spec[mainVerdict], { when: mainVerdict })
      // The fix loops back to re-produce the evidence, so the decision is asked again on the new state.
      addLink(sideStep, spec.retry, { sourceHandle: HANDLE.loopOut, targetHandle: HANDLE.rejoinIn })
      addLink(id, 'person', { when: 'person', sourceHandle: HANDLE.review, targetHandle: HANDLE.reviewIn })
    } else if (id !== 'finish') {
      addLink(id, MAIN_LINE[index + 1])
    }
  }

  // Human review is always placed, so the graph's bounds do not change when the gate is switched;
  // the app hides it while the gate is off.
  const decisions = steps.filter((step) => step.kind === 'decision')
  const first = decisions[0]
  const last = decisions[decisions.length - 1]
  const middle = (first.x + last.x + STEP_SIZE.decision.width) / 2
  place('person', 'person', middle, PERSON_Y, TASK_LABELS.person)

  return { steps, links }
}

/** One time a run reached a decision: which round it was there, and what was decided. */
export interface DecisionVisit {
  decisionId: string
  round: number
  outcome: Outcome
  /** Where in the run's steps the decision was reached. */
  stepIndex: number
}

/** The run's most recent visit to a decision among its first `shown` links, if it has reached it yet. */
export function latestVisit(path: RunPath, decisionId: string, shown: number): DecisionVisit | undefined {
  let latest: DecisionVisit | undefined
  for (const visit of path.visits) {
    if (visit.decisionId === decisionId && visit.stepIndex <= shown) {
      latest = visit
    }
  }
  return latest
}

export interface RunPath {
  linkIds: string[]
  stepIds: string[]
  /** Every time the run reached a decision, in order. */
  visits: DecisionVisit[]
  calls: number
  /** How many of those visits asked the model; a visit past the round cap does not. */
  decisionsAsked: number
}

/** Pick the link out of a step, given the route its decision took, if the step belongs to one. */
function chooseLink(outgoing: Link[], route: Route | undefined): Link | undefined {
  if (outgoing.length === 1) {
    return outgoing[0]
  }
  const matching = outgoing.find((link) => link.when === route)
  if (matching !== undefined) {
    return matching
  }
  return outgoing.find((link) => link.when === undefined)
}

/**
 * Decide one visit to a decision. Each round is asked on that round's state; past the round cap the
 * run goes to human review without asking again.
 */
function decideVisit(decisionId: string, runIndex: number, round: number, gateOn: boolean): Outcome {
  if (round > MAX_ROUNDS) {
    return { route: 'person', step: 'round limit', calls: 0 }
  }
  return decide(answerFor(decisionId, runIndex, round), gateOn)
}

/** Walk one sample run from start to the finish or to human review, looping where a fix sends it. */
export function walk(layout: Layout, runIndex: number, gateOn: boolean): RunPath {
  const stepsById = new Map(layout.steps.map((step) => [step.id, step]))
  const path: RunPath = { linkIds: [], stepIds: ['start'], visits: [], calls: 0, decisionsAsked: 0 }
  const rounds: Record<string, number> = {}
  let current = 'start'

  while (current !== 'finish' && current !== 'person') {
    const step = stepsById.get(current)
    let route: Route | undefined
    if (step?.decisionId !== undefined) {
      const decisionId = step.decisionId
      rounds[decisionId] = (rounds[decisionId] ?? 0) + 1
      const outcome = decideVisit(decisionId, runIndex, rounds[decisionId], gateOn)
      path.visits.push({ decisionId, round: rounds[decisionId], outcome, stepIndex: path.stepIds.length - 1 })
      path.calls += outcome.calls
      if (outcome.calls > 0) {
        path.decisionsAsked += 1
      }
      route = outcome.route
    }
    const outgoing = layout.links.filter((link) => link.source === current)
    const link = chooseLink(outgoing, route)
    if (link === undefined) {
      throw new Error(`No way on from step ${current}`)
    }
    path.linkIds.push(link.id)
    path.stepIds.push(link.target)
    current = link.target
  }
  return path
}

export interface Tally {
  /** How many runs took each link at least once. */
  linkCounts: Record<string, number>
  /** How many runs ended at each place: the finish or human review. */
  endings: Record<string, number>
  /** For each decision, across every round of every run, how many took each route and each gate step. */
  decisionCounts: Record<string, Record<string, number>>
  calls: number
  /** How many decisions asked the model, across every run. */
  decisionsAsked: number
  /** How many different paths, loops included, the runs that reached the finish took. */
  pathsToFinish: number
}

/** Add one to a counter in a record, starting it at zero. */
function increment(counts: Record<string, number>, key: string): void {
  counts[key] = (counts[key] ?? 0) + 1
}

/** Walk every sample run and count what happened. */
export function tallyRuns(layout: Layout, gateOn: boolean): Tally {
  const tally: Tally = { linkCounts: {}, endings: {}, decisionCounts: {}, calls: 0, decisionsAsked: 0, pathsToFinish: 0 }
  const pathsToFinish = new Set<string>()
  for (let runIndex = 0; runIndex < RUN_COUNT; runIndex++) {
    const path = walk(layout, runIndex, gateOn)
    // A run that loops takes some links more than once; it counts once for each.
    for (const linkId of new Set(path.linkIds)) {
      increment(tally.linkCounts, linkId)
    }
    const ending = path.stepIds[path.stepIds.length - 1]
    increment(tally.endings, ending)
    for (const visit of path.visits) {
      tally.decisionCounts[visit.decisionId] ??= {}
      increment(tally.decisionCounts[visit.decisionId], visit.outcome.route)
      increment(tally.decisionCounts[visit.decisionId], visit.outcome.step)
    }
    tally.calls += path.calls
    tally.decisionsAsked += path.decisionsAsked
    if (ending === 'finish') {
      pathsToFinish.add(path.linkIds.join(' '))
    }
  }
  tally.pathsToFinish = pathsToFinish.size
  return tally
}
