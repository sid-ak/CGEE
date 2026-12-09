/**
 * The Software Factory page: the factory drawn as a graph, with controls to run it once or ten times
 * and the CGEE confidence gate behind a feature flag.
 */
import { useEffect, useMemo, useState } from 'react'
import {
  Background,
  Controls,
  MiniMap,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  useViewportStore,
  type EdgeTypes,
  type FitViewOptions,
  type NodeTypes,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import './App.css'
import { DecisionPanel } from './DecisionPanel'
import { BackToStartIcon, PlayIcon, RepeatIcon } from './icons'
import { useFlag } from './flags'
import { formatCertainty, REASK_COUNT, type Outcome } from './gate'
import { buildLayout, decisionIndex, STEP_SIZE, tallyRuns, walk, type Layout, type RunPath, type Step, type Tally } from './pipeline'
import { PRODUCT, RUN_COUNT, SAMPLES } from './sampleData'
import { RouteEdge, TRAVEL_SECONDS, type RouteEdgeData, type RouteEdgeType } from './RouteEdge'
import { STEP_COLOUR } from './theme'
import { StepNodeView, type StepNode } from './StepNode'

const NODE_TYPES: NodeTypes = { step: StepNodeView }
const EDGE_TYPES: EdgeTypes = { route: RouteEdge }

/** Fit the whole graph, hidden human review included, so switching the gate does not move it. */
const FIT_VIEW_OPTIONS: FitViewOptions = { padding: '6%', includeHiddenNodes: true }

/** How long each link of a single run takes to light up: the time its dot takes to travel it. */
const STEP_MILLISECONDS = TRAVEL_SECONDS * 1000

/**
 * How long the gate's entrance animation runs after the gate is switched on. Covers the last
 * animation in App.css, the review labels, which end at 3s plus two staggers (3.8s) after the links
 * appear, with room for the links appearing a moment after the switch.
 */
const GATE_ENTRANCE_MILLISECONDS = 4500

/** What the canvas is showing: the bare pipeline, one run being played, or the tally of every run. */
type View = { mode: 'idle' } | { mode: 'single'; runIndex: number; shown: number } | { mode: 'replay' }

/** The note a decision shows while a single run passes through it. */
function singleRunNote(step: Step, outcome: Outcome, runIndex: number): string | undefined {
  // The route taken already shows the verdict, and with the gate on its badge shows the certainty.
  if (outcome.step !== 'not gated') {
    return undefined
  }
  return `${formatCertainty(SAMPLES[step.decisionId!].runs[runIndex].first.certainty)} sure`
}

/** What the gate did on a decision while a single run passes through it. */
function singleRunGateNote(step: Step, outcome: Outcome, runIndex: number): string {
  const sure = formatCertainty(SAMPLES[step.decisionId!].runs[runIndex].first.certainty)
  if (outcome.step === 'accepted') {
    return `${sure} · accepted`
  }
  if (outcome.step === 'settled') {
    return `${sure} · ×${REASK_COUNT} agreed`
  }
  return `${sure} · ×${REASK_COUNT} split`
}

/** The note a step shows once every run has been tallied. */
function tallyNote(step: Step, tally: Tally): string | undefined {
  if (step.kind === 'finish' || step.kind === 'person') {
    return `${tally.endings[step.id] ?? 0}/${RUN_COUNT}`
  }
  // A decision's yes and no counts are already on its links' callouts.
  return undefined
}

/** What the gate did on a decision across every tallied run. */
function tallyGateNote(decisionId: string, tally: Tally): string {
  const counts = tally.decisionCounts[decisionId] ?? {}
  const parts: string[] = []
  if (counts.accepted) parts.push(`${counts.accepted} accepted`)
  if (counts.settled) parts.push(`${counts.settled} agreed`)
  if (counts.person) parts.push(`${counts.person} review`)
  return parts.join(' · ')
}

/** Turn the layout into React Flow nodes, marked up for the current view. */
function toNodes(
  layout: Layout,
  gateOn: boolean,
  gateEntering: boolean,
  view: View,
  path: RunPath | null,
  tally: Tally,
  selected: string | null,
): StepNode[] {
  const reached = new Set(['start'])
  for (const link of layout.links) {
    if ((tally.linkCounts[link.id] ?? 0) > 0) {
      reached.add(link.target)
    }
  }
  const shownSteps = new Set(path === null || view.mode !== 'single' ? [] : path.stepIds.slice(0, view.shown + 1))

  return layout.steps.map((step) => {
    const data: StepNode['data'] = {
      kind: step.kind,
      label: step.label,
      selected: step.decisionId === selected,
      gated: gateOn && step.kind === 'decision',
      entering: gateEntering,
      enterIndex: step.decisionId === undefined ? 0 : decisionIndex(step.decisionId),
    }
    if (view.mode === 'single' && path !== null) {
      data.active = shownSteps.has(step.id)
      data.dimmed = !data.active
      const outcome = step.decisionId === undefined ? undefined : path.outcomes[step.decisionId]
      if (data.active && outcome !== undefined) {
        data.note = singleRunNote(step, outcome, view.runIndex)
        if (data.gated) {
          data.gateNote = singleRunGateNote(step, outcome, view.runIndex)
        }
      }
    } else if (view.mode === 'replay') {
      data.note = tallyNote(step, tally)
      data.dimmed = !reached.has(step.id)
      if (data.gated && step.decisionId !== undefined) {
        data.gateNote = tallyGateNote(step.decisionId, tally)
      }
    }
    return {
      id: step.id,
      type: 'step',
      position: { x: step.x, y: step.y },
      data,
      // Human review only exists with the gate on; hidden, it still counts when the view is fitted.
      hidden: step.kind === 'person' && !gateOn,
      width: STEP_SIZE[step.kind].width,
      height: STEP_SIZE[step.kind].height,
      draggable: false,
    }
  })
}

/** Turn the layout's links into React Flow edges, coloured by route and marked up for the current view. */
function toEdges(layout: Layout, gateEntering: boolean, view: View, path: RunPath | null, tally: Tally): RouteEdgeType[] {
  return layout.links.map((link) => {
    const data: RouteEdgeData = { route: link.when, state: 'plain', entering: gateEntering }
    if (link.when === 'person') {
      data.enterIndex = decisionIndex(link.source)
    }

    if (view.mode === 'single' && path !== null) {
      const position = path.linkIds.indexOf(link.id)
      if (position >= 0 && position === view.shown - 1) {
        data.state = 'travelling'
      } else if (position >= 0 && position < view.shown) {
        data.state = 'taken'
      } else {
        data.state = 'dimmed'
      }
    } else if (view.mode === 'replay') {
      const count = tally.linkCounts[link.id] ?? 0
      data.state = count > 0 ? 'taken' : 'dimmed'
      if (link.when !== undefined) {
        data.count = count
        data.total = RUN_COUNT
      }
    }

    return {
      id: link.id,
      source: link.source,
      target: link.target,
      sourceHandle: link.sourceHandle,
      targetHandle: link.targetHandle,
      type: 'route',
      data,
    }
  })
}

/** One line under the canvas saying what the current view shows. */
function statusText(view: View, path: RunPath | null, tally: Tally): string | null {
  if (view.mode === 'idle') {
    return null
  }
  if (view.mode === 'replay') {
    const pathWord = tally.pathsToFinish === 1 ? 'path' : 'paths'
    const parts = [
      `${RUN_COUNT} runs`,
      `${tally.endings.finish ?? 0} finished by ${tally.pathsToFinish} ${pathWord}`,
    ]
    if ((tally.endings.person ?? 0) > 0) {
      parts.push(`${tally.endings.person} to review`)
    }
    parts.push(`${tally.calls} model calls`)
    return parts.join(' · ')
  }
  const done = path !== null && view.shown > path.linkIds.length
  if (!done || path === null) {
    return `Run ${view.runIndex + 1} of ${RUN_COUNT}…`
  }
  const ending = path.stepIds[path.stepIds.length - 1] === 'person' ? 'sent to review' : 'finished'
  return `Run ${view.runIndex + 1} of ${RUN_COUNT}: ${ending} · ${path.calls} model calls`
}

function Factory() {
  const [gateOn, setGateOn] = useFlag('confidenceGate')
  const [view, setView] = useState<View>({ mode: 'idle' })
  const [nextRun, setNextRun] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  // True only while the gate's entrance plays. React Flow can replace an edge's elements when the
  // graph's data changes, which would restart an animation that ran on every mount; tying it to this
  // window plays it once per switch-on.
  const [gateEntering, setGateEntering] = useState(false)

  useEffect(() => {
    if (!gateEntering) {
      return
    }
    const timer = setTimeout(() => setGateEntering(false), GATE_ENTRANCE_MILLISECONDS)
    return () => clearTimeout(timer)
  }, [gateEntering])
  const { fitView } = useReactFlow()

  const layout = useMemo(() => buildLayout(gateOn), [gateOn])
  const tally = useMemo(() => tallyRuns(layout, gateOn), [layout, gateOn])
  const runIndex = view.mode === 'single' ? view.runIndex : null
  const path = useMemo(() => (runIndex === null ? null : walk(layout, runIndex, gateOn)), [layout, runIndex, gateOn])

  // Light up a single run one link at a time.
  useEffect(() => {
    // One tick past the last link lets its dot arrive, then leaves no link travelling; a dot left
    // travelling would set off again whenever React Flow re-creates the edge.
    if (view.mode !== 'single' || path === null || view.shown > path.linkIds.length) {
      return
    }
    const timer = setTimeout(() => setView({ ...view, shown: view.shown + 1 }), STEP_MILLISECONDS)
    return () => clearTimeout(timer)
  }, [view, path])

  // Refit the graph whenever its layout changes (the gate adds the review links). Every step has an
  // explicit size, so the graph can be fitted from the first render without waiting to measure it.
  useEffect(() => {
    const frame = requestAnimationFrame(() => fitView({ ...FIT_VIEW_OPTIONS, duration: 300 }))
    return () => cancelAnimationFrame(frame)
  }, [layout, fitView])

  // Refit, without animating, whenever the graph's area changes size: the menu opening or collapsing,
  // the decision panel opening or closing, or the window resizing. React Flow records the size it
  // measured, so fitting after that record changes always fits to the new size.
  const width = useViewportStore((state) => state.width)
  const height = useViewportStore((state) => state.height)
  useEffect(() => {
    if (width === 0 || height === 0) {
      return
    }
    fitView(FIT_VIEW_OPTIONS)
  }, [width, height, fitView])

  const nodes = useMemo(
    () => toNodes(layout, gateOn, gateEntering, view, path, tally, selected),
    [layout, gateOn, gateEntering, view, path, tally, selected],
  )
  const status = statusText(view, path, tally)
  const edges = useMemo(
    () => toEdges(layout, gateEntering, view, path, tally),
    [layout, gateEntering, view, path, tally],
  )

  function runOnce(): void {
    setView({ mode: 'single', runIndex: nextRun, shown: 0 })
    setNextRun((nextRun + 1) % RUN_COUNT)
  }

  function switchGate(on: boolean): void {
    setGateOn(on)
    setGateEntering(on)
    setView({ mode: 'idle' })
  }

  return (
    <div className="factory">
      <header className="header">
        <div className="intro">
          <h1>{PRODUCT.name}</h1>
          <p>{PRODUCT.description}</p>
        </div>
        <div className="controls">
          <button
            className="button secondary icon-button"
            onClick={() => setView({ mode: 'idle' })}
            disabled={view.mode === 'idle'}
            aria-label="Back to start"
            title="Back to start"
          >
            <BackToStartIcon />
          </button>
          <button className="button icon-button" onClick={runOnce} aria-label="Play one run" title="Play one run">
            <PlayIcon />
          </button>
          <button
            className="button icon-button"
            onClick={() => setView({ mode: 'replay' })}
            aria-label={`Repeat ${RUN_COUNT} runs`}
            title={`Repeat ${RUN_COUNT} runs`}
          >
            <RepeatIcon />
            <span className="icon-count">{RUN_COUNT}</span>
          </button>
        </div>
        <label className={`flag ${gateOn ? 'flag-on' : ''}`}>
          <input type="checkbox" checked={gateOn} onChange={(event) => switchGate(event.target.checked)} />
          <span className="flag-switch" aria-hidden="true" />
          <span className="flag-text">
            <span className="flag-name">CGEE</span>
            <span className="flag-description">Confidence-Gated Edge Evaluation</span>
          </span>
        </label>
      </header>

      <main className={`body ${selected ? 'with-panel' : ''}`}>
        <div className="canvas">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            edgeTypes={EDGE_TYPES}
            minZoom={0.2}
            nodesConnectable={false}
            elementsSelectable={false}
            onNodeClick={(_, node) => {
              const step = layout.steps.find((candidate) => candidate.id === node.id)
              if (step?.decisionId !== undefined) {
                setSelected(step.decisionId)
              }
            }}
            fitView
            fitViewOptions={FIT_VIEW_OPTIONS}
          >
            <Background gap={22} size={1.5} />
            <MiniMap
              pannable
              zoomable
              nodeColor={(node: StepNode) => STEP_COLOUR[node.data.kind]}
              nodeBorderRadius={6}
            />
            <Controls showInteractive={false} />
            <Panel position="top-right" className="sample-note">
              Sample data
            </Panel>
          </ReactFlow>
        </div>
        {selected && <DecisionPanel decisionId={selected} gateOn={gateOn} onClose={() => setSelected(null)} />}
      </main>
      {status !== null && <footer className="status">{status}</footer>}
    </div>
  )
}

/** The page, with the React Flow state its graph and its toolbars share. */
export function SoftwareFactory() {
  return (
    <ReactFlowProvider>
      <Factory />
    </ReactFlowProvider>
  )
}
