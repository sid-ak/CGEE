/**
 * A factory's page: its pipeline drawn as a graph, with controls to play one recorded pass or tally
 * them all, and the CGEE confidence gate behind a feature flag. Which factory is shown comes from the
 * address; everything drawn comes from the factory's exported data.
 */
import { useEffect, useMemo, useState, type CSSProperties } from 'react'
import { useParams } from 'react-router'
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
import {
  useFactory,
  useFactoryIndex,
  useGateConfig,
  usePolicyCatalogue,
  type Decision,
  type FactoryView,
  type Pass,
} from './factoryData'
import { policyDetails, reviewLabel, type PolicyDetails } from './policies'
import { useFlag } from './flags'
import { firstProbability } from './gate'
import { BackToStartIcon, PlayIcon, RepeatIcon } from './icons'
import { layoutFactory, type Layout, type PlacedStep } from './layout'
import {
  boundDecisions,
  decisionSteps,
  gateStep,
  isReviewStep,
  passCalls,
  policyFor,
  reviewedDecision,
  reviewSteps,
  STEP_SIZE,
  tallyPasses,
  type Tally,
} from './pipeline'
import { RouteEdge, TRAVEL_SECONDS, type RouteEdgeData, type RouteEdgeType } from './RouteEdge'
import { RunSummary, type RunSummaryView } from './RunSummary'
import { StepNodeView, type StepNode } from './StepNode'
import { STEP_COLOUR } from './theme'

const NODE_TYPES: NodeTypes = { step: StepNodeView }
const EDGE_TYPES: EdgeTypes = { route: RouteEdge }

/** Fit the whole graph, hidden human review included, so switching the gate does not move it. */
const FIT_VIEW_OPTIONS: FitViewOptions = { padding: '6%', includeHiddenNodes: true }

/** How long each link of a single run takes to light up: the time its dot takes to travel it. */
const STEP_MILLISECONDS = TRAVEL_SECONDS * 1000

/** The gap between one decision's entrance and the next, given to App.css as --gate-stagger. */
const GATE_STAGGER_MILLISECONDS = 400

/**
 * How long the gate's entrance runs for its first decision. Covers the last animation in App.css,
 * the labels on the links out of review, which end 4.2s after the links appear, with room for the
 * links appearing a moment after the switch.
 */
const GATE_ENTRANCE_BASE_MILLISECONDS = 4700

/** How long the gate's entrance runs: the first decision's entrance, then one stagger per decision after it. */
function gateEntranceMilliseconds(decisionCount: number): number {
  const laterDecisions = Math.max(decisionCount - 1, 0)
  return GATE_ENTRANCE_BASE_MILLISECONDS + laterDecisions * GATE_STAGGER_MILLISECONDS
}

/** What the canvas is showing: the bare pipeline, one pass being played, or the tally of every pass. */
type View = { mode: 'idle' } | { mode: 'single'; runIndex: number; shown: number } | { mode: 'replay' }

/**
 * Whether a single run has finished playing. One tick past the last link lets its dot arrive, then
 * leaves no link travelling.
 */
function runFinished(shown: number, pass: Pass): boolean {
  return shown > pass.links.length
}

/**
 * The note a decision shows while a single run passes through it: which round it is, after the
 * first, and with the gate off the answer's token probability. The route taken already shows the
 * verdict, and with the gate on its badge shows the probability.
 */
function singleRunNote(decision: Decision): string | undefined {
  const parts: string[] = []
  if (decision.round > 1) {
    parts.push(`Round ${decision.round}`)
  }
  if (gateStep(decision) === 'not gated') {
    parts.push(firstProbability(decision))
  }
  return parts.length > 0 ? parts.join(' · ') : undefined
}

/** How the re-asks voted, unanimous or split, as in "×3 agreed" or "×3 2–1". */
function voteNote(decision: Decision): string {
  let yes = 0
  let no = 0
  for (const verdict of decision.reasks) {
    if (verdict === true) yes += 1
    if (verdict === false) no += 1
  }
  const asked = decision.reasks.length
  if (yes === asked || no === asked) return `×${asked} agreed`
  return `×${asked} ${Math.max(yes, no)}–${Math.min(yes, no)}`
}

/** What the gate did on a decision while a single run passes through it. */
function singleRunGateNote(decision: Decision): string {
  const sure = firstProbability(decision)
  const step = gateStep(decision)
  if (step === 'accepted') return `${sure} · accepted`
  if (step === 'settled') return `${sure} · ${voteNote(decision)}`
  if (step === 'sent to a person' && decision.reasks.length > 0) return `${sure} · ${voteNote(decision).replace('agreed', 'split')}`
  return `${sure} · ${step}`
}

