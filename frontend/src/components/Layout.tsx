import { Link, Outlet } from 'react-router'

export function Layout() {
  return (
    <>
      <header className="top">
        <Link to="/" className="brand">
          GitV
        </Link>
        <span className="tagline">Detect. Prioritize. Remediate. Verify.</span>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="foot">
        Data from <a href="https://osv.dev">OSV.dev</a>. GitV reads lockfiles of public repositories only.
      </footer>
    </>
  )
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <p role="alert" className="error">
      {message}
    </p>
  )
}

export function PriorityBadge({ value }: { value: number }) {
  return <span className={`badge p${value}`}>P{value}</span>
}
