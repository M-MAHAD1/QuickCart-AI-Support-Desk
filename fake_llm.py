"""A pretend LLM for the graded tests. DO NOT EDIT.

It answers the same way every time, so the tests can check your graph's
logic without an API key or internet. It understands the three prompts
that desk.py builds with classify_prompt, draft_prompt and review_prompt.
"""
import re
from types import SimpleNamespace


def _text(prompt):
    if isinstance(prompt, str):
        return prompt
    parts = []
    for m in prompt:
        parts.append(m.content if hasattr(m, "content") else str(m))
    return "\n".join(parts)


def _between(text, tag):
    m = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return m.group(1).strip() if m else ""


class _Structured:
    def __init__(self, parent, schema):
        self.parent = parent
        self.schema = schema

    def invoke(self, prompt):
        self.parent.calls += 1
        text = _text(prompt)
        name = self.schema.__name__
        if name == "TicketClassification":
            return self.schema(**self.parent.classify(_between(text, "ticket")))
        if name == "ReplyReview":
            score = self.parent.next_score()
            return self.schema(score=score, feedback="Mention the order number." if score < 8 else "Good.")
        raise ValueError(f"FakeLLM does not know the schema {name}")


class FakeLLM:
    """review_scores: the scores the reviewer gives, in order (the last one repeats)."""

    def __init__(self, review_scores=(9,)):
        self.review_scores = list(review_scores)
        self.calls = 0
        self.drafts = 0
        self._score_i = 0

    # ---- what desk.py uses ------------------------------------------------
    def with_structured_output(self, schema):
        return _Structured(self, schema)

    def invoke(self, prompt):
        self.calls += 1
        self.drafts += 1
        text = _text(prompt)
        facts = _between(text, "facts")
        feedback = _between(text, "feedback")
        reply = f"Dear customer, thank you for contacting QuickCart. {facts} (draft {self.drafts})"
        if feedback:
            reply += f" Revised after feedback: {feedback}"
        return SimpleNamespace(content=reply, text=reply)

    # ---- the fake's own rules ------------------------------------------------
    def next_score(self):
        i = min(self._score_i, len(self.review_scores) - 1)
        self._score_i += 1
        return self.review_scores[i]

    @staticmethod
    def classify(message):
        low = message.lower()
        if "refund" in low:
            category = "refund"
        elif "charged" in low or "payment" in low:
            category = "billing"
        elif "package" in low or "deliver" in low:
            category = "delivery"
        elif "app" in low or "login" in low or "crash" in low:
            category = "technical"
        else:
            category = "general"
        urgency = "high" if re.search(r"\burgent\b|\bnow\b|!!!", low) else "low"
        if "worst" in low or "furious" in low:
            sentiment = "angry"
        elif "!" in message:
            sentiment = "frustrated"
        else:
            sentiment = "calm"
        order = re.search(r"QC-\d{4}", message)
        amount = re.search(r"Rs\.?\s?([\d,]+)", message)
        confidence = 0.4 if ("not sure" in low or "something" in low) else 0.92
        return {
            "category": category,
            "urgency": urgency,
            "sentiment": sentiment,
            "order_id": order.group(0) if order else None,
            "refund_amount": float(amount.group(1).replace(",", "")) if amount else None,
            "confidence": confidence,
        }
