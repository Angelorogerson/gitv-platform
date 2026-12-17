import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, type RouteObject, RouterProvider } from 'react-router'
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

const DETAIL = {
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
        allowed_targets: ['triaged', 'remediation_planned', 'accepted_risk', 'false_positive'],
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
      }

const ANONYMOUS = () => json({ authenticated: false, login_available: true, login: null, csrf_token: null })
const SIGNED_IN = (csrf: string) => json({ authenticated: true, login_available: true, login: 'alice', csrf_token: csrf })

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
      String(input).endsWith('/drafts') ? json(DRAFTS) : String(input).endsWith('/auth/session') ? ANONYMOUS() : String(input).endsWith('/remediation') ? json(null) : json(DETAIL),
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

describe('status change', () => {
  it('asks visitors to sign in instead of showing the form', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) =>
      String(input).endsWith('/auth/session') ? ANONYMOUS() : String(input).endsWith('/drafts') ? json(DRAFTS) : String(input).endsWith('/remediation') ? json(null) : json(DETAIL),
    )
    renderAt('/findings/3')
    const panel = within((await screen.findByRole('heading', { name: 'Status' })).closest('section') as HTMLElement)
    expect(await panel.findByRole('link', { name: 'Sign in with GitHub' })).toHaveAttribute(
      'href', '/api/v1/auth/login?next=%2Ffindings%2F3',
    )
    expect(panel.queryByRole('button', { name: 'Change status' })).toBeNull()
    expect(screen.getAllByRole('link', { name: 'Sign in with GitHub' })).toHaveLength(3)
  })

  it('accepts a risk with reason and date and sends the CSRF token', async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
      const url = String(input)
      calls.push({ url, init })
      if (url.endsWith('/auth/session')) return SIGNED_IN('t0ken')
      if (url.endsWith('/transitions')) return json({ state: 'accepted_risk', allowed_targets: [] })
      if (url.endsWith('/remediation')) return json(null)
      return url.endsWith('/drafts') ? json(DRAFTS) : json(DETAIL)
    })
    renderAt('/findings/3')
    expect(await screen.findByText('Signed in as')).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('radio', { name: 'Accepted risk' }))
    await userEvent.type(screen.getByLabelText('Reason'), 'Not reachable from outside')
    const date = screen.getByLabelText(/Accept until/)
    expect(date).toHaveAttribute('max')
    await userEvent.type(date, '2027-01-31')
    await userEvent.click(screen.getByRole('button', { name: 'Change status' }))
    await waitFor(() => expect(calls.some((c) => c.url.endsWith('/transitions'))).toBe(true))
    const sent = calls.find((c) => c.url.endsWith('/transitions'))
    expect(sent?.init?.method).toBe('POST')
    expect((sent?.init?.headers as Record<string, string>)['X-CSRF-Token']).toBe('t0ken')
    expect(JSON.parse(String(sent?.init?.body))).toEqual({
      target: 'accepted_risk', reason: 'Not reachable from outside', expires_on: '2027-01-31',
    })
  })

  it('explains a missing installation', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input)
      if (url.endsWith('/auth/session')) return SIGNED_IN('t')
      if (url.endsWith('/transitions')) {
        return json({ status: 403, code: 'installation_required', detail: 'x' }, 403)
      }
      if (url.endsWith('/remediation')) return json(null)
      return url.endsWith('/drafts') ? json(DRAFTS) : json(DETAIL)
    })
    renderAt('/findings/3')
    await userEvent.click(await screen.findByRole('radio', { name: 'Triaged' }))
    await userEvent.click(screen.getByRole('button', { name: 'Change status' }))
    expect(await screen.findByText(/Only the owner of this repository/)).toBeInTheDocument()
  })
})

const REMEDIATION = {
  id: 5,
  finding_id: 3,
  step: 'verified_on_branch',
  package: 'lodash',
  ecosystem: 'npm',
  installed_version: '4.17.20',
  target_version: '4.17.21',
  major_update: false,
  branch: 'gitv/fix-3-a1b2c3',
  workflow_run_url: 'https://github.com/demo/npm/actions/runs/9',
  pr_number: 12,
  pr_url: 'https://github.com/demo/npm/pull/12',
  head_sha: 'abc1234def',
  validation: 'passed',
  checks: [{ name: 'test', status: 'completed', conclusion: 'success', url: 'https://github.com/demo/npm/runs/1' }],
  failure: null,
  before_scan_id: 7,
  branch_scan_id: 8,
  after_scan_id: null,
  created_at: '2026-12-17T10:00:00Z',
  refreshed_at: '2026-12-17T10:01:00Z',
  finished_at: null,
  next_refresh_at: '2026-12-17T10:01:30Z',
}

