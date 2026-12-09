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
import { ROUTE_WORD, type Route } from './gate'
import { ROUTE_COLOUR } from './theme'

/** How a link is drawn in the current view. */
export type EdgeState = 'plain' | 'taken' | 'travelling' | 'dimmed'

export type RouteEdgeData = {
  route?: Route
  state: EdgeState
  /** How many of the runs took this link, shown when every run has been tallied. */
  count?: number
  total?: number
  /** For a link to review, its decision's place among all decisions, which staggers its entrance. */
  enterIndex?: number
  /** The gate's entrance animation is playing. */
  entering?: boolean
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
  const [path, labelX, labelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
    borderRadius: 12,
  })
  const state = data?.state ?? 'plain'
  const route = data?.route
  const colour = ROUTE_COLOUR[route ?? 'plain']
  const emphasised = state === 'taken' || state === 'travelling'
  const counted = data?.count !== undefined && data.count > 0
  const classes = ['route-edge']
  if (state === 'dimmed') classes.push('is-dimmed')
  if (route === 'person') classes.push('is-review')
  if (data?.entering) classes.push('is-entering')
  const enterIndex = { '--enter-index': data?.enterIndex ?? 0 } as CSSProperties
  const strokeWidth = counted ? 1.5 + data.count! * 0.35 : emphasised ? 2.5 : 1.5

  return (
    <>
      <BaseEdge
        id={id}
        path={path}
        pathLength={1}
        className={classes.join(' ')}
        style={{ stroke: colour, strokeWidth, ...enterIndex }}
      />
      <Arrowhead
        x={targetX}
        y={targetY}
        arrivesAt={targetPosition}
        colour={colour}
        scale={0.8 + strokeWidth * 0.12}
        className={classes.join(' ').replace('route-edge', 'route-arrow')}
        style={enterIndex}
      />
      {state === 'travelling' && (
        <circle r={6} fill={colour} className="route-token">
          <animateMotion dur={`${TRAVEL_SECONDS}s`} repeatCount="1" fill="freeze" path={path} />
        </circle>
      )}
      {route !== undefined && (
        <EdgeLabelRenderer>
          <div
            className={`edge-label nodrag nopan ${state === 'dimmed' ? 'is-dimmed' : ''} ${route === 'person' ? 'is-review' : ''} ${data?.entering ? 'is-entering' : ''}`}
            style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`, ...enterIndex }}
          >
            {route !== undefined && (
              <span className="edge-pill" style={{ background: colour }}>
                {ROUTE_WORD[route]}
              </span>
            )}
          </div>
        </EdgeLabelRenderer>
      )}
      {route !== undefined && counted && (
        <RunCountCallout
          edgeId={id}
          x={labelX}
          y={labelY}
          vertical={sourcePosition === Position.Top || sourcePosition === Position.Bottom}
          count={data.count!}
          total={data.total!}
        />
      )}
    </>
  )
}
