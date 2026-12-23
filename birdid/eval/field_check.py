"""Offline paired diagnostic. Copy this and field_cases.json into the baseline too."""
import json
from pathlib import Path
from collections import Counter
from argparse import ArgumentParser

from birdid.dialogue import Engine
from birdid.eval.evaluate import play, summarize
from birdid.extraction import rules
from birdid.knowledge import load_species


def main():
    parser = ArgumentParser()
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    birds = load_species()
    by_name = {b.name_cn: b for b in birds}
    engine = Engine(birds, rules, rerank=False)
    report = {}
    for name, season in [('testset', None), ('testset', '冬'), ('month_cases', None), ('field_cases', None), ('paraphrases', None)]:
        cases = json.loads(Path(__file__).with_name(name + '.json').read_text(encoding='utf8'))
        if name in ('field_cases', 'paraphrases'):
            cases = [dict(expected=n, desc=t) for n, t in cases]
        rows = [play(engine, c, by_name[c['expected']], season, diagnostics=True) for c in cases]
        key = name + (season or '')
        stats = summarize(rows, 'actual')
        ends = [r['turns'][-1] for r in rows]
        misses = Counter(t['candidates'][0]['name'] if t['candidates'] else '无候选'
                         for t in ends if t['rank'] != 1)
        report[key] = dict(stats=stats, wrong_leaders=misses, rows=rows)
        print(key, stats['first']['top1'], *(stats['actual'][k] for k in
              ('top1', 'top3', 'recall15', 'identified', 'wrong', 'avg_turns')))
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
