/**
 * Lay out a factory's graph with ELK's layered algorithm, left to right, and choose where each link
 * leaves and enters its steps.
 *
 * Human review is kept out of ELK's layers and placed above the routing points it serves, so the
 * gate's review links rise to it rather than running off to the right. Handles are chosen from the
 * positions ELK gives, and no two links share an entry or an exit, so neither covers the other.
 */
import ELK from 'elkjs/lib/elk.bundled.js'
import type { ElkExtendedEdge } from 'elkjs/lib/elk-api'
import type { FactoryView } from './factoryData'
import { boundDecisions, kindOf, linkRoute, reviewLinkId, STEP_SIZE, type Route, type StepKind } from './pipeline'

export type Side = 'left' | 'right' | 'top' | 'bottom'

export interface PlacedStep {
  id: string
  kind: StepKind
  label: string
  x: number
  y: number
}

export interface PlacedLink {
  id: string
  source: string
  target: string
  sourceHandle: string
  targetHandle: string
  label: string
  route?: Route
  /** The route ELK drew, from start to end, for every link it laid out; review links have none. */
  points?: { x: number; y: number }[]
}

export interface Layout {
  steps: PlacedStep[]
  links: PlacedLink[]
}

const elk = new ELK()

// Layers run left to right and links are drawn as orthogonal routes. Cycles are broken by the order
// the steps are given in, which is the pipeline's own order from start, so only loops run backwards.
const ELK_OPTIONS = {
  'elk.algorithm': 'layered',
  'elk.direction': 'RIGHT',
  'elk.edgeRouting': 'ORTHOGONAL',
  'elk.layered.spacing.nodeNodeBetweenLayers': '70',
  'elk.spacing.nodeNode': '60',
  'elk.layered.cycleBreaking.strategy': 'MODEL_ORDER',
  'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
}

/**
 * Put the steps in the pipeline's order: a depth-first search from start marks the links that loop
 * back to a step still being followed, and the steps are then sorted so every other link runs forward.
 * Steps the search never reaches keep their place in the DOT, after the rest.
 */
function pipelineOrder(ids: string[], links: { id: string; from: string; to: string }[], start: string): string[] {
  const loops = new Set<string>()
  const seen = new Set<string>()
  const onPath = new Set<string>()
  const follow = (node: string): void => {
    seen.add(node)
    onPath.add(node)
    for (const link of links) {
      if (link.from !== node) continue
      if (onPath.has(link.to)) loops.add(link.id)
      else if (!seen.has(link.to)) follow(link.to)
    }
    onPath.delete(node)
  }
  follow(start)

  const waitingOn = new Map<string, number>()
  for (const id of ids) waitingOn.set(id, 0)
  for (const link of links) {
    if (!loops.has(link.id)) waitingOn.set(link.to, (waitingOn.get(link.to) ?? 0) + 1)
  }
  const ordered: string[] = []
  const ready = ids.filter((id) => waitingOn.get(id) === 0)
  while (ready.length > 0) {
    const node = ready.shift()!
    ordered.push(node)
    for (const link of links) {
      if (link.from !== node || loops.has(link.id)) continue
      const waiting = (waitingOn.get(link.to) ?? 0) - 1
      waitingOn.set(link.to, waiting)
      if (waiting === 0) ready.push(link.to)
    }
  }
  for (const id of ids) {
    if (!ordered.includes(id)) ordered.push(id)
  }
  return ordered
}

/** How far above the routing points human review sits. */
const REVIEW_RISE = 130

/** A handle's ID: which way the link goes through it, and the side of the step it is on. */
export function handleId(direction: 'in' | 'out', side: Side): string {
  return `${direction}-${side}`
}

/** The exits and entries to try for a link, best first, from where its target sits relative to its source. */
function sidesFor(dx: number, dy: number, route: Route | undefined): { out: Side[]; in: Side[] } {
  if (route === 'person') return { out: ['top'], in: ['bottom'] }
  // A routing point's no route leaves from the bottom when it can, so yes and no do not share an exit.
  const noFirst: Side[] = route === 'no' ? ['bottom', 'right'] : ['right', 'bottom']
  const sameRow = Math.abs(dy) < 30
  if (sameRow && dx > 0) return { out: noFirst, in: ['left', 'top', 'bottom'] }
  if (sameRow) return { out: ['bottom', 'top'], in: ['bottom', 'top'] }
  if (dy > 0) return { out: ['bottom', 'right'], in: dx > 60 ? ['left', 'top'] : ['top', 'left'] }
  // The target is above: a loop back or a rejoin, which enters from below.
  return { out: dx > 0 ? ['right', 'top'] : ['left', 'top'], in: ['bottom', 'left'] }
}

