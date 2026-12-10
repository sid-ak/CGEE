/**
 * The factories' data, as the exporter (`cgee.exporter`) writes it and the Worker serves it from KV.
 *
 * Every KV value is a file from the repository: its path, its SHA-256 and its text. The factory index
 * also lists the factories, and each factory manifest carries the view the UI draws: the pipeline's
 * graph, its edges, and every recorded pass under each policy. The hash is checked on arrival, so a
 * file whose text differs from the one the exporter read is refused. It covers that text only: the
 * view and the list of factories are what the exporter derived from the files, and it does not cover
 * them.
 */
import { useEffect, useState } from 'react'

/** Where the exporter's index of factories is stored. */
export const INDEX_KEY = 'data/factories/index.json'

export interface GraphNode {
  id: string
  label: string
  shape: string
  max_retries: string | null
}

export interface GraphLink {
  id: string
  from: string
  to: string
  label: string
  condition: string
}

/** A routing point: how its route is chosen and, when it is bound to an edge, where yes and no lead. */
export interface RoutingPoint {
  how: string
  routes: number
  yes?: string
  no?: string
  edge_ids?: string[]
  /** This routing point's own human-review step, where a person decides instead of the model. */
  review?: string | null
  visit_limit?: number | null
}

/** One recorded decision of a pass: what the model answered, what the gate did, and where it came from. */
export interface Decision {
  node: string
  round: number
  edge_id: string
  first_decision: boolean | null
  first_probability: number | null
  gate_branch: string
  votes: { holds: number; fails: number } | null
  decision: boolean | null
  calls: number
  reasks: (boolean | null)[]
  answer_text: string | null
  file: string
  line: number
  model: string
  load: string | null
  answer_format: string | null
}

/** One recorded pass through the pipeline: the steps and links it took, and its decisions in order. */
export interface Pass {
  path: string[]
  links: string[]
  decisions: Decision[]
}

/** One policy's records in a factory: the tag they carry, the gate config they were made with, and their passes. */
export interface PolicyView {
  tag: string
  /** Where the gate config is stored, for a policy that shows gate settings; otherwise null. */
  gate_config: string | null
  records: string[]
  passes: Pass[]
}

/** A setting a policy shows: its label, where it is in the gate config, and how it is written. */
export interface PolicySetting {
  label: string
  field: string
  format?: 'log_odds_as_probability'
}

/** What the policy catalogue says about one policy, written once for every factory. */
export interface PolicyEntry {
  code: string
  description: string
  settings: PolicySetting[]
  /** For a policy that can send a decision to a person: the name of the review step it sends it to. */
  escalates_to?: string
}

/** The policy catalogue, keyed by the policy tag the records carry. */
export type PolicyCatalogue = Record<string, PolicyEntry>

/** A gate config as the study writes it, read as plain data. */
export type GateConfigData = Record<string, unknown>

export interface FactoryView {
  slug: string
  name: string
  description: string
  data_label: string
  graph: {
    nodes: GraphNode[]
    links: GraphLink[]
    start: string
    exit: string
    routing: Record<string, RoutingPoint>
  }
  edges: Record<string, { condition: string; snapshot: string; title: string }>
  policies: { off: PolicyView; on: PolicyView }
  run_count: number
}

export interface FactoryListing {
  slug: string
  name: string
  key: string
}

/** A stored file, as the exporter wrote it. */
interface StoredFile {
  source: string
  sha256: string
  content: string
  view?: FactoryView
  factories?: FactoryListing[]
  /** On the index: where the policy catalogue is stored. */
  policies?: string
}

/** Return the SHA-256 of a text, as the exporter computes it on the file's bytes. */
async function sha256Of(text: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  const bytes = new Uint8Array(digest)
  let hex = ''
  for (const byte of bytes) {
    hex += byte.toString(16).padStart(2, '0')
  }
  return hex
}

