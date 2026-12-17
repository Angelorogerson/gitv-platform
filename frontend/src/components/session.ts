import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Me } from '../api/client'

export interface SessionState {
  /** The signed-in user, or null. */
  me: Me | null
  /** False when this GitV instance has no sign-in configured (no GitHub App yet). */
  loginAvailable: boolean
  loading: boolean
}

/** Who is signed in (GET /auth/session, always 200, so visitors see no console error). */
export function useSession(): SessionState {
  const query = useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        const status = await api.session()
        const me = status.authenticated && status.login && status.csrf_token
          ? { login: status.login, csrf_token: status.csrf_token }
          : null
        return { me, loginAvailable: status.login_available }
      } catch {
        return { me: null, loginAvailable: false }
      }
    },
    staleTime: 60_000,
    retry: false,
  })
  return {
    me: query.data?.me ?? null,
    loginAvailable: query.data?.loginAvailable ?? false,
    loading: query.isPending,
  }
}

/** Address of the sign-in, coming back to the current page afterwards. */
export function loginHref(path: string): string {
  return `/api/v1/auth/login?next=${encodeURIComponent(path)}`
}

export function useLogout() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (csrf: string) => api.logout(csrf),
    onSettled: () => client.invalidateQueries({ queryKey: ['me'] }),
  })
}
