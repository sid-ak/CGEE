/** Media-player icons for the run controls, drawn as inline SVG so they take the button's text colour. */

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

export function PlayIcon() {
  return <Icon path="M8 5v14l11-7z" />
}

/** Two arrows chasing each other round a loop. */
export function RepeatIcon() {
  return <Icon path="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z" />
}
