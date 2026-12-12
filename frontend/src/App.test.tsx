import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { makeQueryClient, routes } from './routes'

const SCAN = {
  id: 7,
  repository: { owner: 'demo', name: 'npm' },
  commit_sha: 'a'.repeat(40),
  trigger: 'manual',
  status: 'finished',
  outcome: 'completed',
  created_at: '2026-12-12T10:00:00Z',
  started_at: '2026-12-12T10:00:01Z',
  finished_at: '2026-12-12T10:00:05Z',
  rate_limit_reset_at: null,
  notices: [],
  lockfiles: ['package-lock.json'],
  unsupported: [],
  package_count: 52,
  findings_by_priority: { P1: 1, P2: 0, P3: 0, P4: 0 },
  gitv_version: '0.5.0',
}

const FINDING = {
  id: 3,
  package: { ecosystem: 'npm', name: 'lodash', version: '4.17.20', purl: 'pkg:npm/lodash@4.17.20' },
  lockfile: 'package-lock.json',
  direct: true,
  scope: 'prod',
  path: ['lodash'],
  other_paths: 0,
  advisory: { display_id: 'CVE-2021-23337', ids: ['CVE-2021-23337', 'GHSA-35jh-r3h4-6jhm'] },
  summary: '<img src=x onerror=alert(1)> Command injection',
  severity: { level: 'high', score: 7.2, method: 'CVSS_V3', source: 'GHSA-35jh-r3h4-6jhm' },
  fixed_version: '4.17.21',
  fix_available: true,
  priority: 1,
  reasons: [],
  state: 'open',
}

function json(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }))
}

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

afterEach(() => vi.restoreAllMocks())

describe('start page', () => {
  it('shows the form and the claim', () => {
    renderAt('/')
    expect(screen.getByRole('heading', { level: 1, name: /scan a public github repository/i })).toBeInTheDocument()
    expect(screen.getByText('Detect. Prioritize. Remediate. Verify.')).toBeInTheDocument()
  })

  it('maps API problems to readable messages', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      json({ status: 422, code: 'invalid_repository_url', detail: 'x' }, 422),
    )
    renderAt('/')
    await userEvent.type(screen.getByLabelText('Repository URL'), 'https://github.com/a/b')
    await userEvent.click(screen.getByRole('button', { name: 'Scan' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/public GitHub URL/)
  })

  it('navigates to the scan after starting it', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => json(SCAN, 202))
    const router = renderAt('/')
    await userEvent.type(screen.getByLabelText('Repository URL'), 'https://github.com/demo/npm')
    await userEvent.click(screen.getByRole('button', { name: 'Scan' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/scans/7'))
  })
})

describe('scan page', () => {
  it('lists findings and renders advisory text as plain text', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).includes('/findings') ? json({ items: [FINDING], next_cursor: null }) : json(SCAN),
    )
    renderAt('/scans/7')
    expect(await screen.findByRole('link', { name: 'CVE-2021-23337' })).toHaveAttribute('href', '/findings/3')
    expect(screen.getByText('High (7.2)')).toBeInTheDocument()
    expect(screen.getByText('4.17.21')).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
  })

  it('explains a missing path for requirements.txt', async () => {
    const flat = { ...FINDING, lockfile: 'requirements.txt', path: [] }
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).includes('/findings') ? json({ items: [flat], next_cursor: null }) : json(SCAN),
    )
    renderAt('/scans/7')
    expect(await screen.findByText('listed in requirements.txt')).toBeInTheDocument()
  })

  it('keeps filters in the URL', async () => {
    const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).includes('/findings') ? json({ items: [], next_cursor: null }) : json(SCAN),
    )
    renderAt('/scans/7?priority=1&scope=dev')
    expect(await screen.findByText('No findings match these filters.')).toBeInTheDocument()
    const urls = fetch.mock.calls.map(([u]) => String(u))
    expect(urls.some((u) => u.includes('priority=1') && u.includes('scope=dev'))).toBe(true)
  })

  it('shows a running scan', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => json({ ...SCAN, status: 'running', outcome: null }))
    renderAt('/scans/7')
    expect(await screen.findByText(/Scanning lockfiles/)).toHaveAttribute('role', 'status')
  })
})

