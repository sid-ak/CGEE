/**
 * Feature flags: named on/off switches for parts of the app.
 *
 * Each flag starts at its default and can be set from the page address (`?confidenceGate=on`), so a
 * link can open the app with a flag already on. Changing a flag in the app writes it back to the
 * address without reloading the page.
 */
import { createContext, useContext } from 'react'

/** Every flag the app knows, with the value it takes when the address does not set it. */
const FLAG_DEFAULTS = {
  confidenceGate: false,
}

export type FlagName = keyof typeof FLAG_DEFAULTS
export type Flags = Record<FlagName, boolean>

const FLAG_NAMES = Object.keys(FLAG_DEFAULTS) as FlagName[]

/** Read each flag from the address's query string, falling back to its default. */
export function readFlagsFromAddress(): Flags {
  const params = new URLSearchParams(window.location.search)
  const flags = { ...FLAG_DEFAULTS }
  for (const name of FLAG_NAMES) {
    const value = params.get(name)
    if (value === 'on') {
      flags[name] = true
    } else if (value === 'off') {
      flags[name] = false
    }
  }
  return flags
}

/** Write one flag into the address's query string, replacing the history entry rather than adding one. */
export function writeFlagToAddress(name: FlagName, value: boolean): void {
  const url = new URL(window.location.href)
  url.searchParams.set(name, value ? 'on' : 'off')
  window.history.replaceState(null, '', url)
}

interface FlagsContextValue {
  flags: Flags
  setFlag: (name: FlagName, value: boolean) => void
}

export const FlagsContext = createContext<FlagsContextValue | null>(null)

/** Return one flag's value and a function that sets it. */
export function useFlag(name: FlagName): [boolean, (value: boolean) => void] {
  const context = useContext(FlagsContext)
  if (context === null) {
    throw new Error('useFlag must be used inside a FlagsProvider')
  }
  return [context.flags[name], (value: boolean) => context.setFlag(name, value)]
}
