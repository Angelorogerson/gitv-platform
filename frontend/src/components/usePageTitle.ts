import { useEffect } from 'react'

/** Sets the browser tab title, e.g. "qs · GitV" (D-17). */
export function usePageTitle(title: string | null) {
  useEffect(() => {
    document.title = title ? `${title} · GitV` : 'GitV'
  }, [title])
}
