/** Provides the feature flags to the app, starting from the page address. */
import { useState, type ReactNode } from 'react'
import { FlagsContext, readFlagsFromAddress, writeFlagToAddress, type FlagName, type Flags } from './flags'

/** Holds the flags for everything below it. */
export function FlagsProvider({ children }: { children: ReactNode }) {
  const [flags, setFlags] = useState<Flags>(readFlagsFromAddress)

  function setFlag(name: FlagName, value: boolean): void {
    writeFlagToAddress(name, value)
    setFlags((current) => ({ ...current, [name]: value }))
  }

  return <FlagsContext.Provider value={{ flags, setFlag }}>{children}</FlagsContext.Provider>
}
