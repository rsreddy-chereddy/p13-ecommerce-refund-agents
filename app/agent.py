"""Refund agent pipeline (LangGraph): guard -> intake (LLM) -> facts (commerce tools / MCP) -> ML risk ->
image check (vision LLM) -> policy (asymmetric) -> act (refund | ask info | queue for reviewer) -> message."""
from __future__ import annotations

import base64
import uuid
from typing import Callable, TypedDict

from langchain_core.messages import HumanMessage
from langgraph.graph import END, StateGraph

from aicommon import AuditLogger
from aicommon.jsonutil import parse_json

from . import policy
from .guardrail_modes import ModalGuardrails
from .prompts import render
from .risk import abuse_score, features


class Case(TypedDict, total=False):
    id: str
    order_id: str
    message: str
    photo: bytes | None
    appeal: bool
    order: dict
    customer: dict
    intake: dict
    risk: float
    image: dict | None
    decision: dict
    status: str
    customer_message: str
    refund_ref: str | None
    blocked: bool


def vision_check(llm, photo: bytes, order: dict) -> dict:
    content = [{"type": "text", "text": render("image-check", title=order["title"], category=order["category"])},
               {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(photo).decode()}}]
    return parse_json(llm.invoke([HumanMessage(content=content)]), {"matches_product": True, "confidence": 0})


def build_agent(llm, get_order: Callable[[str], dict], get_customer: Callable[[str], dict],
                issue_refund: Callable[[str, float], str], notify: Callable[[str, str], None],
                audit: AuditLogger, image_checker: Callable[[bytes, dict], dict] | None = None):
    rails = ModalGuardrails()
    check_image = image_checker or (lambda photo, order: vision_check(llm, photo, order))

    def guard(c: Case):
        ok, text, v = rails.apply(c["message"])
        return {"message": text, "blocked": not ok, "id": c.get("id") or "RET-" + uuid.uuid4().hex[:6].upper()}

    def intake(c: Case):
        return {"intake": parse_json(llm.invoke(render("refund-intake", message=c["message"])),
                                     {"reason_category": "other", "claims_damage": False})}

    def facts(c: Case):
        order = get_order(c["order_id"])
        return {"order": order, "customer": get_customer(order["customer_id"])}

    def risk(c: Case):
        return {"risk": abuse_score(features(c["order"], c["customer"]))}

    def image(c: Case):
        return {"image": check_image(c["photo"], c["order"]) if c.get("photo") else None}

    def decide(c: Case):
        d = policy.decide(c["order"], c["intake"], c["risk"], c["image"], appeal=c.get("appeal", False))
        audit.log("refund-agent", "decide", c["id"], d["action"],
                  {"risk": c["risk"], "reasons": d["reasons"], "image": c["image"], "order": c["order_id"]})
        return {"decision": d}

    def act(c: Case):
        a = c["decision"]["action"]
        ref = None
        if a == "auto_approve":
            ref = issue_refund(c["order_id"], c["order"]["price"])
            status = "refunded"
        elif a == "request_info":
            status = "awaiting_customer"
        else:
            status = "pending_review"
        facts_ = {"item": c["order"]["title"], "amount": c["order"]["price"], "refund_ref": ref}
        msg = llm.invoke(render("customer-message", decision=status, facts=facts_,
                                needed=c["decision"].get("needed", "nothing"))).content
        notify(c["customer"]["email"], msg)
        return {"status": status, "refund_ref": ref, "customer_message": msg}

    def blocked(c: Case):
        audit.log("refund-agent", "guardrail", c["id"], "blocked")
        return {"status": "blocked", "customer_message": "We couldn't process this request. Please contact support."}

    g = StateGraph(Case)
    for n, f in [("guard", guard), ("intake", intake), ("facts", facts), ("risk", risk), ("image", image),
                 ("decide", decide), ("act", act), ("blocked", blocked)]:
        g.add_node(n, f)
    g.set_entry_point("guard")
    g.add_conditional_edges("guard", lambda c: "blocked" if c["blocked"] else "intake",
                            {"blocked": "blocked", "intake": "intake"})
    for a, b in [("intake", "facts"), ("facts", "risk"), ("risk", "image"), ("image", "decide"), ("decide", "act"),
                 ("act", END), ("blocked", END)]:
        g.add_edge(a, b)
    return g.compile()
