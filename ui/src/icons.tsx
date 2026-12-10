/** Icons for the run controls and the navigation menu, drawn as inline SVG so they take the text colour. */

/** One 24-unit icon, filled with the current text colour and hidden from screen readers. */
function Icon({ path }: { path: string }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path d={path} fill="currentColor" />
    </svg>
  )
}

/** Back to the start: a bar and a left-pointing triangle. */
export function BackToStartIcon() {
  return <Icon path="M6 6h2v12H6zm3.5 6 8.5 6V6z" />
}

/** Play: a right-pointing triangle. */
export function PlayIcon() {
  return <Icon path="M8 5v14l11-7z" />
}

/** Two arrows chasing each other round a loop. */
export function RepeatIcon() {
  return <Icon path="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z" />
}

/** Three lines: opens or closes the navigation menu. */
export function MenuIcon() {
  return <Icon path="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z" />
}

/** A factory with a chimney and saw-tooth roof. */
export function FactoryIcon() {
  return (
    <Icon path="M22 22H2V10l7-3v2l5-2v3h3l1-8h3l1 8v12zM12 9.95l-5 2V10l-3 1.32V20h16v-8h-8V9.95zM11 18h2v-4h-2v4zm-4 0h2v-4H7v4zm10-4h-2v4h2v-4z" />
  )
}

/** A terminal window with a prompt. */
export function ConsoleIcon() {
  return (
    <Icon path="M20 4H4c-1.11 0-2 .9-2 2v12c0 1.1.89 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.89-2-2-2zm0 14H4V8h16v10zm-2-1h-6v-2h6v2zM7.5 17l-1.41-1.41L8.67 13l-2.59-2.59L7.5 9l4 4-4 4z" />
  )
}
