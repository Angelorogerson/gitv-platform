import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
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

const PLAN = {
  ecosystem: 'npm', package: 'lodash', installed: '4.17.20', lockfile: 'package-lock.json', candidate: '4.17.21',
  major_update: false, measure: 'update_direct', parent: null, resolved: ['CVE-2021-23337'], unresolved: [],
  path: ['lodash'], command: 'npm install lodash@4.17.21',
}

const DRAFTS = {
  lockfile: 'package-lock.json',
  issue: { title: 'CVE-2021-23337 in lodash 4.17.20 (P1)', body: '## Vulnerable dependency\n' },
  pull_request: { title: 'Update lodash to 4.17.21 (CVE-2021-23337)', body: '## Why\n' },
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
  it('shows the form and the four steps', () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => json({ status: 404, code: 'not_found', detail: 'x' }, 404))
    renderAt('/')
    expect(screen.getByRole('heading', { level: 1, name: /find vulnerable dependencies/i })).toBeInTheDocument()
    expect(screen.getAllByText(/^(Detect|Prioritize|Remediate|Verify)$/).map((e) => e.textContent)).toEqual([
      'Detect', 'Prioritize', 'Remediate', 'Verify',
    ])
    expect(document.title).toBe('GitV')
  })

  it('opens the last result of an example repository', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).includes('/repositories/pallets/flask')
        ? json({
            owner: 'pallets', name: 'flask', default_branch: 'main', latest_completed_scan_id: 41,
            open_findings_by_priority: { P1: 2, P2: 0, P3: 1, P4: 0 },
            scans: [{ id: 41, commit_sha: 'b'.repeat(40), status: 'finished', outcome: 'completed',
              created_at: '2026-12-12T10:00:00Z', finished_at: '2026-12-12T10:00:05Z' }],
          })
        : json({ status: 404, code: 'not_found', detail: 'x' }, 404),
    )
    renderAt('/')
    expect(await screen.findByRole('link', { name: 'Open result' })).toHaveAttribute('href', '/scans/41')
    expect(screen.getByRole('button', { name: 'Use this URL' })).toBeInTheDocument()
  })

  it('shows a GitHub limit as waiting, not as an error', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((_input, init) =>
      init?.method === 'POST'
        ? json({ status: 503, code: 'rate_limited', detail: 'x' }, 503)
        : json({ status: 404, code: 'not_found', detail: 'x' }, 404),
    )
    renderAt('/')
    await userEvent.type(screen.getByLabelText('Repository URL'), 'https://github.com/a/b')
    await userEvent.click(screen.getByRole('button', { name: 'Scan repository' }))
    expect(await screen.findByText('The scan could not start yet')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('maps API problems to readable messages', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() =>
      json({ status: 422, code: 'invalid_repository_url', detail: 'x' }, 422),
    )
    renderAt('/')
    await userEvent.type(screen.getByLabelText('Repository URL'), 'https://github.com/a/b')
    await userEvent.click(screen.getByRole('button', { name: 'Scan repository' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/public GitHub URL/)
  })

  it('navigates to the scan after starting it', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((_input, init) =>
      init?.method === 'POST' ? json(SCAN, 202) : json({ status: 404, code: 'not_found', detail: 'x' }, 404),
    )
    const router = renderAt('/')
    await userEvent.type(screen.getByLabelText('Repository URL'), 'https://github.com/demo/npm')
    await userEvent.click(screen.getByRole('button', { name: 'Scan repository' }))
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
    const row = within(screen.getByRole('link', { name: 'CVE-2021-23337' }).closest('tr') as HTMLElement)
    expect(row.getByText('High')).toBeInTheDocument()
    expect(row.getByText('7.2')).toBeInTheDocument()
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
    expect(screen.getByRole('button', { name: 'Reset filters' })).toBeInTheDocument()
    const urls = fetch.mock.calls.map(([u]) => String(u))
    expect(urls.some((u) => u.includes('priority=1') && u.includes('scope=dev'))).toBe(true)
  })

  it('shows a running scan', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => json({ ...SCAN, status: 'running', outcome: null }))
    renderAt('/scans/7')
    expect(await screen.findByText('Scanning lockfiles and advisories…')).toHaveAttribute('role', 'status')
  })

  it('loads more than one page of findings (R-0)', async () => {
    const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input)
      if (url.includes('cursor=next')) return json({ items: [{ ...FINDING, id: 4, advisory: { display_id: 'GHSA-xxxx', ids: ['GHSA-xxxx'] } }], next_cursor: null })
      if (url.includes('/findings')) return json({ items: [FINDING], next_cursor: 'next' })
      return json(SCAN)
    })
    renderAt('/scans/7')
    await userEvent.click(await screen.findByRole('button', { name: 'Show more findings' }))
    expect(await screen.findByRole('link', { name: 'GHSA-xxxx' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'CVE-2021-23337' })).toBeInTheDocument()
    expect(fetch.mock.calls.some(([u]) => String(u).includes('limit=100'))).toBe(true)
    expect(screen.queryByRole('button', { name: 'Show more findings' })).toBeNull()
  })
})

