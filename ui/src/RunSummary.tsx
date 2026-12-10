/**
 * The figures for what has just run, in a panel pinned to the graph's top-left corner: for one run,
 * how it ended and its model calls; for ten, how they spread across paths and what they cost.
 */
import { Panel } from '@xyflow/react'
import { callsIfAlwaysReAsked } from './gate'
import { KeyValueList, type KeyValueRow } from './KeyValueList'
import type { RunPath, Tally } from './pipeline'
import { RUN_COUNT } from './sampleData'

export type RunSummaryView = { mode: 'single'; runIndex: number; done: boolean; path: RunPath } | { mode: 'replay'; tally: Tally }

/** What the run would have cost had every decision been re-asked, for comparison with its model calls. */
const ALWAYS_REASKED_LABEL = 'Calls If All Re-Asked'

/** The summary's title and rows for the view being shown. */
function summaryFor(view: RunSummaryView): { title: string; rows: KeyValueRow[] } {
  if (view.mode === 'single') {
    const title = `Run ${view.runIndex + 1} of ${RUN_COUNT}`
    if (!view.done) {
      return { title, rows: [['Status', 'Running…']] }
    }
    const ending = view.path.stepIds[view.path.stepIds.length - 1] === 'person' ? 'Human Review' : 'Finish'
    return {
      title,
      rows: [
        ['Ended At', ending],
        ['Model Calls', view.path.calls],
        [ALWAYS_REASKED_LABEL, callsIfAlwaysReAsked(view.path.decisionsAsked)],
      ],
    }
  }
  const tally = view.tally
  return {
    title: `${RUN_COUNT} Runs`,
    rows: [
      ['Finished', `${tally.endings.finish ?? 0}/${RUN_COUNT}`],
      ['Paths to Finish', tally.pathsToFinish],
      ['Human Review', `${tally.endings.person ?? 0}/${RUN_COUNT}`],
      ['Model Calls', tally.calls],
      [ALWAYS_REASKED_LABEL, callsIfAlwaysReAsked(tally.decisionsAsked)],
    ],
  }
}

export function RunSummary({ view }: { view: RunSummaryView }) {
  const { title, rows } = summaryFor(view)
  return (
    <Panel position="top-left" className="run-summary">
      <div className="run-summary-title">{title}</div>
      <KeyValueList rows={rows} />
    </Panel>
  )
}
