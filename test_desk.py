"""Graded tests for Assignment 8. DO NOT EDIT.

They run offline with FakeLLM. Each test builds a fresh desk and clears the
refund ledger, so tests never affect each other.
"""
import json

import pytest
from langgraph.checkpoint.memory import InMemorySaver

import desk
from fake_llm import FakeLLM


@pytest.fixture(autouse=True)
def clean_ledger():
    desk.REFUND_LEDGER.clear()
    yield
    desk.REFUND_LEDGER.clear()


def make(scores=(9,)):
    llm = FakeLLM(review_scores=scores)
    return desk.build_desk(llm, InMemorySaver()), llm


def values(d, tid):
    return d.get_state(desk.config_for(tid)).values


# ---------------------------------------------------------------- Part A: tools
def test_lookup_order_known_and_unknown():
    assert desk.lookup_order("QC-1001")["item"] == "Bluetooth headphones"
    assert desk.lookup_order(" qc-1001 ")["total"] == 3200
    assert desk.lookup_order("QC-9999") is None
    assert desk.lookup_order(None) is None


def test_refund_policy_rules():
    orders = desk.load_orders()
    ok = desk.check_refund_policy(orders["QC-1001"], None)
    assert ok["allowed"] and not ok["needs_supervisor"] and ok["amount"] == 3200
    big = desk.check_refund_policy(orders["QC-1002"], 18500)
    assert big["allowed"] and big["needs_supervisor"]
    assert not desk.check_refund_policy(orders["QC-1003"], None)["allowed"]       # past 30 days
    assert not desk.check_refund_policy(orders["QC-1004"], None)["allowed"]       # not delivered
    assert not desk.check_refund_policy(orders["QC-1001"], 99999)["allowed"]      # more than total


def test_issue_refund_pays_once():
    ledger = {}
    first = desk.issue_refund("QC-1001", 3200, ledger)
    second = desk.issue_refund("QC-1001", 3200, ledger)
    assert first == second and len(ledger) == 1


def test_state_keeps_every_step_and_every_human_action():
    d, _ = make()
    desk.start(d, "T5", "Something is wrong, not sure what to do.")
    desk.resume(d, "T5", {"action": "correct", "category": "delivery"})
    desk.resume(d, "T5", {"action": "skip"})
    desk.resume(d, "T5", {"action": "approve"})
    v = values(d, "T5")
    steps = [line.split(":")[0] for line in v["log"]]
    assert steps == ["spam_check", "classify", "triage_review", "find_order", "ask_order_id",
                     "draft_reply", "review", "final_approval", "send_reply"]
    assert v["human_actions"] == ["triage:correct", "order:skip", "final:approve"]
    assert v["llm_calls"] == 3


# ---------------------------------------------------------------- Part B: classify and triage
def test_spam_closes_without_llm():
    d, llm = make()
    desk.start(d, "S1", "You won a FREE iPhone, click here!")
    v = values(d, "S1")
    assert v["status"] == "auto_closed" and llm.calls == 0 and desk.pending(d, "S1") is None


def test_low_confidence_pauses_for_triage_and_correction_changes_route():
    d, _ = make()
    desk.start(d, "T5", "Something is wrong, not sure what to do.")
    p = desk.pending(d, "T5")
    assert p["kind"] == "triage" and p["proposed"]["category"] == "general"
    desk.resume(d, "T5", {"action": "correct", "category": "delivery"})
    assert desk.pending(d, "T5")["kind"] == "missing_order"      # delivery needs an order


def test_triage_ignores_invalid_labels():
    d, _ = make()
    desk.start(d, "T5", "Something is wrong, not sure what to do.")
    desk.resume(d, "T5", {"action": "correct", "category": "approve", "urgency": "low"})
    v = values(d, "T5")
    assert v["category"] == "general" and v["urgency"] == "low"


