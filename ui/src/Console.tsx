/** The Console page: settings for now, starting with the dark or light colour scheme. */
import { COLOUR_SCHEMES, useColourScheme } from './theme'

const SCHEME_LABEL = { dark: 'Dark', light: 'Light' }

/** The Console page, holding the Appearance setting. */
export function Console() {
  const [scheme, setScheme] = useColourScheme()

  return (
    <div className="console-page">
      <h1>Console</h1>
      <section className="setting">
        <div>
          <div className="setting-name">Appearance</div>
          <div className="setting-description">The colour scheme of every page.</div>
        </div>
        <div className="segmented" role="radiogroup" aria-label="Appearance">
          {COLOUR_SCHEMES.map((option) => (
            <button
              key={option}
              role="radio"
              aria-checked={scheme === option}
              className={scheme === option ? 'is-selected' : ''}
              onClick={() => setScheme(option)}
            >
              {SCHEME_LABEL[option]}
            </button>
          ))}
        </div>
      </section>
    </div>
  )
}
