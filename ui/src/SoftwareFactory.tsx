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
import { formatCertainty, REASK_COUNT } from './gate'
import {
  buildLayout,
  decisionIndex,
  latestVisit,
  MAX_ROUNDS,
  STEP_SIZE,
  tallyRuns,
  walk,
  type DecisionVisit,
  type Layout,
  type RunPath,
  type Step,
  type Tally,
} from './pipeline'
import { answerFor, PRODUCT, RUN_COUNT } from './sampleData'
import { RunSummary, type RunSummaryView } from './RunSummary'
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

/**
 * Whether a single run has finished playing. One tick past the last link lets its dot arrive, then
 * leaves no link travelling.
 */
function runFinished(shown: number, path: RunPath): boolean {
  return shown > path.linkIds.length
}

/** What the canvas is showing: the bare pipeline, one run being played, or the tally of every run. */
type View = { mode: 'idle' } | { mode: 'single'; runIndex: number; shown: number } | { mode: 'replay' }

/** The token probability of a visit's first answer, as a percentage. */
function visitCertainty(visit: DecisionVisit, runIndex: number): string {
  return formatCertainty(answerFor(visit.decisionId, runIndex, visit.round).first.certainty)
}

/**
 * The note a decision shows while a single run passes through it: which round it is, after the
 * first, and with the gate off the answer's token probability. The route taken already shows the
 * verdict, and with the gate on its badge shows the probability.
 */
function singleRunNote(visit: DecisionVisit, runIndex: number): string | undefined {
  const parts: string[] = []
  if (visit.round > 1) {
    parts.push(`Round ${visit.round}`)
  }
  if (visit.outcome.step === 'not gated') {
    parts.push(visitCertainty(visit, runIndex))
  }
  return parts.length > 0 ? parts.join(' · ') : undefined
}

/** What the gate did on a decision while a single run passes through it. */
function singleRunGateNote(visit: DecisionVisit, runIndex: number): string {
  const outcome = visit.outcome
  if (outcome.step === 'round limit') {
    return `round limit of ${MAX_ROUNDS} reached`
  }
  const sure = visitCertainty(visit, runIndex)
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
  reviewHidden: boolean,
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
      const visit = step.decisionId === undefined ? undefined : latestVisit(path, step.decisionId, view.shown)
      if (visit !== undefined) {
        data.note = singleRunNote(visit, view.runIndex)
        if (data.gated) {
          data.gateNote = singleRunGateNote(visit, view.runIndex)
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
      // Hidden, human review still counts when the view is fitted.
      hidden: step.kind === 'person' && reviewHidden,
      width: STEP_SIZE[step.kind].width,
      height: STEP_SIZE[step.kind].height,
      draggable: false,
    }
  })
}

/** Turn the layout's links into React Flow edges, coloured by route and marked up for the current view. */
function toEdges(
  layout: Layout,
  reviewHidden: boolean,
  gateEntering: boolean,
  view: View,
  path: RunPath | null,
  tally: Tally,
): RouteEdgeType[] {
  return layout.links.map((link) => {
    const data: RouteEdgeData = { route: link.when, state: 'plain', entering: gateEntering }
    if (link.when === 'person') {
      data.enterIndex = decisionIndex(link.source)
    }

    if (view.mode === 'single' && path !== null) {
      // A run that loops takes some links more than once: a link is taken once any of its passes
      // has been shown, and travelling while the run is on it now.
      const linksShown = path.linkIds.slice(0, view.shown)
      if (path.linkIds[view.shown - 1] === link.id) {
        data.state = 'travelling'
      } else if (linksShown.includes(link.id)) {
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
      hidden: link.target === 'person' && reviewHidden,
      data,
    }
  })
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

  const layout = useMemo(() => buildLayout(), [])
  const tally = useMemo(() => tallyRuns(layout, gateOn), [layout, gateOn])
  const runIndex = view.mode === 'single' ? view.runIndex : null
  const path = useMemo(() => (runIndex === null ? null : walk(layout, runIndex, gateOn)), [layout, runIndex, gateOn])

  // Light up a single run one link at a time.
  useEffect(() => {
    // One tick past the last link lets its dot arrive, then leaves no link travelling; a dot left
    // travelling would set off again whenever React Flow re-creates the edge.
    if (view.mode !== 'single' || path === null || runFinished(view.shown, path)) {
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

  // What the run summary shows: nothing until something runs.
  let summary: RunSummaryView | null = null
  if (view.mode === 'single' && path !== null) {
    summary = { mode: 'single', runIndex: view.runIndex, done: runFinished(view.shown, path), path }
  } else if (view.mode === 'replay') {
    summary = { mode: 'replay', tally }
  }

  // Human review is shown with the gate on, or when a run without the gate reaches it at the round cap.
  const reviewUsed =
    (view.mode === 'single' && path !== null && path.stepIds[path.stepIds.length - 1] === 'person') ||
    (view.mode === 'replay' && (tally.endings.person ?? 0) > 0)
  const reviewHidden = !gateOn && !reviewUsed

  const nodes = useMemo(
    () => toNodes(layout, gateOn, reviewHidden, gateEntering, view, path, tally, selected),
    [layout, gateOn, reviewHidden, gateEntering, view, path, tally, selected],
  )
  const edges = useMemo(
    () => toEdges(layout, reviewHidden, gateEntering, view, path, tally),
    [layout, reviewHidden, gateEntering, view, path, tally],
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
            {summary !== null && <RunSummary view={summary} />}
            <Panel position="top-right" className="sample-note">
              Sample data
            </Panel>
          </ReactFlow>
        </div>
        {selected && (
          <DecisionPanel decisionId={selected} layout={layout} gateOn={gateOn} onClose={() => setSelected(null)} />
        )}
      </main>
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
