/**
 * Colours shared by the graph's steps, edges and minimap, and the dark or light colour scheme.
 *
 * Step and route colours are the same in both schemes; the surfaces they are drawn on are set per
 * scheme in index.css.
 */
import { useEffect } from 'react'
import { readStored, useStoredState } from './storedState'
import type { Route, StepKind } from './pipeline'

/** The colour of a link, by the route it stands for. */
export const ROUTE_COLOUR: Record<Route | 'plain', string> = {
  yes: '#12b886',
  no: '#f03e3e',
  person: '#f76707',
  plain: '#868e96',
}

export type ColourScheme = 'dark' | 'light'

export const COLOUR_SCHEMES: readonly ColourScheme[] = ['dark', 'light']

const SCHEME_STORAGE_KEY = 'colourScheme'

/** Set a scheme as data-theme on the html element, where this app's styles and React Flow's read it. */
function applyScheme(scheme: ColourScheme): void {
  document.documentElement.dataset.theme = scheme
}

/** Apply the scheme chosen on an earlier visit, or dark, before the first page is drawn. */
export function applyStoredColourScheme(): void {
  applyScheme(readStored(SCHEME_STORAGE_KEY, COLOUR_SCHEMES, 'dark'))
}

/** Return the colour scheme and a function that changes it; the choice is kept between visits. */
export function useColourScheme(): [ColourScheme, (scheme: ColourScheme) => void] {
  const [scheme, setScheme] = useStoredState(SCHEME_STORAGE_KEY, COLOUR_SCHEMES, 'dark')
  useEffect(() => {
    applyScheme(scheme)
  }, [scheme])
  return [scheme, setScheme]
}

/** The main colour of each kind of step. */
export const STEP_COLOUR: Record<StepKind, string> = {
  start: '#495057',
  finish: '#495057',
  task: '#1c7ed6',
  decision: '#f59f00',
  person: '#f76707',
  tool: '#0ca678',
  fanout: '#7950f2',
  fanin: '#7950f2',
}