describe('finding page', () => {
  it('shows summary as text and the identifiers', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      json({
        id: 3,
        repository: { owner: 'demo', name: 'npm' },
        ecosystem: 'npm',
        package_name: 'lodash',
        advisory: FINDING.advisory,
        links: [{ id: 'CVE-2021-23337', url: 'https://osv.dev/vulnerability/CVE-2021-23337' }],
        summary: FINDING.summary,
        severity: FINDING.severity,
        priority: 1,
        due_days: 7,
        state: 'open',
        first_seen_scan: 7,
        last_seen_scan: 7,
        occurrences: [
          {
            version: '4.17.20', purl: FINDING.package.purl, lockfile: 'package-lock.json', direct: true,
            scope: 'prod', path: ['lodash'], other_paths: 0, fixed_version: '4.17.21', fix_available: true,
            priority: 1,
            reasons: [
              { key: 'severity', delta: 0, params: { level: 'high', score: 7.2, method: 'CVSS_V3', source: 'GHSA-35jh-r3h4-6jhm', base: 2 } },
              { key: 'dependency', delta: -1, params: { direct: true } },
              { key: 'scope', delta: 0, params: { scope: 'prod' } },
              { key: 'fix', delta: 0, params: { available: true, version: '4.17.21' } },
            ],
          },
        ],
        history: [],
      }),
    )
    renderAt('/findings/3')
    expect(await screen.findByText(/Command injection/)).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
    expect(screen.getByText('7 days')).toBeInTheDocument()
    const lines = screen.getAllByRole('listitem').map((li) => li.textContent)
    expect(lines.slice(0, 5)).toEqual([
      'Severity High (7.2) (CVSS_V3 from GHSA-35jh-r3h4-6jhm): base P2',
      'Direct dependency: -1',
      'Used in production: 0',
      'Fix available (4.17.21): 0',
      'Status: Open (does not change the priority)',
    ])
  })
})

describe('states', () => {
  it('explains an exhausted GitHub quota with the reset time', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      json({ ...SCAN, outcome: 'rate_limited', rate_limit_reset_at: '2026-12-12T11:00:00Z' }),
    )
    renderAt('/scans/7')
    expect(await screen.findByText(/GitHub rate limit reached/)).toBeInTheDocument()
    expect(screen.getByText(/allows new requests again/)).toBeInTheDocument()
  })

  it('shows unsupported files when no lockfile was found', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      json({ ...SCAN, outcome: 'no_supported_manifests', unsupported: ['yarn.lock'] }),
    )
    renderAt('/scans/7')
    expect(await screen.findByText(/No supported lockfile found/)).toBeInTheDocument()
    expect(screen.getByText(/yarn.lock/)).toBeInTheDocument()
  })

  it('fills the field from an example', async () => {
    renderAt('/')
    await userEvent.click(screen.getByRole('button', { name: 'pallets/flask' }))
    expect(screen.getByLabelText('Repository URL')).toHaveValue('https://github.com/pallets/flask')
  })
})

describe('repository page', () => {
  it('compares two scans: fixed, new and changed packages', async () => {
    const ref = (name: string, id: string) => ({ ecosystem: 'npm', package_name: name, group_key: id, ids: [id] })
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).includes('/compare')
        ? json({
            base: 1,
            head: 2,
            fixed: [ref('minimist', 'CVE-2021-44906')],
            new: [],
            unchanged: [ref('lodash', 'CVE-2021-23337')],
            renamed: [],
            changed_packages: [{ ecosystem: 'npm', name: 'minimist', old_versions: ['1.2.5'], new_versions: ['1.2.6'] }],
          })
        : json({
            owner: 'demo',
            name: 'npm',
            default_branch: 'main',
            latest_completed_scan_id: 2,
            open_findings_by_priority: { P1: 1, P2: 0, P3: 0, P4: 0 },
            scans: [2, 1].map((id) => ({
              id, commit_sha: String(id).repeat(40), status: 'finished', outcome: 'completed',
              created_at: '2026-12-12T10:00:00Z', finished_at: '2026-12-12T10:00:05Z',
            })),
          }),
    )
    renderAt('/repositories/demo/npm?base=1&head=2')
    expect(await screen.findByRole('heading', { name: 'Fixed (1)' })).toBeInTheDocument()
    expect(screen.getByText('minimist: CVE-2021-44906')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'New (0)' })).toBeInTheDocument()
    expect(screen.getByText('minimist: 1.2.5 → 1.2.6')).toBeInTheDocument()
  })
})
