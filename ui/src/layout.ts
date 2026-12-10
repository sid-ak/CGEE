/**
 * Lay out a factory's graph with ELK's layered algorithm, left to right, and choose where each link
 * leaves and enters its steps.
 *
 * Each routing point's human-review step is kept out of ELK's layers and placed straight above it, so
 * the gate's link rises to it, and its exits to the routing point's yes and no targets run above the
 * graph and down into them. Handles are chosen from the positions ELK gives, and no two links share an
 * entry or an exit, so neither covers the other.
 */
import ELK from 'elkjs/lib/elk.bundled.js'
import type { ElkExtendedEdge } from 'elkjs/lib/elk-api'
import type { FactoryView } from './factoryData'
import { boundDecisions, kindOf, linkRoute, STEP_SIZE, type Route, type StepKind } from './pipeline'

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
  /** Where the link's label goes, when not at the middle of its longest straight run. */
  labelAt?: { x: number; y: number }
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

/** How far above the highest step the review steps sit. */
const REVIEW_RISE = 130

/** How far below a review step's centre its exits' labels sit: in the gap between the review row and the graph. */
const EXIT_LABEL_DROP = 50

/** How far right of a target a review exit turns down, when it enters from the side: half a layer gap. */
const EXIT_GAP = 35

type Point = { x: number; y: number }
type Box = { x: number; y: number; width: number; height: number }

/** Whether a straight, level or upright segment passes through the inside of a box. */
function crosses(from: Point, to: Point, box: Box): boolean {
  const left = Math.min(from.x, to.x)
  const right = Math.max(from.x, to.x)
  const high = Math.min(from.y, to.y)
  const low = Math.max(from.y, to.y)
  return left < box.x + box.width && right > box.x && high < box.y + box.height && low > box.y
}

/** Whether a route passes through none of the boxes. */
function routeIsClear(points: Point[], boxes: Box[]): boolean {
  for (let index = 1; index < points.length; index++) {
    for (const box of boxes) {
      if (crosses(points[index - 1], points[index], box)) return false
    }
  }
  return true
}

/**
 * The route of a review step's exit: out of its right side along the review row, then down into the
 * target's top. When a step sits in the way, such as one stacked above the target, the route turns
 * down just right of the target instead and enters its right side.
 */
function reviewExit(review: Box, target: Box, obstacles: Box[]): { points: Point[]; entry: Side } {
  const start = { x: review.x + review.width, y: review.y + review.height / 2 }
  const top = { x: target.x + target.width / 2, y: target.y }
  const fromAbove = [start, { x: top.x, y: start.y }, top]
  if (routeIsClear(fromAbove, obstacles)) return { points: fromAbove, entry: 'top' }
  const turn = target.x + target.width + EXIT_GAP
  const middle = target.y + target.height / 2
  const fromSide = [start, { x: turn, y: start.y }, { x: turn, y: middle }, { x: target.x + target.width, y: middle }]
  return { points: fromSide, entry: 'right' }
}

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

  // Each routing point's review step sits straight above it, in one row above the highest step.
  let top = Infinity
  for (const step of steps) top = Math.min(top, step.y)
  const reviewLabel = graph.nodes.find((candidate) => candidate.id === graph.review)?.label ?? 'Human Review'
  const decisions = boundDecisions(view)
  for (const decision of decisions) {
    const review = graph.routing[decision].review
    const centre = centres.get(decision)
    if (!review || centre === undefined) continue
    const size = STEP_SIZE.person
    const y = top - REVIEW_RISE
    steps.push({ id: review, kind: 'person', label: reviewLabel, x: centre.x - size.width / 2, y })
    centres.set(review, { x: centre.x, y: y + size.height / 2 })
  }
  const boxes = new Map<string, Box>()
  for (const step of steps) {
    boxes.set(step.id, { x: step.x, y: step.y, ...STEP_SIZE[step.kind] })
  }

  // The DOT's links, then for each review step the link into it and its exits to the routing point's
  // yes and no targets, taken when a person decides.
  const allLinks: { id: string; from: string; to: string; label: string }[] = []
  for (const link of laidLinks) {
    allLinks.push({ id: link.id, from: link.from, to: link.to, label: link.label })
  }
  for (const decision of decisions) {
    const point = graph.routing[decision]
    if (!point.review) continue
    allLinks.push({ id: `${decision}->${point.review}`, from: decision, to: point.review, label: '' })
    for (const target of [point.yes!, point.no!]) {
      allLinks.push({ id: `${point.review}->${target}`, from: point.review, to: target, label: '' })
    }
  }

  const reviews = new Set<string>()
  for (const decision of decisions) {
    const review = graph.routing[decision].review
    if (review) reviews.add(review)
  }
  const usedOut = new Set<string>()
  const usedIn = new Set<string>()
  const links: PlacedLink[] = []
  for (const link of allLinks) {
    const from = centres.get(link.from)
    const to = centres.get(link.to)
    if (from === undefined || to === undefined) continue
    const route = linkRoute(view, link.from, link.to)
    let out: Side
    let entry: Side
    let points = routes.get(link.id)
    let labelAt: Point | undefined
    if (reviews.has(link.from)) {
      const obstacles: Box[] = []
      for (const [id, box] of boxes) {
        if (id !== link.from && id !== link.to) obstacles.push(box)
      }
      const exit = reviewExit(boxes.get(link.from)!, boxes.get(link.to)!, obstacles)
      out = 'right'
      entry = exit.entry
      points = exit.points
      // Every exit turns down once, so its label sits on that turn, just below the review row.
      labelAt = { x: points[1].x, y: points[0].y + EXIT_LABEL_DROP }
    } else {
      const sides = sidesFor(to.x - from.x, to.y - from.y, route)
      out = sides.out.find((side) => !usedOut.has(`${link.from}:${side}`)) ?? sides.out[0]
      entry = sides.in.find((side) => !usedIn.has(`${link.to}:${side}`)) ?? sides.in[0]
    }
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
      points,
      labelAt,
    })
  }
  return { steps, links }
}
