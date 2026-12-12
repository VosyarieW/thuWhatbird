import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from birdid.knowledge import load_species
from birdid.extraction.llm_extractor import LLMExtractor
from birdid.dialogue import Engine


def main():
    sp = load_species()
    eng = Engine(sp, extractor=LLMExtractor())

    def show(t):
        r = eng.respond(t)
        eng.state.record_turn(t, "")
        print("Q:", t)
        for c in r.candidates[:3]:
            reasons = "；".join(c.reasons)
            print(f"   {c.species.name_cn} {c.probability:.0%}  | {c.species.residency} | {reasons}")
        print("   ->", r.phase, r.question or "")

    show("看到一只黑白相间的鸟")
    show("在树上，长尾巴，很大声叫")
    show("比鸽子大，黑白分明")


if __name__ == "__main__":
    main()
