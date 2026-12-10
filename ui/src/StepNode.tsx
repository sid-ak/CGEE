/** The one node component the graph uses: draws a pipeline step according to its kind. */
import type { CSSProperties } from 'react'
import { Handle, NodeToolbar, Position, useViewportStore, type Node, type NodeProps } from '@xyflow/react'
import { asPrompt, HANDLE, type StepKind } from './pipeline'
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

/** The connection points each kind of step has: where links enter and leave it. */
function Handles({ kind }: { kind: StepKind }) {
  const entersFromLeft = kind !== 'start' && kind !== 'person'
  const leavesToRight = kind !== 'finish' && kind !== 'person'
  return (
    <>
      {entersFromLeft && <Handle type="target" position={Position.Left} id={HANDLE.in} />}
      {leavesToRight && <Handle type="source" position={Position.Right} id={HANDLE.out} />}
      {kind === 'decision' && <Handle type="source" position={Position.Bottom} id={HANDLE.side} />}
      {kind === 'decision' && <Handle type="source" position={Position.Top} id={HANDLE.review} />}
      {kind === 'task' && <Handle type="target" position={Position.Top} id={HANDLE.sideIn} />}
      {kind === 'task' && <Handle type="source" position={Position.Left} id={HANDLE.loopOut} />}
      {(kind === 'task' || kind === 'finish') && (
        <Handle type="target" position={Position.Bottom} id={HANDLE.rejoinIn} />
      )}
      {kind === 'person' && <Handle type="target" position={Position.Bottom} id={HANDLE.reviewIn} />}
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
      <Handles kind={data.kind} />
      <div className="step-text">
        {/* A decision's title is the prompt the model is given, so it is shown in quotes. */}
        <div className="step-label">{data.kind === 'decision' ? asPrompt(data.label) : data.label}</div>
        {data.note && <div className="step-note">{data.note}</div>}
      </div>
    </div>
  )
}
