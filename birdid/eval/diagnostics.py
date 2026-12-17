"""Observable outcomes only. A rank miss does not identify its root cause."""
from collections import Counter


def rank_group(turn):
    if not turn["candidates"]:
        return "no_candidates_shown"
    if turn["rank"] == 1:
        return "rank_1"
    if turn["rank"] is not None:
        return "rank_2_3" if turn["rank"] <= 3 else "rank_4_5"
    return "shortlisted_not_shown" if turn["recall15"] else "missed_shortlist"


def _group(rows):
    ends = [row["turns"][-1] for row in rows]
    if any(t["phase"] == "followup" for t in ends):
        raise ValueError("需要完整的对话，不能用首次命中代替实际停止")
    return {
        "count": len(rows),
        "final_ranks": dict(Counter(rank_group(t) for t in ends)),
        "stop_reasons": dict(Counter(t["reason"] for t in ends)),
        "questions": dict(Counter(t["question_dim"] for row in rows
                                  for t in row["turns"] if t["question_dim"])),
        "wrong_identifications": [
            {"expected": row["expected"], "desc": row["desc"],
             "predicted": end["candidates"][0]["name"], "score": end["score"]}
            for row, end in zip(rows, ends)
            if end["phase"] == "identified" and end["rank"] != 1
        ],
    }


def diagnose(rows):
    # Only for the bundled testset.json: original cases precede the added examples.
    groups = {"all": _group(rows), "original": _group(rows[:30])}
    if len(rows) > 30:
        groups["extension"] = _group(rows[30:])
    return groups