def test_angry_urgent_goes_to_senior_with_no_draft():
    d, llm = make()
    desk.start(d, "T6", "Worst service ever. I want my money back NOW.")
    assert desk.pending(d, "T6")["kind"] == "senior_reply"
    desk.resume(d, "T6", {"reply": "This is Sara, senior agent. I am on it."})
    v = values(d, "T6")
    assert v["status"] == "escalated" and v["final_reply"].startswith("This is Sara")
    assert llm.calls == 1 and "draft" not in v


# ---------------------------------------------------------------- Part C: missing order
def test_missing_order_asks_then_continues():
    d, _ = make()
    desk.start(d, "T4", "My package never arrived, please check.")
    assert desk.pending(d, "T4")["kind"] == "missing_order"
    desk.resume(d, "T4", {"action": "provide", "order_id": "QC-1004"})
    assert desk.pending(d, "T4")["kind"] == "final_approval"
    assert values(d, "T4")["order"]["item"] == "Smart watch"


def test_missing_order_skip_still_drafts():
    d, _ = make()
    desk.start(d, "T4", "My package never arrived, please check.")
    desk.resume(d, "T4", {"action": "skip"})
    assert desk.pending(d, "T4")["kind"] == "final_approval"


def test_wrong_order_id_twice_does_not_loop_forever():
    d, _ = make()
    desk.start(d, "T4", "My package never arrived, please check.")
    desk.resume(d, "T4", {"action": "provide", "order_id": "QC-0000"})
    assert desk.pending(d, "T4")["kind"] == "missing_order"
    desk.resume(d, "T4", {"action": "provide", "order_id": "QC-0001"})
    assert desk.pending(d, "T4")["kind"] == "final_approval"


# ---------------------------------------------------------------- Part D: refunds
def test_small_refund_is_paid_without_supervisor():
    d, _ = make()
    desk.start(d, "T2", "Please refund my order QC-1001, the headphones stopped working.")
    assert desk.pending(d, "T2")["kind"] == "final_approval"
    assert desk.REFUND_LEDGER["QC-1001"]["amount"] == 3200


def test_big_refund_waits_for_supervisor_and_pays_nothing_before():
    d, _ = make()
    desk.start(d, "T3", "I want a refund of Rs 18,500 for QC-1002, the air fryer arrived broken!")
    p = desk.pending(d, "T3")
    assert p["kind"] == "refund_approval" and p["amount"] == 18500
    assert desk.REFUND_LEDGER == {}                       # nothing paid while waiting
    desk.resume(d, "T3", {"action": "approve"})
    assert desk.REFUND_LEDGER["QC-1002"]["amount"] == 18500
    fp = desk.pending(d, "T3")
    assert fp["kind"] == "final_approval" and fp["refund"]["ref"] == desk.REFUND_LEDGER["QC-1002"]["ref"]


def test_partial_and_denied_refunds():
    d, _ = make()
    desk.start(d, "P1", "I want a refund of Rs 18,500 for QC-1002, the air fryer arrived broken!")
    desk.resume(d, "P1", {"action": "partial", "amount": 9000})
    assert desk.REFUND_LEDGER["QC-1002"]["amount"] == 9000
    desk.start(d, "D1", "Refund QC-1005 please, Rs 26000.")
    assert desk.pending(d, "D1")["kind"] == "refund_approval"
    desk.resume(d, "D1", {"action": "deny", "reason": "item was used"})
    assert "QC-1005" not in desk.REFUND_LEDGER
    assert values(d, "D1")["refund_decision"] == "denied_by_supervisor"


def test_policy_denial_skips_supervisor():
    d, _ = make()
    desk.start(d, "T7", "Refund QC-1003 please.")
    assert desk.pending(d, "T7")["kind"] == "final_approval"
    v = values(d, "T7")
    assert v["refund_decision"] == "denied_by_policy" and desk.REFUND_LEDGER == {}


