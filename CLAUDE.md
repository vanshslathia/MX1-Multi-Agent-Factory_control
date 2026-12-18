@AGENTS.md

## Claude Code in MX1

Use the [task map](agent.md) to locate the implementation and a focused regression test. The [shared instructions](AGENTS.md) contain setup, commands and safety rules.

- Working on this repository does not require enabling the application's `claude_live` mode. Use local policies for ordinary development. Verify Claude routing with the stub in [test_ollama.py](backend/tests/test_ollama.py).
- When changing model behavior, trace a proposal from [the Coordinator](backend/app/agents/coordinator_agent.py) through the simulator to its replay. Qwen votes on server-defined candidates. Keep tool arguments and cost estimates under server control. Invalid local responses must stop the run without a provider switch.
- For browser changes, build first. This focused check exercises provider selection and the saved Qwen and FIFO replays without running live inference.

```powershell
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e -- e2e/ollama.spec.ts -g "Ollama selector"
```

See [local model setup](docs/ollama.md) for optional live Qwen testing.
