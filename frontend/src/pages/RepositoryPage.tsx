import { useQuery } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { api, errorMessage, type Schemas } from '../api/client'
import { ErrorBox } from '../components/Layout'

export function RepositoryPage() {
  const { owner = '', name = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const repo = useQuery({ queryKey: ['repo', owner, name], queryFn: () => api.repository(owner, name) })
  const base = params.get('base') ?? ''
  const head = params.get('head') ?? ''
  const compare = useQuery({
    queryKey: ['compare', owner, name, base, head],
    queryFn: () => api.compare(owner, name, base, head),
    enabled: Boolean(base && head),
  })

  if (repo.isError) return <ErrorBox message={errorMessage(repo.error)} />
  if (!repo.data) return <p aria-busy="true">Loading…</p>
  const completed = repo.data.scans.filter((s) => s.outcome === 'completed')

  return (
    <section>
      <h1>
        {repo.data.owner}/{repo.data.name}
      </h1>
      <h2>Scans</h2>
      <ul className="scans">
        {repo.data.scans.map((s) => (
          <li key={s.id}>
            <Link to={`/scans/${s.id}`}>#{s.id}</Link> · <code>{s.commit_sha.slice(0, 12)}</code> ·{' '}
            {new Date(s.created_at).toLocaleString()} · {s.outcome ?? s.status}
          </li>
        ))}
      </ul>
      {completed.length >= 2 && (
        <ComparePicker
          scans={completed}
          base={base}
          head={head}
          onCompare={(b, h) => setParams({ base: b, head: h })}
        />
      )}
      {compare.isError && <ErrorBox message={errorMessage(compare.error)} />}
      {compare.data && <CompareResult result={compare.data} />}
    </section>
  )
}

function ComparePicker(props: {
  scans: Schemas['ScanListItem'][]
  base: string
  head: string
  onCompare: (base: string, head: string) => void
}) {
  const [base, setBase] = useState(props.base || String(props.scans[1].id))
  const [head, setHead] = useState(props.head || String(props.scans[0].id))
  function submit(event: FormEvent) {
    event.preventDefault()
    props.onCompare(base, head)
  }
  const options = props.scans.map((s) => (
    <option key={s.id} value={s.id}>
      #{s.id} ({s.commit_sha.slice(0, 7)})
    </option>
  ))
  return (
    <form onSubmit={submit} className="filters">
      <label>
        Before
        <select value={base} onChange={(e) => setBase(e.target.value)}>
          {options}
        </select>
      </label>
      <label>
        After
        <select value={head} onChange={(e) => setHead(e.target.value)}>
          {options}
        </select>
      </label>
      <button type="submit">Compare</button>
    </form>
  )
}

function CompareResult({ result }: { result: Schemas['ComparisonOut'] }) {
  const groups: [string, Schemas['FindingRef'][]][] = [
    ['Fixed', result.fixed],
    ['New', result.new],
    ['Unchanged', result.unchanged],
  ]
  return (
    <section aria-label="Comparison">
      <h2>
        Scan #{result.base} → #{result.head}
      </h2>
      {groups.map(([title, refs]) => (
        <div key={title}>
          <h3>
            {title} ({refs.length})
          </h3>
          <ul>
            {refs.map((r) => (
              <li key={`${r.package_name}-${r.group_key}`}>
                {r.package_name}: {r.group_key}
              </li>
            ))}
          </ul>
        </div>
      ))}
      {result.changed_packages.length > 0 && (
        <>
          <h3>Changed packages</h3>
          <ul>
            {result.changed_packages.map((c) => (
              <li key={c.name}>
                {c.name}: {c.old_versions.join(', ')} → {c.new_versions.join(', ')}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
