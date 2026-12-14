"""The course's three scenarios: genuine customer, serial/first-time buyer with info request + appeal,
and a mismatched return photo."""
from langchain_core.messages import AIMessage

from aicommon import AuditLogger
from app.agent import build_agent
from app.store import CUSTOMERS, ORDERS


class RuleLLM:
    def __init__(self, intake):
        self.intake = intake

    def invoke(self, prompt):
        if isinstance(prompt, str) and "return request" in prompt:
            return AIMessage(self.intake)
        return AIMessage("Hi! Here's an update on your return.")


def run(order, intake, photo=None, image=None, appeal=False, tmp=None):
    refunds, mails = [], []
    a = build_agent(RuleLLM(intake), ORDERS.__getitem__, CUSTOMERS.__getitem__,
                    lambda o, amt: refunds.append(o) or "RF-1", lambda to, m: mails.append(to),
                    AuditLogger(str(tmp / "a.jsonl")), image_checker=lambda p, o: image)
    out = a.invoke({"order_id": order, "message": "Returning this", "photo": photo, "appeal": appeal})
    return out, refunds, mails


def test_genuine_customer_auto_refund(tmp_path):
    out, refunds, mails = run("ORD-4", '{"reason_category":"size_fit","claims_damage":false}', tmp=tmp_path)
    assert out["status"] == "refunded" and refunds == ["ORD-4"] and mails == ["good@example.com"]


def test_serial_returner_asked_for_info_then_appeal_goes_to_human(tmp_path):
    intake = '{"reason_category":"changed_mind","claims_damage":false}'
    out, refunds, _ = run("ORD-2", intake, tmp=tmp_path)
    assert out["status"] == "awaiting_customer" and not refunds
    out, refunds, _ = run("ORD-2", intake, appeal=True, tmp=tmp_path)
    assert out["status"] == "pending_review" and out["decision"]["recommendation"] == "reject" and not refunds


def test_mismatched_photo_never_auto_rejected(tmp_path):
    out, refunds, _ = run("ORD-1", '{"reason_category":"defective","claims_damage":true}', photo=b"jpg",
                          image={"matches_product": False, "observation": "photo shows a black sandal"}, tmp=tmp_path)
    assert out["status"] == "pending_review" and out["decision"]["recommendation"] == "reject" and not refunds


def test_damage_claim_without_photo_requests_photo(tmp_path):
    out, _, _ = run("ORD-1", '{"reason_category":"defective","claims_damage":true}', tmp=tmp_path)
    assert out["status"] == "awaiting_customer" and "photo" in out["decision"]["needed"]


def test_high_value_first_time_buyer_goes_to_human(tmp_path):
    out, refunds, _ = run("ORD-3", '{"reason_category":"changed_mind","claims_damage":false}', tmp=tmp_path)
    assert out["status"] in ("pending_review", "awaiting_customer") and not refunds
