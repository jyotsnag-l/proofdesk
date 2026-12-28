"""ProofDesk agent: complaint -> checks -> report.

Usage: python scripts/agent.py "My order isn't going through"
"""
import json, os, pathlib, sys, time

import httpx

import checks

ROOT = pathlib.Path(__file__).resolve().parent.parent
AVAILABLE = {
    "expired_login": checks.check_login,
    "db_down": checks.check_database,
    "wrong_payment_url": checks.check_payment_url,
    "slow_payment": checks.check_slow_payment,
}


def setting(name, default=None):
    """Read from the environment, or from the .env file."""
    env_file = ROOT / ".env"
    if name not in os.environ and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name:
                return value.strip().strip("\"'")
    return os.getenv(name, default)


def ask_gemini(prompt):
    """Send a prompt, get JSON back. Retries if Google is busy."""
    key = setting("GEMINI_API_KEY")
    if not key:
        sys.exit("Add GEMINI_API_KEY to the .env file first.")
    model = setting("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}}
    for attempt in range(3):
        response = httpx.post(url, json=body, timeout=60,
                              headers={"x-goog-api-key": key})
        if response.status_code not in (429, 503) or attempt == 2:
            break
        time.sleep(20)
    if response.status_code != 200:
        sys.exit(f"Gemini error {response.status_code}: {response.text[:500]}")
    parts = response.json()["candidates"][0]["content"]["parts"]
    return json.loads("".join(p.get("text", "") for p in parts))


def investigate(complaint):
    order = checks.last_order()
    if order is None:
        sys.exit("No order found in the logs. Run scripts/faults.py first.")

    plan = ask_gemini(
        f"A customer of an online shop says: {complaint!r}\n"
        f"Which of these causes are worth checking? {list(AVAILABLE)}\n"
        'Reply as JSON: {"checks": ["name", ...]}')
    chosen = [n for n in AVAILABLE if n in plan.get("checks", [])] or list(AVAILABLE)

    results = []
    for name in chosen:
        cause, verdict, evidence = AVAILABLE[name](order)
        results.append({"cause": cause, "verdict": verdict, "evidence": evidence})

    # Code decides the root cause, not the model.
    confirmed = [r["cause"] for r in results if r["verdict"] == "confirmed"]

    text = ask_gemini(
        "You are a support engineer. Use only these check results.\n"
        f"Complaint: {complaint!r}\nResults: {json.dumps(results)}\n"
        f"Confirmed causes: {confirmed}\n"
        "If none are confirmed, say the cause is unknown and write an escalation "
        "note for engineering. Do not guess.\n"
        'Reply as JSON with string fields: "explanation", "suggested_fix", '
        '"customer_reply", "escalation_note" (empty if a cause is confirmed).')
    return {"complaint": complaint, "root_cause": confirmed or ["unknown"],
            "checks": results, **text}


def main():
    if len(sys.argv) != 2:
        sys.exit('Usage: python scripts/agent.py "the complaint"')
    report = investigate(sys.argv[1])
    print(json.dumps(report, indent=2))
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    path = folder / time.strftime("%Y%m%d-%H%M%S.json")
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved to {path}")


if __name__ == "__main__":
    main()
