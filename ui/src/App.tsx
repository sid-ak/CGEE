/**
 * The app: the navigation shell and its pages, with the feature flags shared across them.
 *
 * Routes:
 * - /factories/<slug>: a factory from the exported index; / leads to the first one.
 * - /console: the Console, holding settings.
 */
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'
import { AppShell } from './AppShell'
import { Console } from './Console'
import { useFactoryIndex } from './factoryData'
import { FlagsProvider } from './FlagsProvider'
import { factoryPath } from './routes'
import { SoftwareFactory } from './SoftwareFactory'

/** Send / to the first factory in the index, once the index has loaded. */
function FirstFactory() {
  const index = useFactoryIndex()
  if (index.status === 'ready' && index.value.length > 0) {
    return <Navigate to={factoryPath(index.value[0].slug)} replace />
  }
  let message = 'Loading…'
  if (index.status === 'error') message = index.message
  if (index.status === 'ready') message = 'No factories are listed in the index.'
  return (
    <div className="placeholder-page">
      <p>{message}</p>
    </div>
  )
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <FirstFactory /> },
      { path: 'factories/:slug', element: <SoftwareFactory /> },
      { path: 'console', element: <Console /> },
    ],
  },
])

/** The app: the router, the menu shell around every page, and the feature flags shared by all. */
export default function App() {
  return (
    <FlagsProvider>
      <RouterProvider router={router} />
    </FlagsProvider>
  )
}
