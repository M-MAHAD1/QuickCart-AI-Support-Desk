"""QuickCart Support Desk Streamlit UI."""
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st
from langgraph.checkpoint.sqlite import SqliteSaver

import desk
from live_llm import get_llm

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "desk.db"

st.set_page_config(page_title="QuickCart Support Desk", page_icon="🛒", layout="wide")

st.markdown("""
<style>
.stApp{background:#f5f7fb}
[data-testid="stSidebar"]{background:#101b33}
[data-testid="stSidebar"] *{color:#f4f7ff!important}
.hero{padding:1.5rem 1.8rem;border-radius:18px;background:linear-gradient(115deg,#12264a,#2456a6);color:white;margin-bottom:1.2rem}
.hero h1{color:white;margin:0}.hero p{color:#dce8ff;margin:.35rem 0 0}
.metric{background:white;border:1px solid #e7ebf3;border-radius:14px;padding:1rem}
.checkpoint{border-left:5px solid #e6a23c;background:#fffaf0;padding:1rem;border-radius:12px;margin:.5rem 0 1rem}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def runtime():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return desk.build_desk(get_llm(), saver)


def state_of(graph, tid):
    try:
        return dict(graph.get_state(desk.config_for(tid)).values or {})
    except Exception:
        return {}


def pending_of(graph, tid):
    try:
        return desk.pending(graph, tid)
    except Exception:
        return None


def resume_ticket(graph, tid, decision):
    try:
        desk.resume(graph, tid, decision)
        st.session_state.notice = f"{tid}: decision submitted. Workflow continued."
        st.rerun()
    except Exception as exc:
        st.error(f"Unable to continue workflow: {exc}")


def start_ticket(graph, tid, message):
    try:
        desk.start(graph, tid, message)
        custom = st.session_state.get("custom_tickets", [])
        if tid not in [item[0] for item in desk.LIVE_TICKETS] and tid not in [item[0] for item in custom]:
            custom.append((tid, message))
            st.session_state.custom_tickets = custom
        st.session_state.notice = f"{tid}: workflow started."
        st.session_state.active_ticket = tid
        st.rerun()
    except Exception as exc:
        st.error(f"Unable to start ticket: {exc}")


def checkpoint_ui(graph, tid, p):
    kind = p.get("kind")
    st.markdown(
        f'<div class="checkpoint"><b>Human checkpoint: {kind.replace("_"," ").title()}</b><br>'
        'This ticket is paused until you submit a decision.</div>',
        unsafe_allow_html=True,
    )
    if p.get("message"):
        st.info(p["message"])

    if kind == "triage":
        proposed = p.get("proposed", {})
        st.write("**AI proposed labels**")
        st.json(proposed)
        st.caption(f"Confidence: {p.get('confidence', 0):.2f}")
        choice = st.radio("Your decision", ["Accept labels", "Correct labels"],
                          horizontal=True, key=f"{tid}_triage_choice")
        if choice == "Accept labels":
            if st.button("Accept and continue", type="primary", key=f"{tid}_triage_accept"):
                resume_ticket(graph, tid, {"action": "accept"})
        else:
            c1, c2, c3 = st.columns(3)
            cats = ["billing", "technical", "delivery", "refund", "general"]
            urgencies = ["low", "medium", "high"]
            sentiments = ["calm", "frustrated", "angry"]
            category = c1.selectbox("Category", cats, index=cats.index(proposed.get("category", "general")), key=f"{tid}_cat")
            urgency = c2.selectbox("Urgency", urgencies, index=urgencies.index(proposed.get("urgency", "low")), key=f"{tid}_urg")
            sentiment = c3.selectbox("Sentiment", sentiments, index=sentiments.index(proposed.get("sentiment", "calm")), key=f"{tid}_sent")
            if st.button("Save corrected labels", type="primary", key=f"{tid}_triage_correct"):
                resume_ticket(graph, tid, {"action": "correct", "category": category, "urgency": urgency, "sentiment": sentiment})

    elif kind == "missing_order":
        st.write("No matching order was found. Provide an order ID or skip this lookup.")
        order_id = st.text_input("Order ID (e.g. QC-1004)", key=f"{tid}_order_input")
        c1, c2 = st.columns(2)
        if c1.button("Find order", type="primary", key=f"{tid}_find"):
            if order_id.strip():
                resume_ticket(graph, tid, {"action": "provide", "order_id": order_id.strip()})
            else:
                st.warning("Enter an order ID first.")
        if c2.button("Skip", key=f"{tid}_skip"):
            resume_ticket(graph, tid, {"action": "skip"})

    elif kind == "refund_approval":
        st.write("**Supervisor approval required**")
        c1, c2 = st.columns(2)
        c1.metric("Order total", f"Rs {float(p.get('order_total') or 0):,.0f}")
        c2.metric("Requested refund", f"Rs {float(p.get('amount') or 0):,.0f}")
        choice = st.radio("Refund decision", ["Approve full", "Approve partial", "Deny"], horizontal=True, key=f"{tid}_refund_decision")
        if choice == "Approve full":
            if st.button("Approve refund", type="primary", key=f"{tid}_approve_refund"):
                resume_ticket(graph, tid, {"action": "approve"})
        elif choice == "Approve partial":
            amount = st.number_input("Partial amount (PKR)", min_value=1.0, max_value=float(p.get("amount") or 1), value=min(1000.0, float(p.get("amount") or 1000)), step=100.0, key=f"{tid}_partial")
            if st.button("Approve partial refund", type="primary", key=f"{tid}_partial_submit"):
                resume_ticket(graph, tid, {"action": "partial", "amount": amount})
        else:
            reason = st.text_input("Reason", value="Denied by supervisor", key=f"{tid}_deny_reason")
            if st.button("Deny refund", key=f"{tid}_deny_submit"):
                resume_ticket(graph, tid, {"action": "deny", "reason": reason})

    elif kind == "senior_reply":
        st.warning(p.get("why", "Senior agent review required."))
        reply = st.text_area("Senior agent reply", height=150, key=f"{tid}_senior_text")
        if st.button("Submit senior reply", type="primary", key=f"{tid}_senior_submit"):
            if reply.strip():
                resume_ticket(graph, tid, {"reply": reply.strip()})
            else:
                st.warning("Write a reply before submitting.")

    elif kind == "final_approval":
        st.write("**AI-generated reply**")
        draft = p.get("draft", "")
        st.text_area("Draft", value=draft, height=180, disabled=True, key=f"{tid}_draft")
        a, b = st.columns(2)
        a.metric("Quality score", f"{p.get('score', '—')}/10")
        b.metric("Attempts", p.get("attempts", 0))
        refund = p.get("refund", {})
        if refund.get("decision"):
            st.caption(f"Refund: {refund.get('decision')} · Reference: {refund.get('ref') or 'N/A'}")
        choice = st.radio("Final decision", ["Approve and send", "Edit and send", "Reject and rewrite"],
                          horizontal=True, key=f"{tid}_final_choice")
        if choice == "Approve and send":
            if st.button("Approve reply", type="primary", key=f"{tid}_final_approve"):
                resume_ticket(graph, tid, {"action": "approve"})
        elif choice == "Edit and send":
            edited = st.text_area("Final customer reply", value=draft, height=170, key=f"{tid}_final_edit")
            if st.button("Send edited reply", type="primary", key=f"{tid}_final_edit_submit"):
                if edited.strip():
                    resume_ticket(graph, tid, {"action": "edit", "text": edited.strip()})
                else:
                    st.warning("Reply cannot be empty.")
        else:
            feedback = st.text_area("What should be improved?", key=f"{tid}_final_feedback")
            if st.button("Reject and request rewrite", key=f"{tid}_final_reject"):
                resume_ticket(graph, tid, {"action": "reject", "feedback": feedback})
    else:
        st.error(f"Unknown checkpoint: {kind}")


try:
    graph = runtime()
except Exception as exc:
    st.error("Could not initialize the QuickCart workflow.")
    st.exception(exc)
    st.stop()

st.sidebar.title("🛒 QuickCart")
st.sidebar.caption("AI Support Operations")
page = st.sidebar.radio("Navigate", ["Dashboard", "Tickets & Checkpoints", "New Ticket", "Workflow Guide"])
st.sidebar.divider()
st.sidebar.caption("LangGraph • Gemini • SQLite • Human-in-the-loop")

st.markdown('<div class="hero"><h1>QuickCart Support Desk</h1><p>AI-powered ticket handling with human control at every critical checkpoint.</p></div>', unsafe_allow_html=True)
if st.session_state.get("notice"):
    st.success(st.session_state.pop("notice"))

if page == "Dashboard":
    rows = []
    for tid, msg in desk.LIVE_TICKETS:
        s = state_of(graph, tid)
        if s:
            rows.append({"Ticket": tid, "Status": s.get("status", "In progress"), "Category": s.get("category", "—"),
                         "Urgency": s.get("urgency", "—"), "Refund": s.get("refund_decision") or "—",
                         "Attempts": s.get("attempts", 0)})
    waiting = sum(bool(pending_of(graph, tid)) for tid, _ in desk.LIVE_TICKETS)
    sent = sum(r["Status"] == "sent" for r in rows)
    escalated = sum(r["Status"] == "escalated" for r in rows)
    paid = sum(float(state_of(graph, tid).get("refund_paid", 0) or 0) for tid, _ in desk.LIVE_TICKETS)
    metrics = st.columns(5)
    for col, label, value in zip(metrics, ["Sample tickets", "Waiting", "Sent", "Escalated", "Refunds paid"], [len(desk.LIVE_TICKETS), waiting, sent, escalated, f"Rs {paid:,.0f}"]):
        col.markdown(f'<div class="metric"><span style="color:#64748b">{label}</span><h2>{value}</h2></div>', unsafe_allow_html=True)
    st.subheader("Ticket activity")
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No sample tickets have been started yet.")
    st.caption("Dashboard reads the saved LangGraph state from desk.db.")

elif page == "Tickets & Checkpoints":
    st.subheader("Ticket review center")
    all_tickets = list(desk.LIVE_TICKETS) + st.session_state.get("custom_tickets", [])
    ids = [tid for tid, _ in all_tickets]
    active = st.session_state.get("active_ticket", ids[0])
    tid = st.selectbox("Select ticket", ids, index=ids.index(active) if active in ids else 0)
    message = dict(all_tickets)[tid]
    st.markdown(f"**Customer message:** {message}")
    p = pending_of(graph, tid)
    s = state_of(graph, tid)
    if p:
        checkpoint_ui(graph, tid, p)
    elif s:
        st.success(f"Ticket status: {s.get('status', 'In progress')}")
        if s.get("final_reply"):
            st.markdown("**Customer reply**")
            st.info(s["final_reply"])
        with st.expander("Workflow details"):
            st.write("Category:", s.get("category"))
            st.write("Urgency:", s.get("urgency"))
            st.write("Sentiment:", s.get("sentiment"))
            st.write("Human actions:", s.get("human_actions", []))
            st.write("Workflow log:", s.get("log", []))
            st.write("LLM calls:", s.get("llm_calls", 0))
    else:
        st.info("This ticket has not been started.")
        if st.button("Start ticket", type="primary"):
            start_ticket(graph, tid, message)

elif page == "New Ticket":
    st.subheader("Create a new customer ticket")
    with st.form("create_ticket"):
        tid = st.text_input("Ticket ID", value="T9").strip().upper()
        msg = st.text_area("Customer message", height=150, placeholder="Describe the customer's issue...")
        submit = st.form_submit_button("Start AI workflow", type="primary")
    if submit:
        if tid and msg.strip():
            start_ticket(graph, tid, msg.strip())
        else:
            st.warning("Enter a ticket ID and customer message.")
    st.caption("Use a new ticket ID for a new ticket. Existing IDs resume their saved state.")

else:
    st.subheader("Human-in-the-loop workflow")
    guide = [
        ("1 · Triage", "Accept or correct the AI's category, urgency and sentiment when confidence is low."),
        ("2 · Missing order ID", "Provide the correct order number or skip the lookup."),
        ("3 · Supervisor refund approval", "Approve, partially approve or deny refunds above Rs 5,000."),
        ("4 · Senior agent handoff", "Write a response for high-urgency angry customers."),
        ("5 · Final reply approval", "Approve, edit or reject the AI-generated customer reply."),
    ]
    for title, description in guide:
        with st.container(border=True):
            st.markdown(f"**{title}**")
            st.write(description)
    st.info("Ticket progress and pauses are persisted in desk.db. Reopen the app and select a paused ticket to continue.")
