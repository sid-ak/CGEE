/**
 * The figures for what has just run, in a panel pinned to the graph's top-left corner: for one run,
 * how it ended and its model calls; for all of them, how they spread across paths and what they cost.
 */
import { Panel } from '@xyflow/react'
import { KeyValueList, type KeyValueRow } from './KeyValueList'
import type { Tally } from './pipeline'

export type RunSummaryView =
  | { mode: 'single'; runIndex: number; runCount: number; done: boolean; endedAtReview: boolean; calls: number }
  | { mode: 'replay'; runCount: number; tally: Tally; exit: string; reviews: string[] }

/** The summary's title and rows for the view being shown. */
function summaryFor(view: RunSummaryView): { title: string; rows: KeyValueRow[] } {
  if (view.mode === 'single') {
    const title = `Run ${view.runIndex + 1} of ${view.runCount}`
    if (!view.done) {
      return { title, rows: [['Status', 'Running…']] }
    }
    return {
      title,
      rows: [
        ['Ended At', view.endedAtReview ? 'Human Review' : 'Finish'],
        ['Model Calls', view.calls],
      ],
    }
  }
  const tally = view.tally
  let toReview = 0
  for (const review of view.reviews) toReview += tally.endings[review] ?? 0
  return {
    title: `${view.runCount} Runs`,
    rows: [
      ['Finished', `${tally.endings[view.exit] ?? 0}/${view.runCount}`],
      ['Paths to Finish', tally.pathsToFinish],
      ['Human Review', `${toReview}/${view.runCount}`],
      ['Model Calls', tally.calls],
    ],
  }
}

/** The figures for what has just run, in a panel pinned to the graph's top-left corner. */
export function RunSummary({ view }: { view: RunSummaryView }) {
  const { title, rows } = summaryFor(view)
  return (
    <Panel position="top-left" className="run-summary">
      <div className="run-summary-title">{title}</div>
      <KeyValueList rows={rows} />
    </Panel>
  )
}
