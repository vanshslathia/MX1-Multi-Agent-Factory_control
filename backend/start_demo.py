"""Run the built MX1 demo with local policies and a separate SQLite plant."""
import os
from pathlib import Path

import uvicorn


if __name__ == "__main__":
    backend = Path(__file__).resolve().parent
    if not (backend.parent / "frontend" / "dist" / "index.html").is_file():
        raise SystemExit("Run npm.cmd run build in frontend first.")
    os.environ["DATABASE_URL"] = "sqlite:///" + (backend / "mx1_demo.db").as_posix()
    os.environ["ANTHROPIC_API_KEY"] = ""
    os.environ["BENCHMARK_DIR"] = str(backend.parent / "output" / "benchmarks")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8010)