# ---------------------------------------------------------------- Part E: review loop and final approval
def test_review_loop_stops_on_quality():
    d, llm = make(scores=(5, 9))
    desk.start(d, "R1", "Hi, how do I change the email on my account?")
    v = values(d, "R1")
    assert v["attempts"] == 2 and desk.pending(d, "R1")["kind"] == "final_approval"


def test_review_loop_stops_on_budget():
    d, llm = make(scores=(5,))
    desk.start(d, "R2", "Hi, how do I change the email on my account?")
    v = values(d, "R2")
    assert v["attempts"] == desk.MAX_ATTEMPTS and desk.pending(d, "R2")["kind"] == "final_approval"


def test_final_approve_and_edit():
    d, _ = make()
    desk.start(d, "A1", "Hi, how do I change the email on my account?")
    draft = desk.pending(d, "A1")["draft"]
    desk.resume(d, "A1", {"action": "approve"})
    assert values(d, "A1")["status"] == "sent" and values(d, "A1")["final_reply"] == draft
    desk.start(d, "E1", "Hi, how do I change the email on my account?")
    desk.resume(d, "E1", {"action": "edit", "text": "Go to Settings, then Email."})
    assert values(d, "E1")["final_reply"] == "Go to Settings, then Email."


def test_reject_rewrites_once_then_closes():
    d, _ = make()
    desk.start(d, "J1", "Hi, how do I change the email on my account?")
    desk.resume(d, "J1", {"action": "reject", "feedback": "Give the exact menu path."})
    p = desk.pending(d, "J1")
    assert p["kind"] == "final_approval" and "Give the exact menu path." in p["draft"]
    desk.resume(d, "J1", {"action": "reject", "feedback": "Still not right."})
    v = values(d, "J1")
    assert v["status"] == "rejected" and desk.pending(d, "J1") is None


# ---------------------------------------------------------------- Part F: threads, persistence, payloads
def test_threads_are_separate():
    d, _ = make()
    desk.start(d, "X1", "Hi, how do I change the email on my account?")
    desk.start(d, "X2", "Hi, how do I change the email on my account?")
    desk.resume(d, "X1", {"action": "approve"})
    assert values(d, "X1")["status"] == "sent"
    assert desk.pending(d, "X2")["kind"] == "final_approval"


def test_paused_ticket_survives_restart(tmp_path):
    from langgraph.checkpoint.sqlite import SqliteSaver
    db = str(tmp_path / "desk.db")
    with SqliteSaver.from_conn_string(db) as saver:
        d1 = desk.build_desk(FakeLLM(), saver)
        desk.start(d1, "Z1", "I want a refund of Rs 18,500 for QC-1002, the air fryer arrived broken!")
        assert desk.pending(d1, "Z1")["kind"] == "refund_approval"
    with SqliteSaver.from_conn_string(db) as saver:       # a brand-new desk, as after a restart
        d2 = desk.build_desk(FakeLLM(), saver)
        assert desk.pending(d2, "Z1")["kind"] == "refund_approval"
        desk.resume(d2, "Z1", {"action": "approve"})
        assert desk.pending(d2, "Z1")["kind"] == "final_approval"


def test_every_payload_is_json_and_has_kind():
    d, _ = make()
    tickets = dict(desk.LIVE_TICKETS)
    answers = {"triage": {"action": "accept"}, "missing_order": {"action": "skip"},
               "refund_approval": {"action": "approve"}, "senior_reply": {"reply": "ok"},
               "final_approval": {"action": "approve"}}
    seen = set()
    for tid, msg in tickets.items():
        desk.start(d, tid, msg)
        for _ in range(8):
            p = desk.pending(d, tid)
            if p is None:
                break
            json.dumps(p)
            assert p["ticket_id"] == tid
            seen.add(p["kind"])
            desk.resume(d, tid, answers[p["kind"]])
        assert desk.pending(d, tid) is None
    assert seen == set(answers)                            # all five checkpoints were reached
