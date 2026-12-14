import { Link, Outlet } from 'react-router'
import { usePageTitle } from './usePageTitle'

export function Layout() {
  return (
    <>
      <a href="#content" className="skip-link">
        Skip to content
      </a>
      <header className="top">
        <div className="top-inner">
          <Link to="/" className="brand" translate="no">
            GitV
          </Link>
          <Link to="/" className="top-link">
            Scan a repository
          </Link>
        </div>
      </header>
      <main id="content" className="page" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="foot">
        <div className="foot-inner">
          <span>
            Advisory data from <a href="https://osv.dev">OSV.dev</a>. GitV reads lockfiles of public repositories only.
          </span>
          <a href="https://github.com/Angelorogerson/gitv-platform" translate="no">
            Source on GitHub
          </a>
        </div>
      </footer>
    </>
  )
}

export function NotFound() {
  usePageTitle('Page not found')
  return (
    <section className="stack">
      <h1>Page not found</h1>
      <p>This address does not lead to a scan, finding or repository in GitV.</p>
      <p>
        <Link to="/">Scan a repository</Link>
      </p>
    </section>
  )
}
