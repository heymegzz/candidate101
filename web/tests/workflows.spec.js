import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

async function capture(page, name) {
  if (process.env.C101_SCREENSHOTS) {
    await page.screenshot({ path: `${process.env.C101_SCREENSHOTS}/${name}.png`, fullPage: true })
  }
}

test('pilot, K, control, filter, role, methods, reset and both downloads', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.setViewportSize({ width: 1440, height: 1020 })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Shortlist flips', exact: true })).toBeVisible()
  await expect(page.locator('.result-count')).toHaveText('3/8')
  await expect(page.getByRole('img', { name: /Original rank 1, revised rank 6, cutoff K equals 3/ })).toBeVisible()
  await capture(page, 'benchmark')
  const beforeRank = await page.locator('.snapshot tbody tr').first().innerText()
  const jsonEvent = page.waitForEvent('download')
  await page.getByRole('link', { name: 'JSON' }).click()
  const json = await jsonEvent
  const record = JSON.parse(await readFile(await json.path(), 'utf8'))
  const caseRow = record.rows.find(row => row.id === 'P1:paraphrase')
  expect(beforeRank).toContain(`#${caseRow.before.rank}`)
  const scoreText = await page.locator('.snapshot tbody tr').nth(1).innerText()
  expect(scoreText).toContain(caseRow.before.score.toFixed(4))
  expect(scoreText).toContain(caseRow.after.score.toFixed(4))
  expect(record.metrics.paraphrase.flips).toBe(Number((await page.locator('.result-count').innerText()).split('/')[0]))
  const csvEvent = page.waitForEvent('download')
  await page.getByRole('link', { name: 'CSV' }).click()
  const csv = await csvEvent
  const csvText = await readFile(await csv.path(), 'utf8')
  expect(csvText).toContain('P1:paraphrase')
  expect(csvText).toContain(String(caseRow.after.score))
  await page.getByLabel('Shortlist K').selectOption('2')
  await expect(page.getByRole('img', { name: /cutoff K equals 2/ })).toBeVisible()
  await page.getByLabel('Text change').selectOption('reorder')
  await expect(page.locator('.result-count')).toHaveText('0/8')
  await page.getByLabel('Flips only').check()
  await expect(page.getByText('No trials match the current filter.')).toBeVisible()
  await page.getByRole('button', { name: 'Reset', exact: true }).click()
  await expect(page.locator('.result-count')).toHaveText('3/8')
  await page.getByText('View 8 paired trials').click()
  await page.getByRole('button', { name: 'P3', exact: true }).click()
  await expect(page.getByRole('img', { name: /Original rank 2, revised rank 8/ })).toBeVisible()
  await page.getByLabel('Fixture pool').selectOption('backend')
  await page.getByLabel('Scoring method').selectOption('evidence')
  await expect(page.getByText('Criterion evidence and score bounds')).toBeVisible()
  const methods = await (await page.request.get('/api/methods')).json()
  if (methods.find(method => method.id === 'semantic').available) {
    await page.getByLabel('Scoring method').selectOption('semantic')
    await expect(page.getByText('Criterion evidence and score bounds')).toHaveCount(0)
  } else {
    await expect(page.locator('option[value="semantic"][disabled]')).toHaveCount(1)
  }
  await page.getByRole('button', { name: 'Method & limits' }).click()
  await page.getByRole('button', { name: 'Compare available methods' }).click()
  await expect(page.getByRole('row', { name: /Evidence rubric/ })).toBeVisible()
  expect(errors).toEqual([])
})

test('missing evidence resolves ownership, handles denial and resets', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1020 })
  await page.goto('/')
  await page.getByRole('button', { name: 'Missing evidence' }).click()
  await expect(page.getByRole('heading', { name: 'Which part of the database work did you implement yourself?' })).toBeVisible()
  await page.getByRole('button', { name: /I wrote the joins/ }).click()
  await expect(page.getByRole('status')).toHaveText('The profile crossed the cutoff.')
  await capture(page, 'evidence')
  await page.getByRole('button', { name: /A teammate wrote/ }).click()
  await expect(page.locator('.status.contradicted')).toHaveText('contradicted')
  await page.getByRole('button', { name: /I don't remember/ }).click()
  await expect(page.getByRole('status')).toHaveText('The conservative score and shortlist decision held.')
  await page.getByRole('button', { name: 'Reset reply' }).click()
  await expect(page.getByText('Added reply')).toHaveCount(0)
})

test('mobile layout and keyboard focus', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.locator('.result-count')).toHaveText('3/8')
  await capture(page, 'mobile')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/#main$/)
  const overflow = () => page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  expect(await overflow()).toBe(false)
  await page.getByRole('button', { name: 'Missing evidence' }).click()
  await expect(page.getByRole('button', { name: /I wrote the joins/ })).toBeVisible()
  expect(await overflow()).toBe(false)
})
