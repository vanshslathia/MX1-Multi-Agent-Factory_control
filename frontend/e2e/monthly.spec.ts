import { test, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';

test('monthly pairs and both archived logs survive navigation and download', async ({page:p}, info) => {
  test.setTimeout(300000);
  const errors: string[] = [];
  p.on('pageerror', e => errors.push(e.message));
  p.on('response', r => { if (r.status() >= 500) errors.push(r.url()) });
  const click = (name: string | RegExp) => p.getByRole('button', {name}).first().click();
  await p.goto('/');
  await click('Sign In to Control Tower');
  await click('Simulation Lab');
  await p.getByLabel('Benchmark duration').selectOption('720');
  await expect(p.getByText(/30 continuous days/)).toBeVisible();
  await click('Launch 50');
  await expect(p.getByText('running', {exact:true})).toBeVisible();
  await p.screenshot({path:info.outputPath('monthly-lab.png')});
  await expect(p.getByText('completed',{exact:true})).toBeVisible({timeout:255000});
  await click('Performance Comparison');
  await expect(p.getByText(/30 days per run/)).toBeVisible();
  await expect(p.getByRole('button',{name:/Replay agents seed/})).toHaveCount(50);
  await expect(p.getByRole('button',{name:/Replay FIFO seed/})).toHaveCount(50);
  await p.screenshot({path:info.outputPath('monthly-results.png')});
  await click(/^Replay agents seed 50$/);
  await expect(p.getByText(/Benchmark · Seed 50 · Agents · 720h · 360 orders/)).toBeVisible();
  await click('Next');
  await expect(p.getByText(/Step 2 \//)).toBeVisible();
  await p.screenshot({path:info.outputPath('monthly-replay.png')});
  const download = p.waitForEvent('download');
  await click('Download full replay');
  const log = JSON.parse(await readFile(await (await download).path(), 'utf8'));
  expect(log.run.seed).toBe(50);
  expect(log.timeline.length).toBe(log.proposals.length);
  expect(log.kpis.hard_constraint_violations).toBe(0);
  await p.reload();
  await click('Decision History');
  await p.getByLabel('Replay run').selectOption(log.run.run_id.replace('-AI-S50','-RB-S50'));
  await expect(p.getByText(/Benchmark · Seed 50 · FIFO · 720h · 360 orders/)).toBeVisible();
  await expect(p.locator('main span').filter({hasText:/^Rule-Based Controller$/}).first()).toBeVisible();
  await click('Performance Comparison');
  const archive = p.getByLabel('Saved benchmark');
  if (await archive.locator('option').count() > 1) {
    await archive.selectOption({index:1});
    await expect(p.getByText(/48h · AI Multi-Agent/)).toBeVisible();
  }
  expect(errors).toEqual([]);
});