/** Lay out a factory: ELK positions for every step, human review above, and handles for every link. */
export async function layoutFactory(view: FactoryView): Promise<Layout> {
  const graph = view.graph
  const laidLinks = graph.links.filter((link) => link.to !== graph.review && link.from !== graph.review)
  const ids: string[] = []
  for (const node of graph.nodes) {
    if (node.id !== graph.review) ids.push(node.id)
  }
  const nodes = []
  for (const id of pipelineOrder(ids, laidLinks, graph.start)) {
    const node = graph.nodes.find((candidate) => candidate.id === id)!
    const size = STEP_SIZE[kindOf(view, node.id, node.shape)]
    nodes.push({ id: node.id, width: size.width, height: size.height })
  }
  const edges: ElkExtendedEdge[] = []
  for (const link of laidLinks) {
    edges.push({ id: link.id, sources: [link.from], targets: [link.to] })
  }
  const laidOut = await elk.layout({ id: 'root', layoutOptions: ELK_OPTIONS, children: nodes, edges })

  // ELK's route for each link it laid out: its start, its bends and its end.
  const routes = new Map<string, { x: number; y: number }[]>()
  for (const edge of laidOut.edges ?? []) {
    const section = edge.sections?.[0]
    if (section === undefined) continue
    routes.set(edge.id, [section.startPoint, ...(section.bendPoints ?? []), section.endPoint])
  }

  const centres = new Map<string, { x: number; y: number }>()
  const steps: PlacedStep[] = []
  for (const child of laidOut.children ?? []) {
    const node = graph.nodes.find((candidate) => candidate.id === child.id)!
    const kind = kindOf(view, child.id, node.shape)
    const size = STEP_SIZE[kind]
    steps.push({ id: child.id, kind, label: node.label, x: child.x ?? 0, y: child.y ?? 0 })
    centres.set(child.id, { x: (child.x ?? 0) + size.width / 2, y: (child.y ?? 0) + size.height / 2 })
  }

  // Human review sits above the middle of the routing points it serves, and above the highest step.
  const decisions = boundDecisions(view)
  if (graph.review !== null && decisions.length > 0) {
    let left = Infinity
    let right = -Infinity
    let top = Infinity
    for (const step of steps) {
      top = Math.min(top, step.y)
      if (decisions.includes(step.id)) {
        left = Math.min(left, step.x)
        right = Math.max(right, step.x + STEP_SIZE.decision.width)
      }
    }
    const reviewNode = graph.nodes.find((candidate) => candidate.id === graph.review)!
    const size = STEP_SIZE.person
    const x = (left + right) / 2 - size.width / 2
    const y = top - REVIEW_RISE
    steps.push({ id: reviewNode.id, kind: 'person', label: reviewNode.label, x, y })
    centres.set(reviewNode.id, { x: x + size.width / 2, y: y + size.height / 2 })
  }

  // Every link of the DOT, plus a review link from each bound routing point when there is a review step.
  const allLinks: { id: string; from: string; to: string; label: string }[] = []
  for (const link of graph.links) {
    allLinks.push({ id: link.id, from: link.from, to: link.to, label: link.label })
  }
  if (graph.review !== null) {
    for (const decision of decisions) {
      const id = reviewLinkId(view, decision)
      if (!allLinks.some((link) => link.id === id)) {
        allLinks.push({ id, from: decision, to: graph.review, label: '' })
      }
    }
  }

  const usedOut = new Set<string>()
  const usedIn = new Set<string>()
  const links: PlacedLink[] = []
  for (const link of allLinks) {
    const from = centres.get(link.from)
    const to = centres.get(link.to)
    if (from === undefined || to === undefined) continue
    const route = linkRoute(view, link.from, link.to)
    const sides = sidesFor(to.x - from.x, to.y - from.y, route)
    const out = sides.out.find((side) => !usedOut.has(`${link.from}:${side}`)) ?? sides.out[0]
    const entry = sides.in.find((side) => !usedIn.has(`${link.to}:${side}`)) ?? sides.in[0]
    usedOut.add(`${link.from}:${out}`)
    usedIn.add(`${link.to}:${entry}`)
    links.push({
      id: link.id,
      source: link.from,
      target: link.to,
      sourceHandle: handleId('out', out),
      targetHandle: handleId('in', entry),
      label: link.label,
      route,
      points: routes.get(link.id),
    })
  }
  return { steps, links }
}
