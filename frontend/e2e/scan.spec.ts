import { expect, test } from '@playwright/test'

test('scan a repository, see P1 first and open its detail', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Repository URL').fill('https://github.com/demo/npm')
  await page.getByRole('button', { name: 'Scan repository' }).click()

  await expect(page).toHaveURL(/\/scans\/\d+$/)
  await expect(page.getByRole('heading', { level: 1, name: 'demo/npm' })).toBeVisible()
  const rows = page.locator('table.findings tbody tr')
  await expect(rows).toHaveCount(20, { timeout: 20_000 })
  await expect(rows.first().locator('.badge')).toHaveText('P1')

  await page.getByRole('link', { name: 'CVE-2021-23337' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('CVE-2021-23337 in lodash')
  await expect(page.getByText('Fix within')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Why this priority' })).toBeVisible()
})

test('invalid URL is explained, filters live in the URL', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Repository URL').fill('https://gitlab.com/a/b')
  await page.getByRole('button', { name: 'Scan repository' }).click()
  await expect(page.getByRole('alert')).toContainText('public GitHub URL')

  await page.getByLabel('Repository URL').fill('https://github.com/demo/npm')
  await page.getByRole('button', { name: 'Scan repository' }).click()
  await expect(page.locator('table.findings tbody tr').first()).toBeVisible({ timeout: 20_000 })
  await page.getByLabel('Scope').selectOption('dev')
  await expect(page).toHaveURL(/scope=dev/)
  const rows = page.locator('table.findings tbody tr')
  await expect(rows).not.toHaveCount(20)
  for (const name of await rows.locator('td:nth-child(2)').allTextContents()) {
    expect(name).toContain('minimist')
  }
})
