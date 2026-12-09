/** Colours shared by the graph's steps, edges and minimap. */
import type { Route } from './gate'
import type { StepKind } from './pipeline'

/** The colour of a link, by the route it stands for. */
export const ROUTE_COLOUR: Record<Route | 'plain', string> = {
  yes: '#12b886',
  no: '#f03e3e',
  person: '#f76707',
  plain: '#868e96',
}

/** The main colour of each kind of step. */
export const STEP_COLOUR: Record<StepKind, string> = {
  start: '#212529',
  finish: '#212529',
  task: '#1c7ed6',
  decision: '#f59f00',
  gate: '#7048e8',
  person: '#f76707',
}
