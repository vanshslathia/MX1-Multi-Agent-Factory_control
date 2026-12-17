"""Print or export the full synthetic factory used for one paired run."""
import argparse
import json
from pathlib import Path

from app.evaluation.synthetic import PROFILES, generate_plant

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--difficulty", choices=PROFILES, default="standard")
    parser.add_argument("--hours", type=int, choices=[48, 720], default=720)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = json.dumps(generate_plant(args.seed, args.difficulty, args.hours), indent=2)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as target:
            target.write(data + "\n")
    else:
        print(data)