/** Fetch one stored file by its repository path, and check its hash. */
async function fetchStored(key: string): Promise<StoredFile> {
  const response = await fetch(`/api/data/${key}`)
  if (response.status === 404) {
    throw new Error(`No data for ${key}. Run \`npm run kv:local\` to load the factories.`)
  }
  if (!response.ok) {
    throw new Error(`Loading ${key} failed: ${response.status} ${response.statusText}`)
  }
  const stored = (await response.json()) as StoredFile
  if ((await sha256Of(stored.content)) !== stored.sha256) {
    throw new Error(`${key} does not match its recorded SHA-256, so it is not shown.`)
  }
  return stored
}

// Each file is fetched once per page load and shared by everything that needs it.
const requests = new Map<string, Promise<StoredFile>>()

/**
 * Fetch a stored file, sharing one request among everything that needs it. A failed request is
 * forgotten, so opening the page again tries again, such as after `npm run kv:local`.
 */
function load(key: string): Promise<StoredFile> {
  let request = requests.get(key)
  if (request === undefined) {
    request = fetchStored(key)
    requests.set(key, request)
    request.catch(() => requests.delete(key))
  }
  return request
}

export type Loaded<Value> = { status: 'loading' } | { status: 'ready'; value: Value } | { status: 'error'; message: string }

/** Load a value derived from one stored file, following its progress. */
function useStored<Value>(key: string | null, pick: (stored: StoredFile) => Value): Loaded<Value> {
  const [state, setState] = useState<{ key: string | null; loaded: Loaded<Value> }>({ key, loaded: { status: 'loading' } })

  useEffect(() => {
    if (key === null) {
      return
    }
    let current = true
    // Picking runs in its own step, so an error while picking reaches the error handler below.
    load(key).then(pick).then(
      (value) => {
        if (current) setState({ key, loaded: { status: 'ready', value } })
      },
      (error: Error) => {
        if (current) setState({ key, loaded: { status: 'error', message: error.message } })
      },
    )
    return () => {
      current = false
    }
    // `pick` is a plain reader of the stored file; the key alone decides what to load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])

  if (state.key !== key) {
    return { status: 'loading' }
  }
  return state.loaded
}

/** The factories the index lists. */
function pickFactories(stored: StoredFile): FactoryListing[] {
  return stored.factories ?? []
}

/** The view a factory manifest carries, or an error naming the file when it has none. */
function pickView(stored: StoredFile): FactoryView {
  if (stored.view === undefined) {
    throw new Error(`${stored.source} has no factory view`)
  }
  return stored.view
}

/** The file's own text, read as JSON. */
function pickContent<Value>(stored: StoredFile): Value {
  return JSON.parse(stored.content) as Value
}

/** Where the index says the policy catalogue is stored. */
function pickPoliciesKey(stored: StoredFile): string {
  if (stored.policies === undefined) {
    throw new Error(`${stored.source} does not say where the policy catalogue is`)
  }
  return stored.policies
}

/** The list of factories, in menu order. */
export function useFactoryIndex(): Loaded<FactoryListing[]> {
  return useStored(INDEX_KEY, pickFactories)
}

/** One factory's view, by its manifest's key. */
export function useFactory(key: string | null): Loaded<FactoryView> {
  return useStored(key, pickView)
}

/** The policy catalogue, from where the index says it is stored. */
export function usePolicyCatalogue(): Loaded<PolicyCatalogue> {
  const key = useStored(INDEX_KEY, pickPoliciesKey)
  const catalogue = useStored(key.status === 'ready' ? key.value : null, pickContent<PolicyCatalogue>)
  if (key.status !== 'ready') return key
  return catalogue
}

/** A gate config by its key; ready at once with null when there is none to load. */
export function useGateConfig(key: string | null): Loaded<GateConfigData | null> {
  const config = useStored(key, pickContent<GateConfigData>)
  if (key === null) return { status: 'ready', value: null }
  return config
}
