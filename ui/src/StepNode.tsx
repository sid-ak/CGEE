/** The one node component the graph uses: draws a pipeline step according to its kind. */
import type { CSSProperties } from 'react'
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import { HANDLE, type StepKind } from './pipeline'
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
      {kind === 'task' && <Handle type="target" position={Position.Top} id={HANDLE.sideIn} />}
      {kind === 'gate' && <Handle type="source" position={Position.Top} id={HANDLE.review} />}
      {kind === 'person' && <Handle type="target" position={Position.Bottom} id={HANDLE.reviewIn} />}
    </>
  )
}

export function StepNodeView({ data }: NodeProps<StepNode>) {
  const classes = ['step', `step-${data.kind}`]
  if (data.active) classes.push('is-active')
  if (data.dimmed) classes.push('is-dimmed')
  if (data.selected) classes.push('is-selected')

  return (
    <div className={classes.join(' ')} style={{ '--step-colour': STEP_COLOUR[data.kind] } as CSSProperties}>
      {data.kind === 'decision' && <Diamond />}
      <Handles kind={data.kind} />
      <div className="step-text">
        <div className="step-label">{data.label}</div>
        {data.note && <div className="step-note">{data.note}</div>}
      </div>
    </div>
  )
}
