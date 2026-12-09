/**
 * The one edge component the graph uses: a smooth-step link coloured by the route it stands for, with
 * an HTML label (yes, no or review, and how many runs took it) drawn through the edge label renderer.
 */
import type { CSSProperties } from 'react'
import { BaseEdge, EdgeLabelRenderer, getSmoothStepPath, type Edge, type EdgeProps } from '@xyflow/react'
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

export function RouteEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
  markerEnd,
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
        markerEnd={markerEnd}
        pathLength={1}
        className={classes.join(' ')}
        style={{ stroke: colour, strokeWidth, ...enterIndex }}
      />
      {state === 'travelling' && (
        <circle r={6} fill={colour} className="route-token">
          <animateMotion dur={`${TRAVEL_SECONDS}s`} repeatCount="1" fill="freeze" path={path} />
        </circle>
      )}
      {(route !== undefined || counted) && (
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
            {data?.count !== undefined && (
              <span className="edge-count">
                {data.count}/{data.total}
              </span>
            )}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  )
}
