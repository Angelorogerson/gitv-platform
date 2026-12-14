import { describe, expect, it } from 'vitest'
import { ApiError, errorMessage } from './client'

describe('errorMessage', () => {
  it('names the reset time when GitHub limits requests (AK-01.6)', () => {
    const reset = '2026-12-14T15:00:00Z'
    const error = new ApiError({ status: 503, code: 'rate_limited', detail: 'x', reset_at: reset })
    expect(errorMessage(error)).toContain(new Date(reset).toLocaleTimeString())
  })

  it('keeps the plain message when no reset time is known', () => {
    const error = new ApiError({ status: 503, code: 'rate_limited', detail: 'x' })
    expect(errorMessage(error)).toBe('GitHub is limiting requests right now. Please try again later.')
  })
})