/** What the gate did on a decision across every tallied run, leaving out what never happened. */
function tallyGateNote(node: string, tally: Tally): string {
  const counts = tally.decisionCounts[node] ?? {}
  const parts: string[] = []
  if (counts.accepted) parts.push(`${counts.accepted} accepted`)
  if (counts.settled) parts.push(`${counts.settled} settled`)
  if (counts['sent to a person']) parts.push(`${counts['sent to a person']} review`)
  return parts.join(' · ')
}

/** Turn the laid-out steps into React Flow nodes, marked up for the current view. */
function toNodes(
  factory: FactoryView,
  layout: Layout,
  gateOn: boolean,
  reviewHidden: boolean,
  gateEntering: boolean,
  view: View,
  pass: Pass | null,
  tally: Tally,
  selected: string | null,
): StepNode[] {
  const decisions = boundDecisions(factory)
  const reached = new Set([factory.graph.start])
  for (const link of layout.links) {
    if ((tally.linkCounts[link.id] ?? 0) > 0) {
      reached.add(link.target)
    }
  }

  // While one run plays: the steps it has reached so far, and the latest decision at each.
  const shownSteps = new Set<string>()
  const latest = new Map<string, Decision>()
  if (view.mode === 'single' && pass !== null) {
    const steps = decisionSteps(pass)
    for (let index = 0; index <= Math.min(view.shown, pass.path.length - 1); index++) {
      shownSteps.add(pass.path[index])
      const decision = steps.get(index)
      if (decision !== undefined) latest.set(decision.node, decision)
    }
  }

  return layout.steps.map((step: PlacedStep) => {
    const isDecision = decisions.includes(step.id)
    const data: StepNode['data'] = {
      kind: step.kind,
      label: step.label,
      selected: step.id === selected,
      gated: gateOn && isDecision,
      // Only what the gate adds makes an entrance: its decisions' badges and the review steps. A human
      // gate that is part of the pipeline was there all along.
      entering: gateEntering && (isDecision || isReviewStep(factory, step.id)),
      enterIndex: isDecision ? decisions.indexOf(step.id) : 0,
    }
    if (view.mode === 'single' && pass !== null) {
      data.active = shownSteps.has(step.id)
      data.dimmed = !data.active
      const decision = latest.get(step.id)
      if (decision !== undefined) {
        data.note = singleRunNote(decision)
        if (data.gated) data.gateNote = singleRunGateNote(decision)
      }
    } else if (view.mode === 'replay') {
      data.dimmed = !reached.has(step.id)
      if (step.id === factory.graph.exit || isReviewStep(factory, step.id)) {
        data.note = `${tally.endings[step.id] ?? 0}/${factory.run_count}`
      }
      if (data.gated) data.gateNote = tallyGateNote(step.id, tally)
    }
    return {
      id: step.id,
      type: 'step',
      position: { x: step.x, y: step.y },
      data,
      // Hidden, human review still counts when the view is fitted.
      hidden: isReviewStep(factory, step.id) && reviewHidden,
      width: STEP_SIZE[step.kind].width,
      height: STEP_SIZE[step.kind].height,
      draggable: false,
    }
  })
}

/** Turn the laid-out links into React Flow edges, coloured by route and marked up for the current view. */
function toEdges(
  factory: FactoryView,
  layout: Layout,
  reviewHidden: boolean,
  gateEntering: boolean,
  view: View,
  pass: Pass | null,
  tally: Tally,
): RouteEdgeType[] {
  const decisions = boundDecisions(factory)
  return layout.links.map((link) => {
    const data: RouteEdgeData = {
      route: link.route,
      label: link.label,
      points: link.points,
      labelAt: link.labelAt,
      state: 'plain',
    }
    // The links the gate adds: into a routing point's human-review step, and out of it to yes and no.
    const intoReview = reviewedDecision(factory, link.target)
    const reviewed = intoReview ?? reviewedDecision(factory, link.source)
    if (reviewed !== undefined) {
      data.enterIndex = decisions.indexOf(reviewed)
      if (gateEntering) data.entering = intoReview !== undefined ? 'into-review' : 'out-of-review'
    }
    if (view.mode === 'single' && pass !== null) {
      // A run that loops takes some links more than once: a link is taken once any of its passes
      // has been shown, and travelling while the run is on it now.
      const linksShown = pass.links.slice(0, view.shown)
      if (pass.links[view.shown - 1] === link.id) {
        data.state = 'travelling'
      } else if (linksShown.includes(link.id)) {
        data.state = 'taken'
      } else {
        data.state = 'dimmed'
      }
    } else if (view.mode === 'replay') {
      const count = tally.linkCounts[link.id] ?? 0
      data.state = count > 0 ? 'taken' : 'dimmed'
      if (link.route !== undefined) {
        data.count = count
        data.total = factory.run_count
      }
    }
    return {
      id: link.id,
      source: link.source,
      target: link.target,
      sourceHandle: link.sourceHandle,
      targetHandle: link.targetHandle,
      type: 'route',
      hidden: reviewed !== undefined && reviewHidden,
      data,
    }
  })
}

