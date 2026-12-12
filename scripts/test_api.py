def main():
    import sys

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from fastapi.testclient import TestClient
    from birdid.api.main import app

    c = TestClient(app)

    print("health:", c.get("/health").json())

    r = c.post("/session/new").json()
    sid = r["session_id"]
    print("session:", sid)

    resp = c.post("/chat", json={"session_id": sid, "message": "看到一只黑白相间的鸟"}).json()
    print("phase:", resp["phase"])
    for cand in resp["candidates"][:3]:
        print(f"  {cand['name_cn']} {cand['probability']:.0%}  | {cand['reasons'][:1]}")
    print("question:", resp.get("question"))

    resp2 = c.post("/chat", json={"session_id": sid, "message": "在树上，长尾巴，叫声很大"}).json()
    print("phase2:", resp2["phase"])
    for cand in resp2["candidates"][:3]:
        print(f"  {cand['name_cn']} {cand['probability']:.0%}")

    detail = c.get(f"/session/{sid}").json()
    print("session turn:", detail["turn"], "history len:", len(detail["history"]))


if __name__ == "__main__":
    main()
