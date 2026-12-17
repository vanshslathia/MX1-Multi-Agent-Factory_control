# MX1 verification record · 17 December 2026

## Local model integration

The production build and all **48 backend tests and 11 Chrome workflows** passed. The live browser test requires local Qwen3 4B. The other workflows need no model or credentials. After setup, enable the optional local-only test in PowerShell with the following commands.

```powershell
$env:MX1_LIVE_OLLAMA = "1"
npm.cmd --prefix frontend run test:e2e
```

- [Backend coverage](../backend/tests/test_ollama.py) includes provider isolation, controlled override of the policy winner, missing models, invalid responses, redirects, step interruption, replay, private routes and paired archives. The Claude adapter was stubbed. No external inference was performed.
- [Chrome coverage](../frontend/e2e/ollama.spec.ts) includes offline status, provider selectors, both recorded example buttons, a real M2 disruption, local replay and a 12-hour client comparison with an exported report. A [separate real 48-hour run](ollama.md) records all 159 decisions and both controllers for seed 42.
- The original [frozen test](validation.md) was repeated with the new reproduction command. All input hashes, summary values and pair scores matched the reference after excluding run identifiers and timestamps.

The [overview regression test](../frontend/e2e/factory.spec.ts) runs the synthetic factory with local policies, checks the active provider label and confirms that the dashboard does not display an unrelated Claude configuration warning.

## Earlier client isolation and AI4I checks

All **33 backend tests** and **8 Chrome workflows** passed against local test databases. The production build passed, with the largest minified JS chunk at 418.24 kB. One third-party Starlette / AnyIO deprecation warning remains. Rerunning the training script reproduced the shipped JSON exactly.

- The [client test](../backend/tests/test_client_workspaces.py) verifies blank startup, private data, replay isolation and persistence across sign-in and manager reinitialization.
- The [AI4I tests](../backend/tests/test_ai4i.py) check the source digest, independently replay the 2,000 held-out readings, reject extra target fields, verify pre-flight and machine results, and confirm that example readings leave the factory untouched.
- The [browser test](../frontend/e2e/maintenance.spec.ts) checks the four UCI examples, manual edits, out-of-range readings, mobile width, draft isolation and the Digital Twin. The [results and manager guide](AI4I-Manager-Guide.md) distinguishes classifier metrics from the historical benchmark.

## Final synthetic evaluation

- [Frozen before scoring](holdout-protocol.json) at commit `c12774f`. The test used 50 matched 720-hour months. [Verification](validation.md) covered 100 episodes, 189,428 simulator events, 120,073 agent decisions, 10,259 fixed-rule decisions and 1,765 conflict records. A separate repeat matched every summary, pair and input hash after ignoring archive identifiers and timestamps.
- [Authenticated report test](../backend/tests/test_holdout.py) checks both replay formats, a nonexistent seed and separation from customer history. [Chrome test](../frontend/e2e/holdout.spec.ts) switches from practice to the held-out report, checks the loss and late-fee calculation, then opens both sides of the same month.
- The [recording walkthrough](manager-demo.md) was rehearsed against an isolated SQLite plant. The frontend suite also launches the full practice evaluation, downloads replays and switches between live and archived views. No live model, physical factory or hosted service was tested.

## Earlier checks · 16 December 2026

> **Monthly verification** · See the [30-day benchmark, all 100 saved runs and replay instructions](monthly.md). The original 48-hour quick demonstration retains its own results. Select the matching duration before presenting figures.

## Results

| Check | Outcome |
|---|---|
| Original suite before changes | 10 passed |
| Final backend suite | 25 passed, one upstream Starlette / AnyIO deprecation warning |
| TypeScript and Vite production build | Passed, no 500 kB warning. Original single JavaScript bundle 763.74 kB. Largest new chunk 418.24 kB for charts, entry 21.32 kB, React 223.34 kB and icons 19.70 kB. These are minified file sizes, not measured page-load times. |
| Chrome against built app and FastAPI | 6 end-to-end tests passed, including 1440 × 960 desktop and a 390 × 844 navigation check |
| Paired benchmark | 50 pairs at 48h and another 50 at 720h, zero recorded constraint breaches. See [monthly data](monthly-benchmark.json). See [raw data](benchmark.json). |
| Demo launcher | Local health endpoint returned ok and the page returned HTTP 200 at port 8010. |

