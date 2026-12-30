"""Your own tests (Part F). Write at least 4. Ideas: refund rules at their exact edges
(day 30 vs day 31, Rs 5000 vs Rs 5001), what ticket_facts gives the writer, a route the
graded tests do not cover. Use FakeLLM and InMemorySaver, never the real Gemini model.
"""
from datetime import date

from langgraph.checkpoint.memory import InMemorySaver

import desk
from fake_llm import FakeLLM


def test_example_refund_on_day_30():
    order = {"status": "delivered", "delivered_on": "2026-11-21", "total": 1000}
    assert desk.check_refund_policy(order, None, today=date(2026, 12, 21))["allowed"]


# TODO: write at least 3 more tests below.

def test_refund_not_allowed_on_day_31():
    order = {"status": "delivered", "delivered_on": "2026-11-20", "total": 1000}
    result = desk.check_refund_policy(order, None, today=date(2026, 12, 21))
    assert not result["allowed"]


def test_refund_amount_5000():
    order = {"status": "delivered", "delivered_on": "2026-12-01", "total": 5000}
    result = desk.check_refund_policy(order, 5000, today=date(2026, 12, 21))
    assert result["allowed"]


def test_refund_amount_5001():
    order = {"status": "delivered", "delivered_on": "2026-12-01", "total": 5001}
    result = desk.check_refund_policy(order, 5001, today=date(2026, 12, 21))
    assert result["allowed"]