describe('automatic update', () => {
  it('starts the update with the CSRF token and shows progress', async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
      const url = String(input)
      calls.push({ url, init })
      if (url.endsWith('/auth/session')) return SIGNED_IN('t0ken')
      if (url.endsWith('/remediation')) return json(null)
      if (url.endsWith('/remediations')) return json({ ...REMEDIATION, step: 'dispatched', pr_number: null, pr_url: null, checks: [], validation: null, branch_scan_id: null, next_refresh_at: null }, 201)
      return url.endsWith('/drafts') ? json(DRAFTS) : json(DETAIL)
    })
    renderAt('/findings/3')
    await userEvent.click(await screen.findByRole('button', { name: 'Open update pull request' }))
    const sent = calls.find((c) => c.url.endsWith('/remediations'))
    expect((sent?.init?.headers as Record<string, string>)['X-CSRF-Token']).toBe('t0ken')
    expect(JSON.parse(String(sent?.init?.body))).toEqual({ confirm_major: false })
    expect(await screen.findByText('gitv/fix-3-a1b2c3')).toBeInTheDocument()
    expect(screen.getByText(/Update workflow in your repository/)).toBeInTheDocument()
  })

  it('shows checks, the pull request link and "verified on branch"', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-12-17T10:01:10Z'))
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input)
      if (url.endsWith('/auth/session')) return ANONYMOUS()
      if (url.endsWith('/remediation')) return json(REMEDIATION)
      return url.endsWith('/drafts') ? json(DRAFTS) : json(DETAIL)
    })
    renderAt('/findings/3')
    expect(await screen.findByText(/Verified on branch/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '#12' })).toHaveAttribute('href', 'https://github.com/demo/npm/pull/12')
    const checks = within(screen.getByRole('table', { name: /Checks at abc1234/ }))
    expect(checks.getByRole('link', { name: 'test' })).toBeInTheDocument()
    expect(checks.getByText('success')).toBeInTheDocument()
    expect(screen.getByText(/Merged by you/).closest('li')).toHaveClass('fix-current')
    vi.useRealTimers()
  })

  it('reads GitHub once when the page opens and explains a failed check', async () => {
    let refreshes = 0
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input)
      if (url.endsWith('/auth/session')) return SIGNED_IN('t')
      if (url.endsWith('/remediation')) return json({ ...REMEDIATION, step: 'pull_request_open', next_refresh_at: null })
      if (url.endsWith('/refresh')) {
        refreshes += 1
        return json({
          ...REMEDIATION,
          step: 'failed',
          validation: 'failed',
          checks: [{ name: 'unit', status: 'completed', conclusion: 'failure', url: 'https://github.com/demo/npm/runs/2' }],
          failure: { code: 'checks_failed', detail: 'Checks failed: unit', url: 'https://github.com/demo/npm/runs/2' },
          finished_at: '2026-12-17T10:02:00Z',
          next_refresh_at: null,
        })
      }
      return url.endsWith('/drafts') ? json(DRAFTS) : json(DETAIL)
    })
    renderAt('/findings/3')
    expect(await screen.findByText('Checks failed: unit')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Details on GitHub' })).toHaveAttribute('href', 'https://github.com/demo/npm/runs/2')
    expect(refreshes).toBe(1)
    expect(screen.getByRole('button', { name: 'Try the update again' })).toBeInTheDocument()
  })

  it('needs a confirmation for a new major version', async () => {
    const major = {
      ...DETAIL,
      occurrences: DETAIL.occurrences.map((o) => ({ ...o, plan: { ...o.plan, major_update: true, candidate: '5.0.0' } })),
    }
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = String(input)
      if (url.endsWith('/auth/session')) return SIGNED_IN('t')
      if (url.endsWith('/remediation')) return json(null)
      return url.endsWith('/drafts') ? json(DRAFTS) : json(major)
    })
    renderAt('/findings/3')
    const button = await screen.findByRole('button', { name: 'Open update pull request' })
    expect(button).toBeDisabled()
    await userEvent.click(screen.getByRole('checkbox', { name: /new major version/ }))
    expect(button).toBeEnabled()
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

  it('shows an error page without details when a page fails to render', () => {
    const Broken = () => {
      throw new Error('secret internal detail')
    }
    const spy = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    const layout = routes[0]
    const broken: RouteObject[] = [
      { element: layout.element, errorElement: layout.errorElement, children: [{ path: '/', element: <Broken /> }] },
    ]
    const router = createMemoryRouter(broken, { initialEntries: ['/'] })
    render(
      <QueryClientProvider client={makeQueryClient()}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    )
    expect(screen.getByRole('heading', { level: 1, name: 'Something went wrong' })).toBeInTheDocument()
    expect(screen.queryByText(/secret internal detail/)).not.toBeInTheDocument()
    spy.mockRestore()
  })
})
