"""Re-run the original frozen local-policy test without checking out an older working tree."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
REVISION = "c12774fa36327125d6aba3bec44b121b3d98359f"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "holdout")
    args = parser.parse_args()
    files = ["backend/app", "backend/run_holdout.py", "backend/requirements.txt",
             "backend/verify_monthly.py", "docs/holdout-protocol.json", "data/synthetic"]
    snapshot = subprocess.run(["git", "archive", "--format=zip", REVISION, *files],
                              cwd=ROOT, capture_output=True)
    if snapshot.returncode:
        sys.exit("The frozen revision requires the full MX1 Git history. "
                 "Use a full clone or run verify_monthly.py on the supplied archive.")
    with TemporaryDirectory(prefix="mx1-frozen-") as folder:
        with ZipFile(BytesIO(snapshot.stdout)) as archive:
            archive.extractall(folder)
        env = dict(os.environ, ANTHROPIC_API_KEY="", PYTHONPATH="", DATABASE_URL="sqlite:///test.db")
        subprocess.run([sys.executable, "backend/run_holdout.py", "--out", str(args.out.resolve())],
                       cwd=folder, env=env, check=True)


if __name__ == "__main__":
    main()
