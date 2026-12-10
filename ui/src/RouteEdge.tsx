/**
 * The one edge component the graph uses: a smooth-step link coloured by the route it stands for, with
 * an HTML label (yes, no or review, and how many runs took it) drawn through the edge label renderer.
 */
import type { CSSProperties } from 'react'
import {
  BaseEdge,
  EdgeLabelRenderer,
  EdgeToolbar,
  getSmoothStepPath,
  Position,
  useViewportStore,
  type Edge,
  type EdgeProps,
} from '@xyflow/react'
import { ROUTE_WORD } from './gate'
import type { Route } from './pipeline'
import { ROUTE_COLOUR } from './theme'

/** Which side of a human-review step a link the gate adds is on, which orders its entrance. */
export type ReviewEntrance = 'into-review' | 'out-of-review'

/** How a link is drawn in the current view. */
export type EdgeState = 'plain' | 'taken' | 'travelling' | 'dimmed'

export type RouteEdgeData = {
  route?: Route
  /** The link's own label from the pipeline, shown in place of its route's word when it has one. */
  label?: string
  state: EdgeState
  /** How many of the runs took this link, shown when every run has been tallied. */
  count?: number
  total?: number
  /** For a link the gate adds, its decision's place among all decisions, which staggers its entrance. */
  enterIndex?: number
  /**
   * Set only while the gate's entrance plays, on a link the gate adds: a link into a human-review step
   * draws first, then the links out of it.
   */
  entering?: ReviewEntrance
  /** The route the layout drew for this link, from its start to its end; absent for a link the layout left out. */
  points?: { x: number; y: number }[]
  /** Where the label goes, when the layout placed it rather than leaving it to the route. */
  labelAt?: { x: number; y: number }
}

export type RouteEdgeType = Edge<RouteEdgeData, 'route'>

/** How long the dot takes to travel one link while a single run plays. */
export const TRAVEL_SECONDS = 0.45

/** The direction a link travels as it enters its target, by the side of the target it enters. */
const ARRIVAL_ANGLE: Record<Position, number> = {
  [Position.Left]: 0,
  [Position.Top]: 90,
  [Position.Right]: 180,
  [Position.Bottom]: -90,
}

/**
 * The arrowhead at the end of a link, drawn by the edge itself rather than as an SVG marker so that it
 * can be styled and animated with the link, such as appearing only once a review link has drawn.
 */
function Arrowhead({ x, y, arrivesAt, colour, scale, className, style }: {
  x: number
  y: number
  arrivesAt: Position
  colour: string
  scale: number
  className: string
  style: CSSProperties
}) {
  return (
    <polygon
      className={className}
      points="-10,-5.5 0,0 -10,5.5"
      fill={colour}
      style={style}
      transform={`translate(${x} ${y}) rotate(${ARRIVAL_ANGLE[arrivesAt]}) scale(${scale})`}
    />
  )
}

/**
 * A callout beside a link's label saying how many of the tallied runs took it, drawn by the edge
 * toolbar. It sits to the right of a link that leaves its step vertically and above one that leaves
 * horizontally, so it does not cover the link, and is scaled with the zoom like the steps.
 */
function RunCountCallout({ edgeId, x, y, vertical, count, total }: {
  edgeId: string
  x: number
  y: number
  vertical: boolean
  count: number
  total: number
}) {
  // The transform is [x, y, zoom]; selecting only the zoom keeps panning from re-rendering the callout.
  const zoom = useViewportStore((state) => state.transform[2])
  return (
    <EdgeToolbar
      edgeId={edgeId}
      x={x}
      y={y}
      isVisible
      alignX={vertical ? 'left' : 'center'}
      alignY={vertical ? 'center' : 'bottom'}
    >
      <div
        className={`run-callout ${vertical ? 'is-beside' : 'is-above'}`}
        style={{ transform: `scale(${zoom})` }}
      >
        <strong>{count}</strong>/{total} runs
      </div>
    </EdgeToolbar>
  )
}

/** The rounding at each bend of a laid-out route. */
const BEND_RADIUS = 10

/** The side of the target a route enters, from the direction of its last segment. */
function arrivalSide(from: { x: number; y: number }, to: { x: number; y: number }): Position {
  if (Math.abs(to.x - from.x) >= Math.abs(to.y - from.y)) {
    return to.x >= from.x ? Position.Left : Position.Right
  }
  return to.y >= from.y ? Position.Top : Position.Bottom
}

/**
 * Draw a laid-out route through its points, rounding each bend, and find where its label goes: the
 * middle of its longest straight run.
 */
