/** A choice kept in the browser's local storage, so it survives a reload. */
import { useEffect, useState } from 'react'

/** Read a stored choice, or the fallback if nothing valid is stored under its key. */
export function readStored<Value extends string>(key: string, allowed: readonly Value[], fallback: Value): Value {
  const stored = window.localStorage.getItem(key)
  for (const value of allowed) {
    if (stored === value) {
      return value
    }
  }
  return fallback
}

/** Return a stored choice and a function that changes it, writing every change back to storage. */
export function useStoredState<Value extends string>(
  key: string,
  allowed: readonly Value[],
  fallback: Value,
): [Value, (value: Value) => void] {
  const [value, setValue] = useState<Value>(() => readStored(key, allowed, fallback))
  useEffect(() => {
    window.localStorage.setItem(key, value)
  }, [key, value])
  return [value, setValue]
}
