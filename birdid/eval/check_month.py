"""Copy this file and month_cases.json into an older checkout for paired evaluation."""
import json
from pathlib import Path

from birdid.dialogue import Engine
from birdid.eval.evaluate import play, summarize
from birdid.extraction import rules
from birdid.knowledge import load_species


if __name__ == "__main__":
    birds = load_species()
    by_name = {b.name_cn: b for b in birds}
    engine = Engine(birds, rules, rerank=False)
    cases = json.loads(Path(__file__).with_name("month_cases.json").read_text(encoding="utf8"))
    rows = [play(engine, case, by_name[case["expected"]], None, diagnostics=True) for case in cases]
    print(summarize(rows, "actual"))
    for row in rows:
        end = row["turns"][-1]
        print(row["expected"], end["rank"], end["phase"], end["candidates"][0]["name"])
