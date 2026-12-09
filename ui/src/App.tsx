/**
 * The app: the navigation shell and its pages, with the feature flags shared across them.
 *
 * Routes:
 * - /factories/<product>: the factory building that product; / leads to the first.
 * - /console: the Console, a placeholder for now.
 */
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router'
import { AppShell } from './AppShell'
import { Console } from './Console'
import { FlagsProvider } from './FlagsProvider'
import { factoryPath } from './routes'
import { PRODUCT } from './sampleData'
import { SoftwareFactory } from './SoftwareFactory'

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <Navigate to={factoryPath(PRODUCT.slug)} replace /> },
      { path: factoryPath(PRODUCT.slug), element: <SoftwareFactory /> },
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
