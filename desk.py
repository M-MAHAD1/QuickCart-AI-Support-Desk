
"""QuickCart Support Desk v2: a LangGraph workflow with five human checkpoints.

Assignment 8 starter. Fill in every TODO (1 to 15). Read the sheet first.
Everything marked (given) is finished: do not change it.
"""
import json
import operator
import re
from datetime import date
from pathlib import Path
from typing import Annotated, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Settings (given)
# ---------------------------------------------------------------------------
QUALITY_BAR = 8          # review score needed to stop rewriting
MAX_ATTEMPTS = 3         # drafts per review loop
MAX_REWRITES = 1         # times a human may send a reply back for a rewrite
CONFIDENCE_FLOOR = 0.7   # below this, a human checks the classification
SUPERVISOR_LIMIT = 5000  # refunds above this (PKR) need a supervisor
REFUND_WINDOW_DAYS = 30
TODAY = date(2026, 12, 21)
SPAM_WORDS = ["click here", "you won", "free iphone", "lottery", "crypto giveaway"]
ORDER_CATEGORIES = {"refund", "billing", "delivery"}
ORDERS_FILE = Path(__file__).with_name("orders.json")


# ---------------------------------------------------------------------------
# Schemas and prompts (given)
# ---------------------------------------------------------------------------
class TicketClassification(BaseModel):
    category: Literal["billing", "technical", "delivery", "refund", "general"]
    urgency: Literal["low", "medium", "high"]
    sentiment: Literal["calm", "frustrated", "angry"]
    order_id: Optional[str] = Field(None, description="Order id like QC-1234, if the customer gave one")
    refund_amount: Optional[float] = Field(None, description="Refund amount in PKR, if the customer named one")
    confidence: float = Field(description="How sure you are of the category, 0 to 1")


class ReplyReview(BaseModel):
    score: int = Field(description="Quality of the reply, 1 to 10")
    feedback: str


def classify_prompt(message):
    return ("Classify this QuickCart support ticket. Extract the order id and refund amount if present, "
            "and say how confident you are in the category.\n<ticket>" + message + "</ticket>")


def draft_prompt(state):
    facts = ticket_facts(state)
    text = ("You are a polite QuickCart support agent. Write a short reply to the customer. "
            "Use only the facts given; never promise anything else.\n"
            f"<ticket>{state['message']}</ticket>\n<facts>{facts}</facts>")
    if state.get("feedback"):
        text += f"\n<feedback>{state['feedback']}</feedback>"
    return text


def review_prompt(state):
    return ("Score this support reply from 1 to 10 for accuracy, tone and use of the facts.\n"
            f"<ticket>{state['message']}</ticket>\n<facts>{ticket_facts(state)}</facts>\n"
            f"<reply>{state['draft']}</reply>")