describe('finding page', () => {
  it('shows summary as text and the identifiers', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).endsWith('/drafts') ? json(DRAFTS) : json({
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
            plan: PLAN,
          },
        ],
        history: [],
      }),
    )
    renderAt('/findings/3')
    expect(await screen.findByText(/Command injection/)).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
    expect(screen.getByText('7 days')).toBeInTheDocument()
    const calc = within(screen.getByRole('table', { name: /priority calculation/i }))
    expect(calc.getAllByRole('rowheader').map((th) => th.textContent)).toEqual([
      'Severity High 7.2CVSS_V3 from GHSA-35jh-r3h4-6jhm',
      'Direct dependency',
      'Used in production',
      'Fix available (4.17.21)',
      'Result',
    ])
    expect(calc.getAllByRole('cell').map((td) => td.textContent)).toEqual(['base P2', '\u22121', '\u00b10', '\u00b10', 'P1'])
    expect(screen.getByText(/does not change the priority/)).toBeInTheDocument()
    expect(document.title).toBe('CVE-2021-23337 in lodash · GitV')
    expect(screen.getByText('Update the direct dependency')).toBeInTheDocument()
    expect(screen.getByText('npm install lodash@4.17.21')).toBeInTheDocument()
    expect(await screen.findByText('CVE-2021-23337 in lodash 4.17.20 (P1)')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Copy pull request' })).toBeInTheDocument()
  })

  it('copies a draft and says so', async () => {
    const writeText = vi.fn(() => Promise.resolve())
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => json(DRAFTS))
    const { CopyBlock } = await import('./components/ui')
    render(<CopyBlock label="Issue" title={DRAFTS.issue.title} text={DRAFTS.issue.body} />)
    await userEvent.click(screen.getByRole('button', { name: 'Copy issue' }))
    expect(writeText).toHaveBeenCalledWith(`${DRAFTS.issue.title}\n\n${DRAFTS.issue.body}`)
    expect(await screen.findByText('Issue copied')).toBeInTheDocument()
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

  it('fills the field from an example that was not scanned yet', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => json({ status: 404, code: 'not_found', detail: 'x' }, 404))
    renderAt('/')
    const buttons = await screen.findAllByRole('button', { name: 'Use this URL' })
    await userEvent.click(buttons[0])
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
    const fixed = within(screen.getByRole('region', { name: 'Fixed (1)' }))
    expect(fixed.getByRole('cell', { name: 'CVE-2021-44906' })).toBeInTheDocument()
    expect(fixed.getByRole('cell', { name: 'minimist' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'New (0)' })).toBeInTheDocument()
    const changed = within(screen.getByRole('region', { name: 'Changed packages (1)' }))
    expect(changed.getAllByRole('cell').map((td) => td.textContent)).toEqual(['minimist', '1.2.5', '1.2.6'])
  })

  it('shows a page for unknown addresses', () => {
    renderAt('/nowhere')
    expect(screen.getByRole('heading', { level: 1, name: 'Page not found' })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Scan a repository' })).toHaveLength(2)
  })
})
