"""Run every fault several times: agent vs AI with only raw logs.

Usage: python scripts/score.py 3
"""
import csv, sys, time

import agents, checks, faults

COMPLAINT = "My order isn't going through"
CAUSES = [n for n in faults.FAULTS if n not in ("off", "missing_table")]


def ai_alone():
    logs = checks.compose("logs", "--no-log-prefix", "--tail", "30", "shop").stdout
    reply = agents.ask_gemini(
        f"Complaint: {COMPLAINT!r}\nShop logs:\n{logs}\n"
        f"Pick the cause of the latest failure from {CAUSES + ['unknown']}.\n"
        'Reply as JSON: {"cause": "name"}')
    return str(reply.get("cause", "unknown"))


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    path = agents.ROOT / "results.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["run", "fault", "expected", "method", "answer", "correct", "seconds"])
        for run in range(1, runs + 1):
            for fault in faults.FAULTS:
                if fault == "off":
                    continue
                faults.apply(fault)
                expected = fault if fault in CAUSES else "unknown"
                for method in ("agent", "ai_alone"):
                    start = time.time()
                    if method == "agent":
                        answer = "+".join(agents.investigate(COMPLAINT)["root_cause"])
                    else:
                        answer = ai_alone()
                    out.writerow([run, fault, expected, method, answer,
                                  int(answer == expected), round(time.time() - start, 1)])
                    f.flush()
                    print(f"  {method}: {answer}")
                time.sleep(10)  # stay under the free-tier rate limit
    faults.apply("off")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
