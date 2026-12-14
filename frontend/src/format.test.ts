import { describe, expect, it } from 'vitest'
import type { Reason } from './api/client'
import { reasonLine, reasonRows, repoFromUrl, signed } from './format'

const reasons = (dependency: number, scope: number): Reason[] => [
  { key: 'severity', delta: 0, params: { level: 'high', score: 7.5, method: 'CVSS_V3', source: 'GitHub', base: 2 } },
  { key: 'dependency', delta: dependency, params: { direct: dependency < 0 } },
  { key: 'scope', delta: scope, params: { scope: scope > 0 ? 'dev' : 'prod' } },
  { key: 'fix', delta: 0, params: { available: true, version: '6.5.3' } },
]

describe('priority calculation', () => {
  it('keeps the order of FR-PR-05 and starts with the base', () => {
    const rows = reasonRows(reasons(-1, 0))
    expect(rows.map((r) => r.key)).toEqual(['severity', 'dependency', 'scope', 'fix'])
    expect(rows[0]).toMatchObject({ label: 'Severity High 7.5', detail: 'CVSS_V3 from GitHub', value: 'P2' })
    expect(rows[1].value).toBe('\u22121')
  })

  it('shows only non-zero adjustments in one line', () => {
    expect(reasonLine(reasons(-1, 0))).toBe('P2 base, \u22121 direct')
    expect(reasonLine(reasons(0, 1))).toBe('P2 base, +1 dev only')
    expect(reasonLine(reasons(0, 0))).toBe('P2 base, no adjustment')
    expect(reasonLine([])).toBe('')
  })

  it('writes signs with a real minus and ±0', () => {
    expect([signed(1), signed(-1), signed(0)]).toEqual(['+1', '\u22121', '\u00b10'])
  })
})

describe('repoFromUrl', () => {
  it('reads owner and name from a GitHub URL', () => {
    expect(repoFromUrl('https://github.com/Angelorogerson/gitv-demo-npm')).toEqual({ owner: 'Angelorogerson', name: 'gitv-demo-npm' })
    expect(repoFromUrl('https://gitlab.com/a/b')).toBeNull()
  })
})
