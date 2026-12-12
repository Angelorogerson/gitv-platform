import { QueryClient } from '@tanstack/react-query'
import type { RouteObject } from 'react-router'
import { Layout } from './components/Layout'
import { FindingPage } from './pages/FindingPage'
import { RepositoryPage } from './pages/RepositoryPage'
import { ScanPage } from './pages/ScanPage'
import { StartPage } from './pages/StartPage'

export const routes: RouteObject[] = [
  {
    element: <Layout />,
    children: [
      { path: '/', element: <StartPage /> },
      { path: '/scans/:scanId', element: <ScanPage /> },
      { path: '/findings/:findingId', element: <FindingPage /> },
      { path: '/repositories/:owner/:name', element: <RepositoryPage /> },
      { path: '*', element: <p>Page not found.</p> },
    ],
  },
]

export function makeQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } })
}
