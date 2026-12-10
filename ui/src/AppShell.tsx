/**
 * The navigation menu down the left, with the current page beside it. The menu collapses to a rail
 * of icons, and the choice is kept between visits.
 */
import { NavLink, Outlet } from 'react-router'
import { ConsoleIcon, FactoryIcon, MenuIcon } from './icons'
import { useFactoryIndex } from './factoryData'
import { factoryPath } from './routes'
import { useStoredState } from './storedState'

type MenuState = 'open' | 'collapsed'

const MENU_STATES: readonly MenuState[] = ['open', 'collapsed']

/** Mark the link to the page being shown. */
function linkClass({ isActive }: { isActive: boolean }): string {
  return isActive ? 'nav-link is-active' : 'nav-link'
}

/** The collapsible navigation menu beside the current page, listing the factories from the index. */
export function AppShell() {
  const [menu, setMenu] = useStoredState<MenuState>('navigationMenu', MENU_STATES, 'open')
  const collapsed = menu === 'collapsed'
  const index = useFactoryIndex()
  const factories = index.status === 'ready' ? index.value : []

  return (
    <div className={`shell ${collapsed ? 'is-collapsed' : ''}`}>
      <nav className="nav" aria-label="Main">
        <div className="nav-top">
          <button
            className="nav-toggle"
            onClick={() => setMenu(collapsed ? 'open' : 'collapsed')}
            aria-label={collapsed ? 'Open the menu' : 'Collapse the menu'}
            aria-expanded={!collapsed}
            title={collapsed ? 'Open the menu' : 'Collapse the menu'}
          >
            <MenuIcon />
          </button>
          <span className="nav-brand">CGEE</span>
        </div>
        <div className="nav-section">
          <div className="nav-section-title">Factories</div>
          {factories.map((factory) => (
            <NavLink key={factory.slug} to={factoryPath(factory.slug)} className={linkClass} title={factory.name}>
              <FactoryIcon />
              <span className="nav-label">{factory.name}</span>
            </NavLink>
          ))}
        </div>
        <div className="nav-section">
          <NavLink to="/console" className={linkClass} title="Console">
            <ConsoleIcon />
            <span className="nav-label">Console</span>
          </NavLink>
        </div>
      </nav>
      <div className="page">
        <Outlet />
      </div>
    </div>
  )
}
