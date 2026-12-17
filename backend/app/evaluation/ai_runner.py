from typing import Any, Dict, Optional
from app.agents.claude_adapter import ClaudeAdapter
from app.services.ollama import MODE, Qwen, reasoning_source
from app.agents.coordinator_agent import CoordinatorAgent
from app.evaluation.metrics import compute_kpis
from app.evaluation.monthly import FORECAST_HOURS, MONTH_HOURS, monthly_orders
from app.simulator.simulation_engine import SimulationEngine


def run_ai_episode(
    seed: int,
    horizon_hours: float = 48.0,
    mode: str = "ai_multi_agent",
    run_id: Optional[str] = None,
    machine_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    order_book: list[dict] | None = None,
    factory_config: dict | None = None,
) -> Dict[str, Any]:
    claude = ClaudeAdapter()
    use_claude_api = mode == "claude_live"
    if use_claude_api and not claude.is_available():
        raise RuntimeError(claude.status()["blocker"])

    rid = run_id or f"AI-S{seed}"
    coordinator = CoordinatorAgent(claude, qwen=Qwen() if mode == MODE else None)

    def _callback(eng: SimulationEngine) -> None:
        coordinator.tick(eng, use_claude_api=use_claude_api)

    if horizon_hours == MONTH_HOURS and order_book is None and factory_config is None:
        order_book = monthly_orders(seed)
    engine = SimulationEngine(
        order_book=order_book,
        factory_config=factory_config,
        forecast_hours=FORECAST_HOURS if horizon_hours == MONTH_HOURS else float("inf"),
        run_id=rid,
        seed=seed,
        mode=mode,
        horizon_hours=horizon_hours,
        machine_overrides=machine_overrides,
        controller_callback=_callback,
    )
    engine.run_all()
    # Final coordination sweep at horizon end to dispatch any newly completed lots
    coordinator.tick(engine, use_claude_api=use_claude_api)

    kpis = compute_kpis(engine)
    return {
        "run_id": rid,
        "seed": seed,
        "mode": mode,
        "reasoning_source": reasoning_source(mode),
        "kpis": kpis,
        "proposals": coordinator.proposals_log,
        "decisions": coordinator.decisions_log,
        "agent_status": coordinator.latest_agent_status,
        "events": [e.to_dict() for e in engine.events],
        "engine": engine,
    }
