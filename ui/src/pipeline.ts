/**
 * A factory's pipeline as the UI uses it: the kind of each step, the links with the route each stands
 * for, and the figures of the recorded passes. Everything here is read from the exported factory
 * view; the routes themselves were worked out by the exporter from the DOT pipeline and the records.
 */
import type { Decision, FactoryView, Pass } from './factoryData'

export type StepKind = 'start' | 'finish' | 'person' | 'decision' | 'task' | 'tool' | 'fanout' | 'fanin'

/** Where a link leads in terms of the decision behind it: its yes route, its no route, or a person. */
export type Route = 'yes' | 'no' | 'person'

/** What the gate did with one decision. */
export type GateStep = 'not gated' | 'accepted' | 'settled' | 'sent to a person' | 'branched'

/** Width and height of each kind of step. */
export const STEP_SIZE: Record<StepKind, { width: number; height: number }> = {
  start: { width: 84, height: 40 },
  finish: { width: 84, height: 40 },
  task: { width: 124, height: 44 },
  tool: { width: 124, height: 44 },
  fanout: { width: 124, height: 44 },
  fanin: { width: 124, height: 44 },
  decision: { width: 136, height: 88 },
  person: { width: 140, height: 44 },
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

/** The kind of a step: its place in the run, or what its DOT shape says it does. */
export function kindOf(view: FactoryView, nodeId: string, shape: string): StepKind {
  const graph = view.graph
  if (nodeId === graph.start) return 'start'
  if (nodeId === graph.exit) return 'finish'
  if (shape === 'hexagon') return 'person'
  if (shape === 'diamond' || graph.routing[nodeId]?.yes !== undefined) return 'decision'
  if (shape === 'parallelogram') return 'tool'
  if (shape === 'component') return 'fanout'
  if (shape === 'tripleoctagon') return 'fanin'
  return 'task'
}

/** Of a pair kept for each gate setting, the one shown: the gated one with the gate on, the other with it off. */
export function policyFor<Value>(policies: { off: Value; on: Value }, gateOn: boolean): Value {
  return gateOn ? policies.on : policies.off
}

/** The bound routing points, in the order the DOT lists them. */
export function boundDecisions(view: FactoryView): string[] {
  const bound: string[] = []
  for (const node of view.graph.nodes) {
    if (view.graph.routing[node.id]?.yes !== undefined) {
      bound.push(node.id)
    }
  }
  return bound
}

/**
 * The bound routing point a human-review step decides for, or undefined when the step is not a review
 * step. Only a bound routing point has yes and no for its review step to lead to.
 */
export function reviewedDecision(view: FactoryView, stepId: string): string | undefined {
  for (const [node, point] of Object.entries(view.graph.routing)) {
    if (point.yes !== undefined && point.review === stepId) return node
  }
  return undefined
}

/** Whether a step is a routing point's human-review step. */
export function isReviewStep(view: FactoryView, stepId: string): boolean {
  return reviewedDecision(view, stepId) !== undefined
}

/** Every routing point's human-review step, in the order the DOT lists the routing points. */
export function reviewSteps(view: FactoryView): string[] {
  const steps: string[] = []
  for (const decision of boundDecisions(view)) {
    const review = view.graph.routing[decision].review
    if (review) steps.push(review)
  }
  return steps
}

/**
 * The route a link stands for: out of a bound routing point to its yes or no target or to its review
 * step, or out of a review step to the same yes or no target, chosen by a person.
 */
export function linkRoute(view: FactoryView, from: string, to: string): Route | undefined {
  const reviewed = reviewedDecision(view, from)
  const point = view.graph.routing[reviewed ?? from]
  if (point?.yes === undefined) return undefined
  if (reviewed === undefined && to === point.review) return 'person'
  if (to === point.yes) return 'yes'
  if (to === point.no) return 'no'
  return undefined
}

/** Where a recorded decision sent the run. */
export function decisionRoute(decision: Decision): Route {
  if (decision.decision === null) return 'person'
  return decision.decision ? 'yes' : 'no'
}

/** What the gate did, from the decision record's gate branch. */
export function gateStep(decision: Decision): GateStep {
  switch (decision.gate_branch) {
    case 'single_shot':
      return 'not gated'
    case 'accepted':
      return 'accepted'
    case 'settled':
      return 'settled'
    case 'branched':
      return 'branched'
    default:
      return 'sent to a person'
  }
}

/** Where in a pass's path each of its decisions was made, so a playing run can show the latest one. */
export function decisionSteps(pass: Pass): Map<number, Decision> {
  const steps = new Map<number, Decision>()
  let next = 0
  for (let index = 0; index < pass.path.length; index++) {
    const decision = pass.decisions[next]
    if (decision !== undefined && decision.node === pass.path[index]) {
      steps.set(index, decision)
      next += 1
    }
  }
  return steps
}

export interface Tally {
  /** How many passes took each link at least once. */
  linkCounts: Record<string, number>
  /** How many passes ended at each step: the exit or human review. */
  endings: Record<string, number>
  /** For each routing point, across every decision, how many took each route and each gate step. */
  decisionCounts: Record<string, Record<string, number>>
  calls: number
  /** How many different paths, loops included, the passes that reached the exit took. */
  pathsToFinish: number
}

/** Add one to a counter in a record, starting it at zero. */
function increment(counts: Record<string, number>, key: string): void {
  counts[key] = (counts[key] ?? 0) + 1
}

/** The model calls one pass made. */
export function passCalls(pass: Pass): number {
  let calls = 0
  for (const decision of pass.decisions) {
    calls += decision.calls
  }
  return calls
}

/** Count what every recorded pass of one policy did. */
export function tallyPasses(view: FactoryView, passes: Pass[]): Tally {
  const tally: Tally = { linkCounts: {}, endings: {}, decisionCounts: {}, calls: 0, pathsToFinish: 0 }
  const pathsToFinish = new Set<string>()
  for (const pass of passes) {
    // A pass that loops takes some links more than once; it counts once for each.
    for (const linkId of new Set(pass.links)) {
      increment(tally.linkCounts, linkId)
    }
    const ending = pass.path[pass.path.length - 1]
    increment(tally.endings, ending)
    for (const decision of pass.decisions) {
      tally.decisionCounts[decision.node] ??= {}
      increment(tally.decisionCounts[decision.node], decisionRoute(decision))
      increment(tally.decisionCounts[decision.node], gateStep(decision))
    }
    tally.calls += passCalls(pass)
    if (ending === view.graph.exit) {
      pathsToFinish.add(pass.links.join(' '))
    }
  }
  tally.pathsToFinish = pathsToFinish.size
  return tally
}