/** A loaded, laid-out factory: its header, run controls, gate switch, graph and decision panel. */
function Factory({
  factory,
  layout,
  policies,
}: {
  factory: FactoryView
  layout: Layout
  policies: { off: PolicyDetails; on: PolicyDetails }
}) {
  const [gateOn, setGateOn] = useFlag('confidenceGate')
  const [view, setView] = useState<View>({ mode: 'idle' })
  const [nextRun, setNextRun] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  // True only while the gate's entrance plays. React Flow can replace an edge's elements when the
  // graph's data changes, which would restart an animation that ran on every mount; tying it to this
  // window plays it once per switch-on.
  const [gateEntering, setGateEntering] = useState(false)
  const { fitView } = useReactFlow()

  const entranceMilliseconds = gateEntranceMilliseconds(boundDecisions(factory).length)
  useEffect(() => {
    if (!gateEntering) return
    const timer = setTimeout(() => setGateEntering(false), entranceMilliseconds)
    return () => clearTimeout(timer)
  }, [gateEntering, entranceMilliseconds])

  const policy = policyFor(factory.policies, gateOn)
  const tally = useMemo(() => tallyPasses(factory, policy.passes), [factory, policy])
  const pass = view.mode === 'single' ? policy.passes[view.runIndex] : null

  // Light up a single run one link at a time.
  useEffect(() => {
    if (view.mode !== 'single' || pass === null || runFinished(view.shown, pass)) return
    const timer = setTimeout(() => setView({ ...view, shown: view.shown + 1 }), STEP_MILLISECONDS)
    return () => clearTimeout(timer)
  }, [view, pass])

  // Refit, without animating, whenever the graph's area changes size: the menu opening or collapsing,
  // the decision panel opening or closing, or the window resizing. React Flow records the size it
  // measured, so fitting after that record changes always fits to the new size.
  const width = useViewportStore((state) => state.width)
  const height = useViewportStore((state) => state.height)
  useEffect(() => {
    if (width === 0 || height === 0) return
    fitView(FIT_VIEW_OPTIONS)
  }, [width, height, layout, fitView])

  // What the run summary shows: nothing until something runs.
  let summary: RunSummaryView | null = null
  if (view.mode === 'single' && pass !== null) {
    summary = {
      mode: 'single',
      runIndex: view.runIndex,
      runCount: factory.run_count,
      done: runFinished(view.shown, pass),
      endedAtReview: isReviewStep(factory, pass.path[pass.path.length - 1]),
      calls: passCalls(pass),
    }
  } else if (view.mode === 'replay') {
    summary = {
      mode: 'replay',
      runCount: factory.run_count,
      tally,
      exit: factory.graph.exit,
      reviews: reviewSteps(factory),
    }
  }

  // Human review is shown with the gate on, or when a run without the gate reaches it.
  const reviewUsed =
    (view.mode === 'single' && pass !== null && isReviewStep(factory, pass.path[pass.path.length - 1])) ||
    (view.mode === 'replay' && reviewSteps(factory).some((review) => (tally.endings[review] ?? 0) > 0))
  const reviewHidden = !gateOn && !reviewUsed

  const nodes = useMemo(
    () => toNodes(factory, layout, gateOn, reviewHidden, gateEntering, view, pass, tally, selected),
    [factory, layout, gateOn, reviewHidden, gateEntering, view, pass, tally, selected],
  )
  const edges = useMemo(
    () => toEdges(factory, layout, reviewHidden, gateEntering, view, pass, tally),
    [factory, layout, reviewHidden, gateEntering, view, pass, tally],
  )

  function runOnce(): void {
    setView({ mode: 'single', runIndex: nextRun, shown: 0 })
    setNextRun((nextRun + 1) % factory.run_count)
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
          <h1>{factory.name}</h1>
          <p>{factory.description}</p>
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
            aria-label={`Repeat ${factory.run_count} runs`}
            title={`Repeat ${factory.run_count} runs`}
          >
            <RepeatIcon />
            <span className="icon-count">{factory.run_count}</span>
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
        <div
          className="canvas"
          style={{ '--gate-stagger': `${GATE_STAGGER_MILLISECONDS}ms` } as CSSProperties}
        >
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            edgeTypes={EDGE_TYPES}
            minZoom={0.2}
            nodesConnectable={false}
            elementsSelectable={false}
            onNodeClick={(_, node) => {
              if (boundDecisions(factory).includes(node.id)) setSelected(node.id)
            }}
            fitView
            fitViewOptions={FIT_VIEW_OPTIONS}
          >
            <Background gap={22} size={1.5} />
            <MiniMap pannable zoomable nodeColor={(node: StepNode) => STEP_COLOUR[node.data.kind]} nodeBorderRadius={6} />
            <Controls showInteractive={false} />
            {summary !== null && <RunSummary view={summary} />}
            <Panel position="top-right" className="sample-note">
              {factory.data_label}
            </Panel>
          </ReactFlow>
        </div>
        {selected && (
          // Keyed by decision and gate, so an answer opened for one run never stays open for another.
          <DecisionPanel
            key={`${selected}:${gateOn}`}
            factory={factory}
            node={selected}
            gateOn={gateOn}
            policy={policyFor(policies, gateOn)}
            onClose={() => setSelected(null)}
          />
        )}
      </main>
    </div>
  )
}