def ticket_facts(state):
    """The facts the writer may use, built from state (given)."""
    parts = [f"Category: {state.get('category')}."]
    order = state.get("order")
    if order:
        parts.append(f"Order {state['order_id']}: {order['item']}, status {order['status']}.")
    decision = state.get("refund_decision")
    if decision == "paid":
        parts.append(f"Refund of Rs {state['refund_paid']:.0f} issued, reference {state['refund_ref']}.")
    elif decision:
        parts.append(f"Refund not issued: {state.get('refund_reason')}.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
class Ticket(TypedDict, total=False):
    ticket_id: str
    message: str
    category: str
    urgency: str
    sentiment: str
    confidence: float
    order_id: Optional[str]
    order: Optional[dict]
    order_asks: int
    order_skipped: bool
    refund_amount: Optional[float]
    refund_decision: Optional[str]   # paid | denied_by_policy | denied_by_supervisor
    refund_reason: str
    refund_paid: float
    refund_ref: str
    needs_supervisor: bool
    draft: str
    score: int
    attempts: int
    feedback: str
    rewrites: int
    final_reply: str
    status: str
    # TODO 1: add three fields that ADD UP across nodes instead of being replaced:
    #   log (a list of strings), human_actions (a list of strings), llm_calls (an int).
    #   Hint: Annotated[..., operator.add], as in the class activity.
    log: Annotated[list[str], operator.add]
    human_actions: Annotated[list[str], operator.add]
    llm_calls: Annotated[int, operator.add]


# ---------------------------------------------------------------------------
# Part A: plain-Python tools
# ---------------------------------------------------------------------------
REFUND_LEDGER = {}   # order_id -> {"amount", "ref"}. Stands in for the payment system.


def load_orders(path=ORDERS_FILE):
    return json.loads(Path(path).read_text())


def lookup_order(order_id, orders=None):
    """Return the order dict, or None if the id is missing or unknown."""
    # TODO 2: Return the order dict for order_id (strip spaces, upper-case it), or None if it is missing or unknown.
    if not order_id:
        return None

    order_id = str(order_id).strip().upper()

    if not order_id:
        return None

    if orders is None:
        orders = load_orders()

    if isinstance(orders, dict):
        if order_id in orders and isinstance(orders[order_id], dict):
            return orders[order_id]

        records = orders.get("orders", [])
        if isinstance(records, list):
            for order in records:
                if isinstance(order, dict):
                    current_id = str(order.get("order_id", order.get("id", ""))).strip().upper()
                    if current_id == order_id:
                        return order

        for key, value in orders.items():
            if isinstance(value, dict):
                current_id = str(value.get("order_id", value.get("id", key))).strip().upper()
                if current_id == order_id:
                    return value

    elif isinstance(orders, list):
        for order in orders:
            if isinstance(order, dict):
                current_id = str(order.get("order_id", order.get("id", ""))).strip().upper()
                if current_id == order_id:
                    return order

    return None


def check_refund_policy(order, amount, today=TODAY):
    """Decide a refund by QuickCart's rules. Returns allowed, needs_supervisor, amount, reason."""
    # TODO 3: Apply the four refund rules in the sheet. Return {"allowed", "needs_supervisor", "amount", "reason"}.
    result = {
        "allowed": False,
        "needs_supervisor": False,
        "amount": 0,
        "reason": ""
    }

    if not order:
        result["reason"] = "order not found"
        return result

    if str(order.get("status", "")).strip().lower() != "delivered":
        result["reason"] = "not delivered yet"
        return result

    try:
        delivered_on = date.fromisoformat(str(order["delivered_on"]))
        days_since_delivery = (today - delivered_on).days
    except (KeyError, ValueError, TypeError):
        result["reason"] = "invalid delivery date"
        return result

    if days_since_delivery < 0 or days_since_delivery > REFUND_WINDOW_DAYS:
        result["reason"] = "outside refund window"
        return result

    try:
        total = float(order["total"])
        refund_amount = total if amount is None else float(amount)
    except (KeyError, ValueError, TypeError):
        result["reason"] = "invalid amount"
        return result

    if refund_amount <= 0 or refund_amount > total:
        result["reason"] = "invalid amount"
        result["amount"] = refund_amount
        return result

    result["allowed"] = True
    result["amount"] = refund_amount
    result["needs_supervisor"] = refund_amount > SUPERVISOR_LIMIT
    result["reason"] = "within policy"

    return result


def issue_refund(order_id, amount, ledger=None):
    """Pay a refund once. A second call for the same order returns the first payment."""
    # TODO 4: Record a payment in ledger and return {"amount", "ref"}. A second call for the same order must return the first record and pay nothing new.
    if ledger is None:
        ledger = REFUND_LEDGER

    normalized_id = str(order_id).strip().upper()

    if normalized_id in ledger:
        return ledger[normalized_id]

    record = {
        "amount": float(amount),
        "ref": f"REF-{normalized_id}-{len(ledger) + 1:04d}"
    }

    ledger[normalized_id] = record

    return record


# ---------------------------------------------------------------------------
# Part B to E: nodes
# ---------------------------------------------------------------------------
def make_nodes(llm):
    classifier = llm.with_structured_output(TicketClassification)
    reviewer = llm.with_structured_output(ReplyReview)

    def spam_check(state):
        text = state["message"].strip().lower()
        if not text or any(w in text for w in SPAM_WORDS):
            return {"status": "auto_closed", "log": ["spam_check: closed"]}
        return {"log": ["spam_check: looks real"]}

    def classify(state):
        # TODO 5: Call classifier with classify_prompt(...). Return every field of the result, plus a log line and llm_calls=1.
        result = classifier.invoke(classify_prompt(state["message"]))

        if isinstance(result, dict):
            data = result
        else:
            data = result.model_dump()

        return {
            "category": data["category"],
            "urgency": data["urgency"],
            "sentiment": data["sentiment"],
            "order_id": data.get("order_id"),
            "refund_amount": data.get("refund_amount"),
            "confidence": data["confidence"],
            "log": [f"classify: {data['category']}"],
            "llm_calls": 1
        }

    # HITL 1
    def triage_review(state):
        # TODO 6: interrupt() with a "triage" payload, then accept or apply the human's corrected labels. Ignore labels that are not allowed.
        proposed = {
            "category": state["category"],
            "urgency": state["urgency"],
            "sentiment": state["sentiment"]
        }

        decision = interrupt({
            "kind": "triage",
            "ticket_id": state["ticket_id"],
            "message": state["message"],
            "proposed": proposed,
            "confidence": state["confidence"]
        })

        if decision.get("action") == "correct":
            category = decision.get("category", state["category"])
            urgency = decision.get("urgency", state["urgency"])
            sentiment = decision.get("sentiment", state["sentiment"])

            allowed_category = TicketClassification.model_fields["category"].annotation.__args__
            allowed_urgency = TicketClassification.model_fields["urgency"].annotation.__args__
            allowed_sentiment = TicketClassification.model_fields["sentiment"].annotation.__args__

            if category not in allowed_category:
                category = state["category"]

            if urgency not in allowed_urgency:
                urgency = state["urgency"]

            if sentiment not in allowed_sentiment:
                sentiment = state["sentiment"]

            return {
                "category": category,
                "urgency": urgency,
                "sentiment": sentiment,
                "confidence": 1.0,
                "human_actions": ["triage:correct"],
                "log": ["triage_review: corrected"]
            }

        return {
            "confidence": 1.0,
            "human_actions": ["triage:accept"],
            "log": ["triage_review: accepted"]
        }

    def find_order(state):
        # TODO 8: Look the order up with lookup_order and store it (or None) in "order".
        order = lookup_order(state.get("order_id"))

        if order:
            return {
                "order": order,
                "log": [f"find_order: {state['order_id']} found"]
            }

        return {
            "order": None,
            "log": [f"find_order: {state.get('order_id')} not found"]
        }

    # HITL 2
    def ask_order_id(state):
        # TODO 8: interrupt() with a "missing_order" payload. The human gives {"action":"provide","order_id":...} or {"action":"skip"}. Count the asks.
        asks = state.get("order_asks", 0) + 1

        decision = interrupt({
            "kind": "missing_order",
            "ticket_id": state["ticket_id"],
            "message": state["message"],
            "tried": asks
        })

        if decision.get("action") == "provide":
            provided_id = str(decision.get("order_id", "")).strip().upper()

            return {
                "order_id": provided_id,
                "order_asks": asks,
                "order_skipped": False,
                "human_actions": ["missing_order:provide"],
                "log": [f"ask_order_id: provided {provided_id}"]
            }

        return {
    "order_asks": asks,
    "order_skipped": True,
    "human_actions": ["order:skip"],
    "log": ["ask_order_id: skipped"]
}

    def refund_check(state):
        # TODO 10: Run check_refund_policy on the order. Record a policy denial, or the allowed amount and whether a supervisor is needed.
        result = check_refund_policy(
            state.get("order"),
            state.get("refund_amount")
        )

        if not result["allowed"]:
            return {
                "refund_decision": "denied_by_policy",
                "refund_reason": result["reason"],
                "needs_supervisor": False,
                "log": [f"refund_check: denied - {result['reason']}"]
            }

        return {
            "refund_amount": result["amount"],
            "needs_supervisor": result["needs_supervisor"],
            "log": [f"refund_check: allowed Rs {result['amount']:.0f}"]
        }

    # HITL 3
    def supervisor_approval(state):
        # TODO 10: interrupt() with a "refund_approval" payload. Handle approve, partial (with an amount) and deny. Do NOT pay here.
        decision = interrupt({
            "kind": "refund_approval",
            "ticket_id": state["ticket_id"],
            "order_id": state["order_id"],
            "order_total": state["order"]["total"],
            "amount": state["refund_amount"]
        })

        action = decision.get("action")

        if action == "approve":
            return {
                "human_actions": ["refund_approval:approve"],
                "log": ["supervisor_approval: approved"]
            }

        if action == "partial":
            try:
                partial_amount = float(decision.get("amount", 0))
            except (ValueError, TypeError):
                partial_amount = 0

            if 0 < partial_amount <= state["refund_amount"]:
                return {
                    "refund_amount": partial_amount,
                    "human_actions": ["refund_approval:partial"],
                    "log": [f"supervisor_approval: partial Rs {partial_amount:.0f}"]
                }

            return {
                "refund_decision": "denied_by_supervisor",
                "refund_reason": "invalid partial amount",
                "human_actions": ["refund_approval:deny"],
                "log": ["supervisor_approval: invalid partial amount"]
            }

        return {
            "refund_decision": "denied_by_supervisor",
            "refund_reason": decision.get("reason", "denied by supervisor"),
            "human_actions": ["refund_approval:deny"],
            "log": ["supervisor_approval: denied"]
        }

    def pay_refund(state):
        # TODO 10: Pay with issue_refund and record refund_decision="paid", refund_paid and refund_ref.
        payment = issue_refund(
            state["order_id"],
            state["refund_amount"]
        )

        return {
            "refund_decision": "paid",
            "refund_paid": payment["amount"],
            "refund_ref": payment["ref"],
            "log": [f"pay_refund: paid Rs {payment['amount']:.0f}"]
        }

    # HITL 4
    def senior_handoff(state):
        # TODO 12: interrupt() with a "senior_reply" payload. The senior's text becomes final_reply and status becomes "escalated".
        decision = interrupt({
            "kind": "senior_reply",
            "ticket_id": state["ticket_id"],
            "message": state["message"],
            "why": "High urgency and angry sentiment"
        })

        reply = decision.get("reply", "")

        return {
            "final_reply": reply,
            "status": "escalated",
            "human_actions": ["senior_reply:provided"],
            "log": ["senior_handoff: escalated"]
        }

    def draft_reply(state):
        msg = llm.invoke(draft_prompt(state))
        text = getattr(msg, "text", None) or msg.content
        n = state.get("attempts", 0) + 1
        return {"draft": text, "attempts": n, "log": [f"draft_reply: attempt {n}"], "llm_calls": 1}

    def review(state):
        r = reviewer.invoke(review_prompt(state))
        return {"score": r.score, "log": [f"review: {r.score}/10"], "llm_calls": 1}

    # HITL 5
    def final_approval(state):
        # TODO 13: interrupt() with a "final_approval" payload. Handle approve, edit and reject. A reject rewrites at most MAX_REWRITES times, then closes the ticket as "rejected".
        decision = interrupt({
            "kind": "final_approval",
            "ticket_id": state["ticket_id"],
            "draft": state["draft"],
            "score": state["score"],
            "attempts": state["attempts"],
            "refund": {
                "decision": state.get("refund_decision"),
                "ref": state.get("refund_ref")
            }
        })

        action = decision.get("action")

        if action == "approve":
            return {
                "final_reply": state["draft"],
                "status": "sent",
                "human_actions": ["final:approve"],
                "log": ["final_approval: approved"]
            }

        if action == "edit":
            return {
                "final_reply": decision.get("text", ""),
                "status": "sent",
                "human_actions": ["final_approval:edit"],
                "log": ["final_approval: edited"]
            }

        if state.get("rewrites", 0) < MAX_REWRITES:
            return {
                "feedback": decision.get("feedback", ""),
                "rewrites": state.get("rewrites", 0) + 1,
                "attempts": 0,
                "human_actions": ["final_approval:reject"],
                "log": ["final_approval: rejected, rewrite requested"]
            }

        return {
            "status": "rejected",
            "human_actions": ["final_approval:reject"],
            "log": ["final_approval: rejected permanently"]
        }

    def send_reply(state):
        return {"log": [f"send_reply: {state['status']}"]}

    return locals()


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
def route_after_spam(state):
    return "closed" if state.get("status") == "auto_closed" else "classify"


def route_after_classify(state):
    # TODO 7: Return "senior", "triage", "order" or "draft".
    if state.get("urgency") == "high" and state.get("sentiment") == "angry":
        return "senior"

    if state.get("confidence", 0) < CONFIDENCE_FLOOR:
        return "triage"

    if state.get("category") in ORDER_CATEGORIES:
        return "order"

    return "draft"


def route_after_triage(state):
    # TODO 7: Return "senior", "order" or "draft".
    if state.get("urgency") == "high" and state.get("sentiment") == "angry":
        return "senior"

    if state.get("category") in ORDER_CATEGORIES:
        return "order"

    return "draft"


def route_after_find(state):
    # TODO 9: Return "refund", "ask" or "draft". Ask at most twice.
    if state.get("order"):
        if state.get("category") == "refund":
            return "refund"
        return "draft"

    if state.get("order_skipped") or state.get("order_asks", 0) >= 2:
        return "draft"

    return "ask"


def route_after_ask(state):
    # TODO 9: Return "find" or "draft".
    if state.get("order_skipped"):
        return "draft"

    if state.get("order_id"):
        return "find"

    return "draft"


def route_after_refund_check(state):
    # TODO 11: Return "draft", "supervisor" or "pay".
    if state.get("refund_decision") == "denied_by_policy":
        return "draft"

    if state.get("needs_supervisor"):
        return "supervisor"

    return "pay"


def route_after_supervisor(state):
    # TODO 11: Return "draft" or "pay".
    if state.get("refund_decision") == "denied_by_supervisor":
        return "draft"

    return "pay"


def route_after_review(state):
    # Success exit first, then the budget exit.
    if state["score"] >= QUALITY_BAR:
        return "approve"
    if state["attempts"] >= MAX_ATTEMPTS:
        return "approve"
    return "rewrite"


def route_after_final(state):
    # TODO 14: Return "send", "done" or "rewrite".
    if state.get("status") == "sent":
        return "send"

    if state.get("status") == "rejected":
        return "done"

    return "rewrite"


# ---------------------------------------------------------------------------
# Build and run
# ---------------------------------------------------------------------------
def build_desk(llm, checkpointer):
    # TODO 15: Add all 13 nodes and wire them with the routers and path maps shown in the sheet diagram. Compile with the checkpointer.
    nodes = make_nodes(llm)

    graph = StateGraph(Ticket)

    graph.add_node("spam_check", nodes["spam_check"])
    graph.add_node("classify", nodes["classify"])
    graph.add_node("triage_review", nodes["triage_review"])
    graph.add_node("find_order", nodes["find_order"])
    graph.add_node("ask_order_id", nodes["ask_order_id"])
    graph.add_node("refund_check", nodes["refund_check"])
    graph.add_node("supervisor_approval", nodes["supervisor_approval"])
    graph.add_node("pay_refund", nodes["pay_refund"])
    graph.add_node("senior_handoff", nodes["senior_handoff"])
    graph.add_node("draft_reply", nodes["draft_reply"])
    graph.add_node("review", nodes["review"])
    graph.add_node("final_approval", nodes["final_approval"])
    graph.add_node("send_reply", nodes["send_reply"])

    graph.add_edge(START, "spam_check")

    graph.add_conditional_edges(
        "spam_check",
        route_after_spam,
        {
            "closed": END,
            "classify": "classify"
        }
    )

    graph.add_conditional_edges(
        "classify",
        route_after_classify,
        {
            "senior": "senior_handoff",
            "triage": "triage_review",
            "order": "find_order",
            "draft": "draft_reply"
        }
    )

    graph.add_conditional_edges(
        "triage_review",
        route_after_triage,
        {
            "senior": "senior_handoff",
            "order": "find_order",
            "draft": "draft_reply"
        }
    )

    graph.add_conditional_edges(
        "find_order",
        route_after_find,
        {
            "refund": "refund_check",
            "ask": "ask_order_id",
            "draft": "draft_reply"
        }
    )

    graph.add_conditional_edges(
        "ask_order_id",
        route_after_ask,
        {
            "find": "find_order",
            "draft": "draft_reply"
        }
    )

    graph.add_conditional_edges(
        "refund_check",
        route_after_refund_check,
        {
            "draft": "draft_reply",
            "supervisor": "supervisor_approval",
            "pay": "pay_refund"
        }
    )

    graph.add_conditional_edges(
        "supervisor_approval",
        route_after_supervisor,
        {
            "draft": "draft_reply",
            "pay": "pay_refund"
        }
    )

    graph.add_edge("pay_refund", "draft_reply")
    graph.add_edge("senior_handoff", "send_reply")

    graph.add_edge("draft_reply", "review")

    graph.add_conditional_edges(
        "review",
        route_after_review,
        {
            "approve": "final_approval",
            "rewrite": "draft_reply"
        }
    )

    graph.add_conditional_edges(
        "final_approval",
        route_after_final,
        {
            "send": "send_reply",
            "done": END,
            "rewrite": "draft_reply"
        }
    )

    graph.add_edge("send_reply", END)

    return graph.compile(checkpointer=checkpointer)


def config_for(ticket_id):
    return {"configurable": {"thread_id": ticket_id}}


def start(desk, ticket_id, message):
    """Run a new ticket until it finishes or pauses. Returns the graph's result."""
    return desk.invoke({"ticket_id": ticket_id, "message": message}, config_for(ticket_id))


def resume(desk, ticket_id, decision):
    """Give a human decision to a paused ticket and run on."""
    return desk.invoke(Command(resume=decision), config_for(ticket_id))


def pending(desk, ticket_id):
    """The interrupt payload a ticket is waiting on, or None."""
    snap = desk.get_state(config_for(ticket_id))
    for task in snap.tasks:
        if task.interrupts:
            return task.interrupts[0].value
    return None


LIVE_TICKETS = [
    ("T1", "Hi, how do I change the email on my account?"),
    ("T2", "Please refund my order QC-1001, the headphones stopped working."),
    ("T3", "I want a refund of Rs 18,500 for QC-1002, the air fryer arrived broken!"),
    ("T4", "My package never arrived, please check."),
    ("T5", "Something is wrong, not sure what to do."),
    ("T6", "Worst service ever. I want my money back NOW."),
    ("T7", "Refund QC-1003 please."),
    ("T8", "My order QC-1004 has not arrived yet. Please help me."),
    ("T9", "I want a refund of Rs 20000 for QC-1007, the air fryer arrived broken!"),
]
