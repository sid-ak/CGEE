/**
 * Colours shared by the graph's steps, edges and minimap, and the dark or light colour scheme.
 *
 * Step and route colours are the same in both schemes; the surfaces they are drawn on are set per
 * scheme in index.css.
 */
import { useEffect, useState } from 'react'
import type { Route } from './gate'
import type { StepKind } from './pipeline'

/** The colour of a link, by the route it stands for. */
export const ROUTE_COLOUR: Record<Route | 'plain', string> = {
  yes: '#12b886',
  no: '#f03e3e',
  person: '#f76707',
  plain: '#868e96',
}

export type ColourScheme = 'dark' | 'light'

const SCHEME_STORAGE_KEY = 'colourScheme'

/** Return the scheme chosen on an earlier visit, or dark, the default. */
function storedScheme(): ColourScheme {
  return window.localStorage.getItem(SCHEME_STORAGE_KEY) === 'light' ? 'light' : 'dark'
}

/**
 * Return the colour scheme and a function that changes it. The scheme is kept between visits and set
 * as data-theme on the html element, where both this app's styles and React Flow's read it.
 */
export function useColourScheme(): [ColourScheme, (scheme: ColourScheme) => void] {
  const [scheme, setScheme] = useState<ColourScheme>(storedScheme)
  useEffect(() => {
    window.localStorage.setItem(SCHEME_STORAGE_KEY, scheme)
    document.documentElement.dataset.theme = scheme
  }, [scheme])
  return [scheme, setScheme]
}

/** The main colour of each kind of step. */
export const STEP_COLOUR: Record<StepKind, string> = {
  start: '#495057',
  finish: '#495057',
  task: '#1c7ed6',
  decision: '#f59f00',
  gate: '#7048e8',
  person: '#f76707',
}