/** A message in place of the graph, while loading or when loading failed. */
function Notice({ text }: { text: string }) {
  return (
    <div className="placeholder-page">
      <p>{text}</p>
    </div>
  )
}

/** Load the factory the address names, lay it out, then show it. */
function LoadedFactory({ factoryKey }: { factoryKey: string }) {
  const loaded = useFactory(factoryKey)
  const catalogue = usePolicyCatalogue()
  const offConfig = useGateConfig(loaded.status === 'ready' ? loaded.value.policies.off.gate_config : null)
  const onConfig = useGateConfig(loaded.status === 'ready' ? loaded.value.policies.on.gate_config : null)
  const [layout, setLayout] = useState<Layout | null>(null)
  const [layoutError, setLayoutError] = useState<string | null>(null)

  useEffect(() => {
    if (loaded.status !== 'ready' || catalogue.status !== 'ready') return
    let current = true
    layoutFactory(loaded.value, reviewLabel(loaded.value, catalogue.value)).then(
      (result) => {
        if (current) setLayout(result)
      },
      (error: Error) => {
        if (current) setLayoutError(error.message)
      },
    )
    return () => {
      current = false
    }
  }, [loaded, catalogue])

  for (const part of [loaded, catalogue, offConfig, onConfig]) {
    if (part.status === 'error') return <Notice text={part.message} />
  }
  if (layoutError !== null) return <Notice text={`Laying out the pipeline failed: ${layoutError}`} />
  if (
    loaded.status !== 'ready' ||
    catalogue.status !== 'ready' ||
    offConfig.status !== 'ready' ||
    onConfig.status !== 'ready' ||
    layout === null
  ) {
    return <Notice text="Loading…" />
  }
  let policies: { off: PolicyDetails; on: PolicyDetails }
  try {
    policies = {
      off: policyDetails(loaded.value.policies.off.tag, catalogue.value, offConfig.value),
      on: policyDetails(loaded.value.policies.on.tag, catalogue.value, onConfig.value),
    }
  } catch (error) {
    return <Notice text={(error as Error).message} />
  }
  return (
    <ReactFlowProvider>
      <Factory factory={loaded.value} layout={layout} policies={policies} />
    </ReactFlowProvider>
  )
}

/** The page for the factory at /factories/<slug>. */
export function SoftwareFactory() {
  const { slug } = useParams()
  const index = useFactoryIndex()
  if (index.status === 'error') return <Notice text={index.message} />
  if (index.status === 'loading') return <Notice text="Loading…" />
  const listing = index.value.find((factory) => factory.slug === slug)
  if (listing === undefined) return <Notice text={`There is no factory called ${slug}.`} />
  // Keyed by factory, so nothing loaded or laid out for one factory, an error included, carries over to the next.
  return <LoadedFactory key={listing.key} factoryKey={listing.key} />
}
