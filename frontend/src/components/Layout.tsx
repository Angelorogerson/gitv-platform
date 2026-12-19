import { Link, Outlet, useLocation } from 'react-router'
import { loginHref, useLogout, useSession } from './session'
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
          <nav className="top-nav" aria-label="Main">
            <Link to="/" className="top-link">
              Scan a repository
            </Link>
            <Account />
          </nav>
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

/** Sign-in state in the header (AP-5.5). Hidden when the instance has no sign-in. */
function Account() {
  const location = useLocation()
  const session = useSession()
  const logout = useLogout()
  if (session.loading) return null
  if (session.me) {
    const csrf = session.me.csrf_token
    return (
      <span className="account">
        <span className="muted">
          Signed in as <span translate="no">{session.me.login}</span>
        </span>
        <button type="button" className="link" onClick={() => logout.mutate(csrf)} disabled={logout.isPending}>
          Sign out
        </button>
      </span>
    )
  }
  if (!session.loginAvailable) return null
  return (
    <a className="top-link" href={loginHref(location.pathname + location.search)}>
      Sign in with GitHub
    </a>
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

/** Unexpected error while rendering a page (5xx page of AP-7.2); no details are shown. */
export function RouteError() {
  usePageTitle('Something went wrong')
  return (
    <section className="stack">
      <h1>Something went wrong</h1>
      <p>GitV could not show this page. Please try again in a moment.</p>
      <p>
        <a href="/">Back to the start page</a>
      </p>
    </section>
  )
}
