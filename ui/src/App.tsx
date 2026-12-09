/**
 * The app: the navigation shell and its pages, with the feature flags shared across them.
 *
 * Routes:
 * - /factories/software: the Software Factory, also where / leads.
 * - /console: the Console, a placeholder for now.
 */
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'
import { AppShell } from './AppShell'
import { Console } from './Console'
import { FlagsProvider } from './FlagsProvider'
import { SoftwareFactory } from './SoftwareFactory'

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <Navigate to="/factories/software" replace /> },
      { path: 'factories/software', element: <SoftwareFactory /> },
      { path: 'console', element: <Console /> },
    ],
  },
])

export default function App() {
  return (
    <FlagsProvider>
      <RouterProvider router={router} />
    </FlagsProvider>
  )
}
