"""Runs a method on the cases and saves each answer at once, so a stopped run can go on later.

python scripts/run_eval.py checklist
python scripts/run_eval.py agent --limit 20 --minutes 10
"""

import argparse
import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from adappeal.agent import investigate  # noqa: E402
from adappeal.baselines import checklist, one_answer  # noqa: E402
from adappeal.cases import all_cases  # noqa: E402
from adappeal.evaluate import summary  # noqa: E402
from adappeal.gemini import DailyLimit, Gemini  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("method", choices=["checklist", "one_answer", "agent"])
p.add_argument("--limit", type=int, default=0, help="run only this many new cases, chosen at random")
p.add_argument("--only", choices=["all", "kept_aside", "open", "special"], default="all")
p.add_argument("--workers", type=int, default=1)
p.add_argument("--per-minute", type=int, default=14, help="calls a minute; the free limit is 15")
p.add_argument("--minutes", type=float, default=0, help="stop starting new cases after this long")
a = p.parse_args()

path = ROOT / f"data/runs/{a.method}.jsonl"
path.parent.mkdir(exist_ok=True)
if a.method == "checklist":
    path.unlink(missing_ok=True)
saved = {r["case"]: r for r in map(json.loads, path.read_text().splitlines())} if path.exists() else {}
pick = {
    "all": lambda c: True,
    "kept_aside": lambda c: c.held_out,
    "open": lambda c: not c.held_out and "-" in c.id,
    "special": lambda c: "-" not in c.id,
}
todo = [c for c in all_cases() if c.id not in saved and pick[a.only](c)]
random.Random(7).shuffle(todo)
todo = todo[: a.limit or None]
model = None if a.method == "checklist" else Gemini(per_minute=a.per_minute)
stopped = []
start = time.time()


def run(case):
    if stopped or (a.minutes and time.time() - start > a.minutes * 60):
        return
    try:
        d, trace = checklist(case) if a.method == "checklist" else (investigate if a.method == "agent" else one_answer)(case, model)
    except DailyLimit:
        stopped.append("daily limit")
        return
    except (RuntimeError, OSError) as e:  # a lost connection skips the case; the next run picks it up
        print(case.id, e)
        return
    row = {"case": case.id, "model": getattr(model, "model", "none"), "decision": asdict(d), "trace": trace}
    saved[case.id] = row
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


with ThreadPoolExecutor(a.workers) as pool:
    list(pool.map(run, todo))
print(json.dumps(summary({k: v["decision"] for k, v in saved.items()}), indent=1))
print("Outcomes:", dict(Counter(v["decision"]["outcome"] for v in saved.values())))
if model:
    print(f"Calls {model.calls}, tokens in {model.tokens_in:,}, tokens out {model.tokens_out:,}")
if stopped:
    print("Stopped: the free daily limit is used up. Run the same command again after it resets.")
