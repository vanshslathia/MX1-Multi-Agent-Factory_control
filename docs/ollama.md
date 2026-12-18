# Run MX1 with Qwen3 4B on your computer

MX1 can use one local language model for four specialists and a Coordinator. The model runs through Ollama on the same computer as the backend. The local path uses no API key, hosted inference or billing trial. The included replays use synthetic data.

## Replay the saved Qwen and FIFO runs

1. Sign in and open **Decision History & Replay**.
2. Click **Replay Qwen3 4B**. Read the provider, seed, order count, violations and cost. Choose **Next** to inspect decisions or **Download full replay** to get the data.
3. Click **Replay matched FIFO** to see the fixed rules on the same synthetic inputs.

Both records come from the [saved example](../data/examples/EVAL-9ccf094c3e914bf78d3e6a9d7d606933.zip). Viewing them requires no model calls and makes no changes to your plant.

## Run it live

Use the prefilled demo account. **Load Full 24-Order Plant** replaces the selected workspace inputs. Registered accounts have separate workspaces.

1. In **Client Data & AI Journey**, load the full 24-order plant.
2. Open **Simulation Lab**, set seed **42**, choose **Ollama · Qwen3 4B (Local)** under **Control Mode**, and check for **Installed locally**. This checks the local model list. The first decision loads the weights.
3. Leave Auto-Play off and choose **Reset Interactive**. Wait for the clock to reach hour 1. The sidebar must show Ollama. Changing the dropdown alone leaves an existing run untouched.
4. Choose **Trigger M2 thermal / wear spike** while M2 is working on ORD-1001. Open **AI Agent Control Room**. The role counts are completed local requests. Specialists without eligible actions do not call the model.
5. Find the M2 conflict. In the verified browser run Qwen chose service at the next safe boundary, estimated at $1,354.75 against $1,787.75 for waiting. The $433 difference is a decision estimate. Use **Step +4h** and **Production Management** to inspect what actually happened.
6. Open **Decision History & Replay**. Choose the active run to inspect the specialist vote, Coordinator reason, validation and outcome. The two recorded-example buttons open a separate run without injected shocks.
7. For your own comparison, return to **Client Data & AI Journey**, save your synthetic inputs, and run the pre-flight checks. In Step 2 choose **Simulation provider → Ollama · Qwen3 4B**, then **Run Digital Twin & AI Control Tower**. The pre-flight checks use the original local analysis. The selected provider controls the simulation. Step 3 compares the same starting data with FIFO and includes the provider in the exported report.

![Local provider selection in Simulation Lab](screenshots/ollama-local-lab.png)

![Live M2 shock and the Qwen Coordinator decision](screenshots/ollama-local-votes.png)

## What the live test measured

The following is a **single synthetic practice case**. The 48-hour comparison used seed 42, 24 orders, no injected shock, and the same starting conditions for both methods. The separate live shock demonstration above starts a new interactive run.

| Measure | FIFO and fixed service | Qwen3 4B |
| --- | ---: | ---: |
| On time and in full | 45.83% | 62.50% |
| Simulated operating cost | $58,167.44 | $38,785.13 |
| Downtime in machine-hours | 26.82 | 21.91 |
| Breakdowns | 6 | 3 |
| Recorded hard violations | 0 | 0 |

- Qwen improved delivery by 16.67 percentage points and lowered simulated cost by $19,382.31 in this example. The local run took about 224 seconds after model warm-up on a laptop with a 4 GB RTX 3050. The first cold request took about two minutes on this machine. Other systems can differ.
- The model processed 159 candidate actions in 126 calls. Maintenance made 6 calls, quality 15, scheduling 39, materials 16 and the Coordinator 50. The log contains 5 conflict records. The simulator blocked two reservations that exceeded the stock then available to orders ORD-1014 and ORD-1019. Neither action executed.
- The example cannot establish general performance. **Performance Comparison → Held-out test** measures the original policy controller. Qwen has not been evaluated on 50 fresh reserved months. A 50-seed Qwen practice run can take hours or days. Auto-Play waits for each model response before advancing again.

## Start the local services on Windows

Install [Ollama for Windows](https://ollama.com/download/windows) and follow the [MX1 setup instructions](../README.md#quick-start). Use a single Ollama server on `127.0.0.1:11434`. If the desktop app already runs that server, skip the launcher.

To start the server manually, open PowerShell in the project root. The launcher uses `.local/ollama/ollama.exe` with weights in `.local/models/` when the portable executable exists. Otherwise it starts the installed Ollama executable with its configured model store. The launcher disables cloud features and limits concurrency.

```powershell
.\backend\start_ollama.ps1
```

With the server running, open a separate terminal. Download the model once and verify that it appears in the local model list.

```powershell
ollama pull qwen3:4b
ollama list
```

If MX1 is already running, use the existing website. Otherwise run the following commands from the project root, then open [MX1 on port 8000](http://127.0.0.1:8000).

```powershell
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

The optional demo launcher `backend/start_demo.py` uses a separate database on port 8010 and clears the Claude key.

## Troubleshooting

- **Unavailable** means the server is missing, still starting, or cannot find the local model. Verify the server and click **Check again**. Use `Invoke-RestMethod http://127.0.0.1:11434/api/tags` to see its model list.
- **Invalid or interrupted inference** stops the decision cycle. A failed launch leaves the prior active run in place. If a step fails after time has advanced, the run is marked failed. Fix Ollama and reset before continuing. No automatic retry, paid service or policy fallback occurs.
- **Claude** remains available through the existing Anthropic adapter and requires separately authorized credentials. It can incur charges. Keep the local mode selected for a zero-spend run.

## How the decisions work

The four existing specialist analyses form candidate simulator calls with fixed identifiers and arguments. [Qwen](../backend/app/services/ollama.py) sees only the relevant candidate observations, parameters and urgency for each role. It votes to propose or defer. The [Coordinator](../backend/app/agents/coordinator_agent.py) reviews the votes with simulator-priced alternatives, without receiving the original policy winner. It selects one of five outcomes per candidate. Delivery, protection and cost reduction approve the tool. Waiting or avoiding an interruption defer it. The displayed explanation expands those codes. These are bounded choices and server-computed dollar amounts.

MX1 sends [schema-constrained JSON](https://docs.ollama.com/capabilities/structured-outputs) to the local chat endpoint, in batches of up to five candidates. Model responses cannot supply new simulator arguments or invoke arbitrary tools. The server validates all votes before execution. Approved actions pass through the same simulator permissions, stock checks and safety lockouts as the other controllers. The model digest, votes, provider, validation and outcome are available in the replay records. Model behavior can vary across runtimes even at temperature zero.

Tested with Ollama 0.40.23 and [Qwen3 4B Q4_K_M](https://ollama.com/library/qwen3:4b), model digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. Qwen3 4B uses the Apache 2.0 licence. The model weights and runtime are not distributed with the project.
