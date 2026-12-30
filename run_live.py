"""Run the desk for real: Gemini makes the calls, YOU are the human at every checkpoint.

python run_live.py            # runs all LIVE_TICKETS, saves paused tickets in desk.db
python run_live.py T3         # runs or resumes one ticket
The results table is printed at the end and saved to results.csv.
"""
import sys
import time

import pandas as pd
from langgraph.checkpoint.sqlite import SqliteSaver

import desk
from live_llm import get_llm


def ask_human(p):
    print("\n" + "-" * 70)
    print(f"[{p['ticket_id']}] HUMAN CHECKPOINT: {p['kind']}")
    for k, v in p.items():
        if k not in ("kind", "ticket_id", "options"):
            print(f"  {k}: {v}")
    kind = p["kind"]
    if kind == "triage":
        if input("  accept the labels? [y/n] ").strip().lower() == "y":
            return {"action": "accept"}
        return {"action": "correct", "category": input("  category: ").strip(),
                "urgency": input("  urgency: ").strip(), "sentiment": input("  sentiment: ").strip()}
    if kind == "missing_order":
        oid = input("  order id (blank to skip): ").strip()
        return {"action": "provide", "order_id": oid} if oid else {"action": "skip"}
    if kind == "refund_approval":
        a = input("  approve / partial / deny: ").strip().lower()
        if a == "partial":
            return {"action": "partial", "amount": float(input("  amount: "))}
        if a == "deny":
            return {"action": "deny", "reason": input("  reason: ")}
        return {"action": "approve"}
    if kind == "senior_reply":
        return {"reply": input("  your reply as senior agent: ")}
    a = input("  approve / edit / reject: ").strip().lower()
    if a == "edit":
        return {"action": "edit", "text": input("  new text: ")}
    if a == "reject":
        return {"action": "reject", "feedback": input("  feedback for the writer: ")}
    return {"action": "approve"}


def run(d, tid, msg):
    if d.get_state(desk.config_for(tid)).values:
        print(f"\n{tid} already started, resuming.")
    else:
        desk.start(d, tid, msg)
    while (p := desk.pending(d, tid)) is not None:
        desk.resume(d, tid, ask_human(p))
    v = d.get_state(desk.config_for(tid)).values
    print(f"\n{tid}: {v.get('status')}  |  {' -> '.join(x.split(':')[0] for x in v['log'])}")
    if v.get("final_reply"):
        print("  REPLY:", v["final_reply"][:300])
    return v


def main():
    only = sys.argv[1:] or None
    rows = []
    with SqliteSaver.from_conn_string("desk.db") as saver:
        d = desk.build_desk(get_llm(), saver)
        for tid, msg in desk.LIVE_TICKETS:
            if only and tid not in only:
                continue
            v = run(d, tid, msg)
            rows.append({"ticket": tid, "status": v.get("status"), "category": v.get("category"),
                         "refund": v.get("refund_decision"), "paid": v.get("refund_paid"),
                         "attempts": v.get("attempts"), "llm_calls": v.get("llm_calls"),
                         "human_actions": ", ".join(v.get("human_actions", []))})
            time.sleep(2)   # stay under the free-tier rate limit
    df = pd.DataFrame(rows)
    print("\n", df.to_string(index=False))
    df.to_csv("results.csv", index=False)
    print("\nRefund ledger this run:", desk.REFUND_LEDGER)


if __name__ == "__main__":
    main()
