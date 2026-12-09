/** The navigation menu down the left, with the current page beside it. */
import { NavLink, Outlet } from 'react-router'
import { factoryPath } from './routes'
import { PRODUCT } from './sampleData'
import { useColourScheme } from './theme'

/** Mark the link to the page being shown. */
function linkClass({ isActive }: { isActive: boolean }): string {
  return isActive ? 'nav-link is-active' : 'nav-link'
}

export function AppShell() {
  const [scheme, setScheme] = useColourScheme()

  return (
    <div className="shell">
      <nav className="nav" aria-label="Main">
        <div className="nav-brand">CGEE</div>
        <div className="nav-section">
          <div className="nav-section-title">Factories</div>
          <NavLink to={factoryPath(PRODUCT.slug)} className={linkClass}>
            {PRODUCT.name}
          </NavLink>
        </div>
        <div className="nav-section">
          <NavLink to="/console" className={linkClass}>
            Console
          </NavLink>
        </div>
        <button
          className="button secondary icon-button nav-scheme"
          onClick={() => setScheme(scheme === 'dark' ? 'light' : 'dark')}
          aria-label={scheme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          title={scheme === 'dark' ? 'Light mode' : 'Dark mode'}
        >
          {scheme === 'dark' ? '☀' : '☾'}
        </button>
      </nav>
      <div className="page">
        <Outlet />
      </div>
    </div>
  )
}
