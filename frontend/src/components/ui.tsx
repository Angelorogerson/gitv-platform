import { type ReactNode, useEffect, useState } from 'react'
import { Link } from 'react-router'
import type { NoticeKind } from '../format'

type IconName = 'info' | 'clock' | 'alert' | 'external' | 'check'

const PATHS: Record<IconName, ReactNode> = {
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5M12 8h.01" />
    </>
  ),
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  alert: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v6M12 16h.01" />
    </>
  ),
  external: <path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />,
  check: <path d="M5 12l5 5 9-10" />,
}

/** One icon set: 24 grid, 1.5 stroke, no fill. Always next to text, so hidden from assistive tech. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false">
      {PATHS[name]}
    </svg>
  )
}

const NOTICE_ICON: Record<NoticeKind, IconName> = { info: 'info', wait: 'clock', error: 'alert' }

/** System notice. "wait" is for limits and outages the visitor did not cause; never red. */
export function Notice(props: { kind: NoticeKind; title: string; children?: ReactNode }) {
  return (
    <div className={`notice notice-${props.kind}`} role={props.kind === 'error' ? 'alert' : 'status'}>
      <Icon name={NOTICE_ICON[props.kind]} />
      <div className="notice-body">
        <p className="notice-title">{props.title}</p>
        {props.children}
      </div>
    </div>
  )
}

export function PriorityBadge({ value }: { value: number }) {
  return <span className={`badge p${value}`}>P{value}</span>
}

export function Breadcrumbs({ items }: { items: { to?: string; label: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="crumbs">
      <ol>
        {items.map((item, i) => (
          <li key={i}>
            {item.to ? (
              <Link to={item.to}>{item.label}</Link>
            ) : (
              <span aria-current="page">{item.label}</span>
            )}
          </li>
        ))}
      </ol>
    </nav>
  )
}

/** Loading placeholder in the shape of the page, with a text for screen readers. */
export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="loading" aria-busy="true" role="status">
      <span className="visually-hidden">{label}</span>
      <span className="skeleton skeleton-title" />
      <span className="skeleton skeleton-line" />
      <span className="skeleton skeleton-line short" />
    </div>
  )
}

const PRIORITIES = ['P1', 'P2', 'P3', 'P4'] as const

/** Counts per priority as text, plus one stacked bar that shows the share of urgent findings. */
export function Distribution({ counts, label }: { counts: Record<string, number>; label: string }) {
  const values = PRIORITIES.map((p) => [p, counts[p] ?? 0] as const)
  const total = values.reduce((sum, [, n]) => sum + n, 0)
  return (
    <div className="distribution">
      <dl className="counts" aria-label={label}>
        {values.map(([p, n]) => (
          <div key={p} className={n === 0 ? 'zero' : undefined}>
            <dt>
              <PriorityBadge value={Number(p.slice(1))} />
            </dt>
            <dd>{n}</dd>
          </div>
        ))}
      </dl>
      {total > 0 && (
        <div className="bar" aria-hidden="true">
          {values
            .filter(([, n]) => n > 0)
            .map(([p, n]) => (
              <span key={p} className={`seg ${p.toLowerCase()}`} style={{ flexGrow: n }} />
            ))}
        </div>
      )}
    </div>
  )
}

/** Dependency path in monospace; the vulnerable package is the last element and set in bold. */
export function DependencyPath(props: { path: string[]; lockfile: string; otherPaths: number }) {
  if (props.path.length === 0) {
    return <span className="muted">listed in {props.lockfile}</span>
  }
  const last = props.path.length - 1
  return (
    <span className="dep-path">
      <span className="mono" translate="no">
        {props.path.map((name, i) => (
          <span key={i}>
            {i > 0 && <span className="sep"> › </span>}
            {i === last ? <strong>{name}</strong> : name}
          </span>
        ))}
      </span>
      {props.otherPaths > 0 && (
        <span className="muted">
          {' '}
          +{props.otherPaths} {props.otherPaths === 1 ? 'path' : 'paths'}
        </span>
      )}
    </span>
  )
}

/** Text block with a copy button; "Copied" is announced to screen readers. */
export function CopyBlock(props: { label: string; title?: string; text: string }) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  useEffect(() => {
    if (state === 'idle') return
    const timer = setTimeout(() => setState('idle'), 2000)
    return () => clearTimeout(timer)
  }, [state])

  async function copy() {
    const text = props.title ? `${props.title}\n\n${props.text}` : props.text
    try {
      await navigator.clipboard.writeText(text)
      setState('copied')
    } catch {
      setState('failed')
    }
  }

  return (
    <div className="copy-block">
      <div className="copy-head">
        <span className="copy-label">{props.label}</span>
        <button type="button" className="secondary small" onClick={() => void copy()}>
          {state === 'copied' ? (
            <>
              <Icon name="check" /> Copied
            </>
          ) : (
            `Copy ${props.label.toLowerCase()}`
          )}
        </button>
        <span className="visually-hidden" aria-live="polite">
          {state === 'copied' ? `${props.label} copied` : state === 'failed' ? 'Copying failed, select the text instead' : ''}
        </span>
      </div>
      {props.title && <p className="copy-title">{props.title}</p>}
      <pre className="copy-text" tabIndex={0}>
        {props.text}
      </pre>
    </div>
  )
}
