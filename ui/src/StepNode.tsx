/** The one node component the graph uses: draws a pipeline step according to its kind. */
import type { CSSProperties } from 'react'
import { Handle, NodeToolbar, Position, useViewportStore, type Node, type NodeProps } from '@xyflow/react'
import { handleId, type Side } from './layout'
import { asPrompt, type StepKind } from './pipeline'
import { STEP_COLOUR } from './theme'

export type StepNodeData = {
  kind: StepKind
  label: string
  /** A short line under the label, such as how many runs took each route. */
  note?: string
  /** On the path of the run being shown. */
  active?: boolean
  /** Off the path of the run being shown, or taken by no run. */
  dimmed?: boolean
  selected?: boolean
  /** A decision with the CGEE gate on it, shown by a badge on its incoming side. */
  gated?: boolean
  /** What the gate did, shown in the badge. */
  gateNote?: string
  /** The decision's place among all decisions, which staggers the gate's entrance animation. */
  enterIndex?: number
  /** The gate's entrance animation is playing. */
  entering?: boolean
}

export type StepNode = Node<StepNodeData, 'step'>

/** A decision drawn as a diamond behind its question. */
function Diamond() {
  return (
    <svg className="diamond" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      <polygon points="50,1 99,50 50,99 1,50" />
    </svg>
  )
}

const SIDES: { side: Side; position: Position }[] = [
  { side: 'left', position: Position.Left },
  { side: 'right', position: Position.Right },
  { side: 'top', position: Position.Top },
  { side: 'bottom', position: Position.Bottom },
]

/**
 * The connection points every step has: an entry and an exit on each side. The layout picks one of
 * each per link from where the steps sit, so any pipeline's links can be drawn without sharing a point.
 */
function Handles() {
  return (
    <>
      {SIDES.map(({ side, position }) => (
        <Handle key={`in-${side}`} type="target" position={position} id={handleId('in', side)} />
      ))}
      {SIDES.map(({ side, position }) => (
        <Handle key={`out-${side}`} type="source" position={position} id={handleId('out', side)} />
      ))}
    </>
  )
}

/**
 * The CGEE badge on a gated decision, drawn by the node toolbar on the decision's incoming side.
 *
 * A node toolbar keeps its size whatever the zoom; this one is scaled by the zoom, anchored at the
 * diamond, so it stays in proportion with the graph and does not cover the step before it.
 */
interface GateBadgeProps {
  note?: string
  dimmed?: boolean
  entering?: boolean
  enterIndex: number
}

/** The CGEE badge above a gated decision, with what the gate did there. */
function GateBadge({ note, dimmed, entering, enterIndex }: GateBadgeProps) {
  // The transform is [x, y, zoom]; selecting only the zoom keeps panning from re-rendering the badge.
  const zoom = useViewportStore((state) => state.transform[2])
  return (
    <NodeToolbar isVisible position={Position.Left} align="start" offset={-6}>
      <div
        className={`gate-badge ${dimmed ? 'is-dimmed' : ''} ${entering ? 'is-entering' : ''}`}
        style={{ transform: `scale(${zoom})`, '--enter-index': enterIndex } as CSSProperties}
      >
        <div className="gate-badge-name">CGEE</div>
        {note && <div className="gate-badge-note">{note}</div>}
      </div>
    </NodeToolbar>
  )
}

/** A step of the pipeline, drawn by its kind, with its note and, when gated, its CGEE badge. */
export function StepNodeView({ data }: NodeProps<StepNode>) {
  const classes = ['step', `step-${data.kind}`]
  if (data.active) classes.push('is-active')
  if (data.dimmed) classes.push('is-dimmed')
  if (data.selected) classes.push('is-selected')
  if (data.gated) classes.push('is-gated')
  if (data.entering) classes.push('is-entering')

  return (
    <div
      className={classes.join(' ')}
      style={{ '--step-colour': STEP_COLOUR[data.kind], '--enter-index': data.enterIndex ?? 0 } as CSSProperties}
    >
      {data.gated && (
        <GateBadge note={data.gateNote} dimmed={data.dimmed} entering={data.entering} enterIndex={data.enterIndex ?? 0} />
      )}
      {data.kind === 'decision' && <Diamond />}
      <Handles />
      <div className="step-text">
        {/* A decision's title is the prompt the model is given, so it is shown in quotes. */}
        <div className="step-label">{data.kind === 'decision' ? asPrompt(data.label) : data.label}</div>
        {data.note && <div className="step-note">{data.note}</div>}
      </div>
    </div>
  )
}