function routeThrough(points: { x: number; y: number }[]) {
  let path = `M ${points[0].x} ${points[0].y}`
  for (let index = 1; index < points.length - 1; index++) {
    const before = points[index - 1]
    const corner = points[index]
    const after = points[index + 1]
    const inLength = Math.hypot(corner.x - before.x, corner.y - before.y)
    const outLength = Math.hypot(after.x - corner.x, after.y - corner.y)
    const radius = Math.min(BEND_RADIUS, inLength / 2, outLength / 2)
    const enterX = corner.x - ((corner.x - before.x) / (inLength || 1)) * radius
    const enterY = corner.y - ((corner.y - before.y) / (inLength || 1)) * radius
    const leaveX = corner.x + ((after.x - corner.x) / (outLength || 1)) * radius
    const leaveY = corner.y + ((after.y - corner.y) / (outLength || 1)) * radius
    path += ` L ${enterX} ${enterY} Q ${corner.x} ${corner.y} ${leaveX} ${leaveY}`
  }
  const end = points[points.length - 1]
  path += ` L ${end.x} ${end.y}`

  let longest = 0
  let labelX = points[0].x
  let labelY = points[0].y
  for (let index = 1; index < points.length; index++) {
    const from = points[index - 1]
    const to = points[index]
    const length = Math.hypot(to.x - from.x, to.y - from.y)
    if (length > longest) {
      longest = length
      labelX = (from.x + to.x) / 2
      labelY = (from.y + to.y) / 2
    }
  }
  const first = points[1]
  const leavesVertically = Math.abs(first.y - points[0].y) > Math.abs(first.x - points[0].x)
  const arrivesAt = arrivalSide(points[points.length - 2], end)
  return { path, labelX, labelY, end, arrivesAt, leavesVertically }
}

/** A link drawn along its route, coloured by route, with its label, arrowhead and run count. */
export function RouteEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
}: EdgeProps<RouteEdgeType>) {
  // A link the layout routed follows that route; any other link, such as a review link, is a smooth step.
  let path: string
  let labelX: number
  let labelY: number
  let arrowX = targetX
  let arrowY = targetY
  let arrivesAt = targetPosition
  let leavesVertically = sourcePosition === Position.Top || sourcePosition === Position.Bottom
  if (data?.points !== undefined && data.points.length >= 2) {
    const routed = routeThrough(data.points)
    path = routed.path
    labelX = routed.labelX
    labelY = routed.labelY
    arrowX = routed.end.x
    arrowY = routed.end.y
    arrivesAt = routed.arrivesAt
    leavesVertically = routed.leavesVertically
  } else {
    ;[path, labelX, labelY] = getSmoothStepPath({
      sourceX,
      sourceY,
      sourcePosition,
      targetX,
      targetY,
      targetPosition,
      borderRadius: 12,
    })
  }
  if (data?.labelAt !== undefined) {
    labelX = data.labelAt.x
    labelY = data.labelAt.y
  }
  const state = data?.state ?? 'plain'
  const route = data?.route
  const colour = ROUTE_COLOUR[route ?? 'plain']
  const emphasised = state === 'taken' || state === 'travelling'
  const counted = data?.count !== undefined && data.count > 0
  // The classes the link, its arrowhead and its label share.
  const shared: string[] = []
  if (state === 'dimmed') shared.push('is-dimmed')
  if (data?.entering) shared.push('is-entering', `is-${data.entering}`)
  const sharedClasses = shared.join(' ')
  const enterIndex = { '--enter-index': data?.enterIndex ?? 0 } as CSSProperties
  const strokeWidth = counted ? 1.5 + data.count! * 0.35 : emphasised ? 2.5 : 1.5

  return (
    <>
      <BaseEdge
        id={id}
        path={path}
        pathLength={1}
        className={`route-edge ${sharedClasses}`}
        style={{ stroke: colour, strokeWidth, ...enterIndex }}
      />
      <Arrowhead
        x={arrowX}
        y={arrowY}
        arrivesAt={arrivesAt}
        colour={colour}
        scale={0.8 + strokeWidth * 0.12}
        className={`route-arrow ${sharedClasses}`}
        style={enterIndex}
      />
      {state === 'travelling' && (
        <circle r={6} fill={colour} className="route-token">
          <animateMotion dur={`${TRAVEL_SECONDS}s`} repeatCount="1" fill="freeze" path={path} />
        </circle>
      )}
      {(route !== undefined || data?.label) && (
        <EdgeLabelRenderer>
          <div
            className={`edge-label nodrag nopan ${sharedClasses}`}
            style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`, ...enterIndex }}
          >
            <span className="edge-pill" style={{ background: colour }}>
              {data?.label || (route !== undefined ? ROUTE_WORD[route] : '')}
            </span>
          </div>
        </EdgeLabelRenderer>
      )}
      {route !== undefined && counted && (
        <RunCountCallout
          edgeId={id}
          x={labelX}
          y={labelY}
          vertical={leavesVertically}
          count={data.count!}
          total={data.total!}
        />
      )}
    </>
  )
}