## Run the checks again

From the project root with Python 3.12, the backend virtual environment, Node, installed packages and Google Chrome available, use PowerShell.

```powershell
Set-Location D:\MX-1
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -q
Set-Location frontend
npm.cmd run build
npm.cmd run test:e2e
```

Pytest uses a temporary SQLite database and disables live Claude calls. Playwright starts a server on loopback port 18761 with an isolated database under the ignored .pytest_cache folder. Use a free port 18761. Browser screenshots are under frontend/test-results. The demo server can stay open.

To reproduce the benchmark on the same synthetic data without modifying the saved reference file, run the following in PowerShell.

```powershell
Set-Location D:\MX-1\backend
.\.venv\Scripts\python.exe -c "import json, pathlib; from app.evaluation.comparison import run_paired_evaluation; r=run_paired_evaluation(); print(r['summary']); print('Matches reference', r==json.loads(pathlib.Path('../docs/benchmark.json').read_text()))"
```

## What was exercised

- [Original tests](../backend/tests/test_mx1.py) cover degradation, lockout, stock, held dispatch, tool permissions, coordination, reproducibility, paired statistics, authenticated replay and the custom-client path.
- [Upgrade tests](../backend/tests/test_upgrades.py) exercise a genuine 1h M2 interruption and resumed order, persisted costs, supplier arrival after two delays, unique rush jobs, pause, stale and completed run guards, invalid modes, missing credentials, CSV/XLSX import combinations, rejected files with no saved changes, quality recovery, violation counting and nonoverlapping machine intervals in both modes.
- [Browser tests](../frontend/e2e/factory.spec.ts) cover the ten signed-in screens, three account paths, registration, machine edits, three injected changes, autoplay across pages and stop at the horizon, replay filters, timeline interactions, single and paired runs, manual entry, invalid upload recovery, both presets, pinning across reload, unpinning, the downloaded report and small-screen navigation.
- Manual screenshot checks covered [Lab](screenshots/lab.png), [Twin](screenshots/twin.png), [cost cards](screenshots/agents.png) and [production timeline](screenshots/timeline.png).

## Corrections included in this release

- Live late charges use the current clock. Future deadlines no longer incur charges at hour 1.
- Below-threshold defects receive modeled rework so a short lot cannot remain permanently ready but unable to ship. Defect rate uses original inspected units, counting each once.
- The shield audits actual invalid states. It separates blocked proposals from observed breaches. Same-time repeated proposals no longer inflate the conflict count.
- Orders need unique IDs, valid routes, positive quantities and deadlines after arrival. Invalid imports leave the draft and saved data unchanged. A recipe component can be set to zero and then restored.
- The replay list can show all runs. Active charts use the actual order count and clock. A dashboard opened against an older backend explains that it needs a restart.

## Limits of verification

The live Claude path was checked for the no-key response only. No third-party requests were made for decisions. Real plant connections, concurrent multi-user load, large-scale deployment, other browser engines, physical mobile devices and exhaustive input combinations were outside this verification. The browser navigation test checks a narrow viewport in Chrome. Run-step timing can vary with browser throttling and database latency.

## Monthly release verification

The expanded suite passed **25 backend tests and 6 end-to-end Chrome tests**. The production build passed. One upstream Starlette/AnyIO deprecation warning remains. The new browser test launches all 50 monthly pairs, opens the agent record for seed 50, downloads its JSON, reloads the browser, opens the FIFO log, and switches back to a saved 48-hour result. The monthly test takes longer than the short demonstration.

The command-line monthly run and the browser experiment reproduced the same summary, average cost categories and per-seed results, excluding unique archive identifiers. The [archive verifier](../backend/verify_monthly.py) read all 100 records from the retained archive. The running demo on 8010 also reopened the saved experiment after a server restart. The local tests made no live provider requests.
