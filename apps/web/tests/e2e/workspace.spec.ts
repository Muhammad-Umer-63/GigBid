import { expect, test } from '@playwright/test'

test('suitable job survives refresh and approves the original thread', async ({ page }, info) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Build a customer churn prediction baseline' })).toBeVisible()
  await page.getByRole('button', { name: 'Analyze job' }).click()
  const studio = page.getByRole('region', { name: 'Proposal studio' })
  await expect(studio.getByText('Awaiting approval')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Retrieved evidence' })).toBeVisible()
  const thread = new URL(page.url()).searchParams.get('bid')
  expect(thread).toBeTruthy()
  await page.reload()
  await expect(studio.getByRole('button', { name: 'Approve local draft' })).toBeEnabled()
  await page.screenshot({ path: info.outputPath('pending-approval.png'), fullPage: true })
  const [response] = await Promise.all([
    page.waitForResponse(value => value.request().method() === 'POST' && value.url().endsWith('/approval')),
    studio.getByRole('button', { name: 'Approve local draft' }).click(),
  ])
  expect(response.ok()).toBeTruthy()
  const result = await response.json()
  expect(result.thread_id).toBe(thread)
  expect(result.state.draft_receipt.connects_spent).toBe(0)
  await expect(studio.getByText('Draft saved to the local marketplace. No Connects spent.')).toBeVisible()
  await page.reload()
  await expect(studio.getByText('Local draft saved', { exact: true })).toBeVisible()
})

test('risky job is skipped and shows its actual assessments', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /Unpaid trial/ }).click()
  await page.getByRole('button', { name: 'Analyze job' }).click()
  const timeline = page.getByRole('region', { name: 'Agent execution timeline' })
  await expect(timeline.getByText('Skipped', { exact: true })).toBeVisible()
  await expect(page.getByText('95%', { exact: true })).toBeVisible()
  await expect(page.getByText(/off platform contact · unpaid work/i)).toBeVisible()
  await expect(page.getByRole('region', { name: 'Proposal studio' })).toHaveCount(0)
})

test('conversation offers mock slots, rechecks an edit and rejects without saving', async ({ page }) => {
  await page.goto('/?view=conversation')
  await page.getByLabel('Incoming client message').fill('Can we book an interview?')
  await page.getByLabel('Interview date (optional)').fill('2026-12-01')
  await page.getByRole('button', { name: 'Analyze message' }).click()
  const studio = page.getByRole('region', { name: 'Reply studio' })
  await expect(studio.getByText(/10:00–10:30 PKT/)).toBeVisible()
  const thread = new URL(page.url()).searchParams.get('reply')
  await studio.getByRole('button', { name: 'Edit draft' }).click()
  await studio.getByLabel('Edit reply').fill('Could you confirm whether 15:00 PKT works for you?')
  const [edited] = await Promise.all([
    page.waitForResponse(value => value.request().method() === 'POST' && value.url().endsWith('/approval')),
    studio.getByRole('button', { name: 'Recheck edit' }).click(),
  ])
  expect(edited.ok()).toBeTruthy()
  expect((await edited.json()).thread_id).toBe(thread)
  await expect(studio.getByText('Could you confirm whether 15:00 PKT works for you?')).toBeVisible()
  await studio.getByRole('button', { name: 'Reject draft' }).click()
  await studio.getByLabel('Rejection reason (optional)').fill('Local browser verification')
  const [response] = await Promise.all([
    page.waitForResponse(value => value.request().method() === 'POST' && value.url().endsWith('/approval')),
    studio.getByRole('button', { name: 'Confirm rejection' }).click(),
  ])
  expect(response.ok()).toBeTruthy()
  expect((await response.json()).state.draft_receipt).toBeNull()
  await expect(page.getByRole('region', { name: 'Agent execution timeline' }).getByText('Rejected', { exact: true })).toBeVisible()
})

test('SSE receives actual graph node updates', async ({ page }) => {
  await page.goto('/')
  const result = await page.evaluate(async () => {
    const thread = window.crypto.randomUUID()
    const source = new EventSource('/api/runs/bid/' + thread + '/events')
    const nodes: string[] = []
    const opened = new Promise<void>((resolve, reject) => {
      source.addEventListener('open', () => resolve(), { once: true })
      source.addEventListener('error', () => reject(new Error('Run stream failed')), { once: true })
    })
    const decided = new Promise<void>(resolve => {
      source.addEventListener('checkpoint', event => {
        const node = JSON.parse(event.data).node as string
        nodes.push(node)
        if (node === 'decide') resolve()
      })
    })
    try {
      await opened
      const response = await fetch('/api/jobs/sample-job-002/bids', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ thread_id: thread }),
      })
      if (!response.ok) throw new Error('Risky workflow failed: ' + response.status)
      await Promise.race([decided, new Promise(resolve => setTimeout(resolve, 8000))])
      return { nodes, status: (await response.json()).status }
    } finally {
      source.close()
    }
  })
  expect(result.status).toBe('skipped')
  expect(result.nodes).toContain('scout')
  expect(result.nodes).toContain('decide')
})

test('evaluation displays the measured result on a mobile viewport @offline', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const response = page.waitForResponse(value => value.url().endsWith('/api/evaluations/rag'))
  await page.goto('/?view=evaluation')
  const report = await (await response).json()
  await expect(page.getByRole('row', { name: /^V2 / })).toContainText(report.variants.v2.aggregate.ndcg_at_10.toFixed(3))
  await expect(page.getByText('local_mock', { exact: true })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('marketplace MCP lists the two local starter jobs @offline', async ({ page }) => {
  await page.goto('/')
  const jobs = page.getByRole('region', { name: 'Marketplace jobs' })
  await expect(jobs.getByRole('button')).toHaveCount(2)
  await expect(page.getByRole('heading', { name: 'Build a customer churn prediction baseline' })).toBeVisible()
})
