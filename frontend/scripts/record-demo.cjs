// Requires the separate, disposable demo server. Never target an operator workspace.
const {chromium} = require('playwright');
const path = require('node:path');
const {mkdirSync} = require('node:fs');
const dry = process.argv.includes('--check');
const folder = path.resolve(__dirname, '../../tmp/recording');
mkdirSync(folder, {recursive:true});
const viewport = {width:1440,height:900};
async function main() {
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try {
    const ctx = await browser.newContext({viewport, recordVideo: dry ? undefined : {dir:folder,size:viewport}});
    const p = await ctx.newPage();
    p.setDefaultTimeout(6500);
    const errors = [];
    p.on('pageerror', e => errors.push(e.message));
    p.on('response', r => {if (r.status()>=500) errors.push(r.url())});
    await p.addInitScript(() => document.addEventListener('pointerdown', e => {
      const ring = document.createElement('div');
      ring.style.cssText = 'position:fixed;z-index:9999;pointer-events:none;border-radius:50%;border:3px solid #22d3ee;width:44px;height:44px;left:'+(e.clientX-22)+'px;top:'+(e.clientY-22)+'px';
      document.body.appendChild(ring);
      ring.animate([{transform:'scale(.45)',opacity:1},{transform:'scale(1.7)',opacity:0}],{duration:650}).finished.then(()=>ring.remove());
    }));
    await p.goto('http://127.0.0.1:18770/');
    const start = Date.now();
    const btn = name => p.getByRole('button',{name}).first();
    const click = name => btn(name).click();
    const center = locator => locator.first().evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
    const shot = name => p.screenshot({path:path.join(folder,name+'.png')});
    const at = async (s, name, action) => {
      if (!dry) await p.waitForTimeout(Math.max(0,start+s*1000-Date.now()));
      console.log(s, name);
      await action();
      if (dry) await p.waitForTimeout(240);
      if (errors.length) throw Error(errors.join());
    };
    await at(9,'login',()=>click('Sign In to Control Tower'));
    await at(14,'plant',()=>click('Load Full 24'));
    await btn('Production Orders (24)').waitFor();
    await at(19,'orders',()=>center(p.getByRole('row').nth(2)));
    await at(25,'machines',()=>click('Machines & Health'));
    await at(26,'M2',()=>center(p.getByRole('row').filter({hasText:'M2'})));
    await at(30,'materials',()=>click('Inventory & Stock'));
    await at(35,'recipes',()=>click('Products, BOM'));
    await at(40,'analysis',()=>click('Save Data & Run'));
    await btn('Run Digital Twin &').waitFor();
    await p.locator('main').evaluate(e=>e.scrollTo(0,0));
    await at(50,'client run',()=>click('Run Digital Twin &'));
    await btn('Export Summary Report').waitFor();
    await at(55,'report',async()=>{
      const [dl] = await Promise.all([p.waitForEvent('download'), click('Export Summary Report')]);
      if (await dl.failure()) throw Error('Download failed');
    });
    await at(60,'executive',()=>click('Executive Overview'));
    await at(69,'lab',()=>click('Simulation Lab'));
    await at(73,'reset',()=>click('Reset Interactive'));
    await p.locator('header').getByText(/1h \/ 48h/).first().waitFor();
    await at(80,'twin',()=>click('Digital Twin'));
    await at(89,'injector',()=>click('Simulation Lab'));
    await at(91,'find shock',()=>center(btn('Trigger M2')));
    await at(94,'live shock',()=>click('Trigger M2'));
    await p.getByRole('status').filter({hasText:'ORD-1001'}).waitFor();
    await at(99,'agents',()=>click('AI Agent Control Room'));
    const conflict = p.locator('article').filter({hasText:'CONFLICT-M2-ORD-1001'}).first();
    await at(103,'comparison',()=>center(conflict));
    console.log(await conflict.innerText());
    await at(109,'card',()=>shot('card'));
    await at(120,'step',()=>click('Simulation Lab'));
    await at(122,'advance',()=>click('Step +4h'));
    await at(125,'schedule',()=>click('Production Management'));
    await at(130,'job',()=>click(/M1 · ORD-1001/));
    await at(135,'line B',()=>click(/^LINE-B$/));
    await at(140,'stock',()=>click('Inventory & Materials'));
    await at(149,'quality',()=>click('Quality & Maintenance'));
    const model = p.getByRole('region',{name:'AI4I maintenance model'});
    await at(152,'model',()=>center(model));
    await at(160,'hit',()=>click('Detected failure'));
    await at(163,'explain',async()=>{await model.getByText('How the tree decided').click();await center(model)});
    await at(166,'evidence',()=>shot('model'));
    await at(170,'miss',()=>click('Missed failure'));
    await model.getByText(/Recorded · Failure · Overstrain/).waitFor();
    await at(180,'false alarm',()=>click('False alarm'));
    await at(189,'practice',()=>click('Simulation Lab'));
    await at(191,'difficulty',async()=>{
      await p.getByLabel('Benchmark duration').selectOption('720');
      await p.getByLabel('Synthetic plant difficulty').selectOption('stress');
      await center(p.getByLabel('Synthetic plant difficulty'));
    });
    await at(199,'compare',()=>click('Performance Comparison'));
    const holdout = async()=>{await click('Held-out test');await btn('Inspect agents').waitFor()};
    await at(200,'held out',holdout);
    await at(208,'evidence',()=>shot('heldout'));
    await at(217,'KPIs',()=>center(p.getByText('Average OTIF (AI vs Baseline)')));
    await at(229,'tradeoff',()=>center(p.getByText('Where the agents lost')));
    await at(240,'agents log',()=>click('Inspect agents'));
    await p.getByText(/Benchmark · Seed 73044 · Agents/).waitFor();
    await at(245,'decision',()=>click('Next'));
    await at(250,'FIFO log',async()=>{
      const sel = p.getByLabel('Replay run');
      await sel.selectOption((await sel.inputValue()).replace('-AI-', '-RB-'));
      await p.getByText(/Benchmark · Seed 73044 · FIFO/).waitFor();
    });
    await at(255,'download',async()=>{
      const [dl] = await Promise.all([p.waitForEvent('download'),click('Download full replay')]);
      if (await dl.failure()) throw Error('Replay download failed');
    });
    await at(260,'return',async()=>{await click('Performance Comparison');await holdout()});
    await at(270,'intervals',()=>center(p.getByText(/Paired Statistical Significance/)));
    await at(280,'summary',()=>p.locator('main').evaluate(e=>e.scrollTo(0,0)));
    await at(301,'end',async()=>{});
    await ctx.close();
    if (!dry) await p.video().saveAs(path.join(folder,'capture.webm'));
  } finally {await browser.close()}
}
main().catch(err=>{console.error(err);process.exitCode=1});
