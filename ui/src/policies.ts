/**
 * How a policy is shown: its code, tag and description from the policy catalogue, and its settings
 * read from the gate config its records were made with. Both are stored once and shared by every
 * factory.
 */
import type { FactoryView, GateConfigData, PolicyCatalogue, PolicySetting } from './factoryData'
import { formatCertainty } from './gate'

/** A policy ready to show. */
export interface PolicyDetails {
  code: string
  tag: string
  description: string
  /** Each setting's label and its value as written on screen. */
  settings: [label: string, value: string][]
}

/** The value at a dotted field path in a gate config, such as confidence.log_odds_threshold. */
function valueAt(config: GateConfigData, field: string): unknown {
  let value: unknown = config
  for (const part of field.split('.')) {
    if (typeof value !== 'object' || value === null) return undefined
    value = (value as Record<string, unknown>)[part]
  }
  return value
}

/** A setting's value as written on screen. A log-odds cutoff is shown as the probability it stands for. */
function formatSetting(value: unknown, setting: PolicySetting): string {
  if (setting.format === 'log_odds_as_probability') {
    return formatCertainty(1 / (1 + Math.exp(-Number(value))))
  }
  return String(value)
}

/** A policy's details, from the catalogue entry for its tag and the gate config it was run with. */
export function policyDetails(tag: string, catalogue: PolicyCatalogue, config: GateConfigData | null): PolicyDetails {
  const entry = catalogue[tag]
  if (entry === undefined) {
    throw new Error(`The policy catalogue has no policy ${tag}`)
  }
  const settings: [string, string][] = []
  for (const setting of entry.settings) {
    if (config === null) {
      throw new Error(`Policy ${tag} shows gate settings, but no gate config was loaded`)
    }
    settings.push([setting.label, formatSetting(valueAt(config, setting.field), setting)])
  }
  return { code: entry.code, tag, description: entry.description, settings }
}

/**
 * The name of the review step each routing point escalates to: from the catalogue entry of the
 * factory's policy that escalates, the gated one first. Null when neither does.
 */
export function reviewLabel(view: FactoryView, catalogue: PolicyCatalogue): string | null {
  for (const policy of [view.policies.on, view.policies.off]) {
    const label = catalogue[policy.tag]?.escalates_to
    if (label !== undefined) return label
  }
  return null
}
