import { test, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';

test('Ollama selector, local model health and Claude option', async ({page}) => {
  await page.goto('/');
  await page.getByRole('button', {name:'Sign In to Control Tower'}).click();
  await page.getByRole('button', {name:'Simulation Lab'}).first().click();
  const selector = page.getByLabel('Control Mode');
  await expect(selector.locator('option')).toHaveCount(4);
  await page.route('**/api/simulation/ollama', route => route.fulfill({
    json:{available:false, model:'qwen3:4b', blocker:'Local model missing. Run ollama pull qwen3:4b'}
  }));
  await selector.selectOption('ollama_local');
  await expect(page.getByText(/Local model missing/)).toBeVisible();
  await expect(page.getByText(/Ollama · Qwen3 4B vs FIFO/)).toBeVisible();
  await selector.selectOption('claude_live');
  await expect(page.getByText(/may incur charges/)).toBeVisible();
  await expect(page.getByRole('region', {name:'Local model'})).toHaveCount(0);
  await page.getByRole('button',{name:/Decision History/}).first().click();
  await page.getByRole('button',{name:'Replay Qwen3 4B'}).click();
  await expect(page.getByText(/Qwen3 4B · Local replay/)).toBeVisible();
  await expect(page.getByText(/Benchmark · Seed 42 · Agents · 48h/)).toBeVisible();
  await page.getByRole('button',{name:'Replay matched FIFO'}).click();
  await expect(page.getByText(/Benchmark · Seed 42 · FIFO · 48h/)).toBeVisible();
});

test('live local Qwen handles M2, replay and client comparison', async ({page:p}, info) => {
  test.skip(process.env.MX1_LIVE_OLLAMA !== '1', 'Enable explicitly on a machine with local qwen3:4b');
  test.setTimeout(900000);
  const errors:string[] = [];
  p.on('pageerror', e=>errors.push(e.message));
  p.on('response', r=>{if (r.status()>=400) errors.push(r.url())});
  const click = (name:string)=>p.getByRole('button',{name}).first().click();
  await p.goto('/');
  await click('Sign In to Control Tower');
  await click('Load Full 24');
  await expect(p.getByRole('button',{name:'Production Orders (24)'})).toBeEnabled();
  await click('Simulation Lab');
  await p.getByLabel('Control Mode').selectOption('ollama_local');
  await expect(p.getByText('Installed locally')).toBeVisible({timeout:10000});
  await click('Reset Interactive');
  await expect(p.locator('header')).toContainText('1h / 48h',{timeout:300000});
  await expect(p.getByRole('button',{name:/Trigger M2/})).toBeEnabled({timeout:15000});
  await p.screenshot({path:info.outputPath('local-lab.png')});
  await click('Trigger M2');
  await expect(p.getByRole('status')).toContainText('ORD-1001',{timeout:180000});
  await click('AI Agent Control Room');
  await expect(p.getByText(/CONFLICT-M2-ORD-1001/).first()).toBeVisible();
  await expect(p.getByRole('region',{name:'Qwen inference'})).toContainText('Maintenance Agent');
  await expect(p.locator('article').filter({hasText:'CONFLICT-M2-ORD-1001'}).first()).toContainText('Qwen3 Coordinator');
  await p.screenshot({path:info.outputPath('local-votes.png')});
  await click('Decision History');
  await expect(p.getByText(/Qwen3 4B · Local replay/)).toBeVisible();
  await click('Client Data');
  await click('Load Client Starter');
  await expect(p.getByRole('button',{name:'Production Orders (6)'})).toBeEnabled();
  await click('Save Data & Run');
  await p.getByLabel('Simulation provider').selectOption('ollama_local');
  await p.getByLabel(/Horizon/).fill('12');
  await click('Run Digital Twin &');
  await expect(p.getByRole('button',{name:'Export Summary Report'})).toBeVisible({timeout:410000});
  const download = p.waitForEvent('download');
  await click('Export Summary Report');
  const report = await readFile(await (await download).path(), 'utf8');
  expect(report).toContain('Ollama · Qwen3 4B');
  expect(report).toContain('0 constraint violations');
  expect(errors).toEqual([]);
});
