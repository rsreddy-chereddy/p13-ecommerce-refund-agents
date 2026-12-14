"""Customer app + reviewer API.
Customer:  POST /returns (order_id, message, photo?)  POST /returns/{id}/info (photo/message)  POST /returns/{id}/appeal
Reviewer:  GET /review/queue   POST /review/{id} {approve, note}   (X-Reviewer header; put behind SSO)"""
from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

from aicommon import AuditLogger, get_chat_model, get_settings

from .agent import build_agent
from .services import issue_refund, send_email
from .store import CUSTOMERS, ORDERS, CaseStore, PhotoStore

app = FastAPI(title="Governed Refund Agents")
cases, photos = CaseStore(), PhotoStore()


@lru_cache
def audit():
    return AuditLogger(get_settings().audit_log_path)


@lru_cache
def agent():
    return build_agent(get_chat_model(), ORDERS.__getitem__, CUSTOMERS.__getitem__, issue_refund, send_email, audit())


def _run(case_id: str | None, order_id: str, message: str, photo: bytes | None, appeal: bool = False) -> dict:
    if order_id not in ORDERS:
        raise HTTPException(404, "order not found")
    if cases.rate_limited(ORDERS[order_id]["customer_id"]):
        raise HTTPException(429, "too many requests")
    out = agent().invoke({"id": case_id, "order_id": order_id, "message": message, "photo": photo, "appeal": appeal})
    if photo:
        photos.put(f"{out['id']}.jpg", photo)
    record = {k: v for k, v in out.items() if k not in ("photo", "customer")}
    record["has_photo"] = bool(photo) or bool((cases.get(out["id"]) or {}).get("has_photo"))
    cases.save(record)
    return {"case_id": out["id"], "status": out["status"], "message": out["customer_message"]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/returns")
async def create_return(order_id: str = Form(...), message: str = Form(...), photo: UploadFile | None = File(None)):
    data = await photo.read() if photo else None
    if data and len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "photo must be under 5 MB")
    return _run(None, order_id, message, data)


@app.post("/returns/{cid}/info")
async def add_info(cid: str, message: str = Form("Here is the requested information"),
                   photo: UploadFile | None = File(None)):
    c = cases.get(cid) or {}
    if c.get("status") != "awaiting_customer":
        raise HTTPException(409, "case is not waiting for information")
    return _run(cid, c["order_id"], c["message"] + "\nFollow-up: " + message, await photo.read() if photo else None)


@app.post("/returns/{cid}/appeal")
def appeal(cid: str, message: str = Form(...)):
    c = cases.get(cid) or {}
    if not c:
        raise HTTPException(404)
    return _run(cid, c["order_id"], c["message"] + "\nAppeal: " + message, None, appeal=True)


class Review(BaseModel):
    approve: bool
    note: str = Field(min_length=3)


@app.get("/review/queue")
def queue(x_reviewer: str = Header(...)):
    return sorted([c for c in cases.all() if c["status"] == "pending_review"], key=lambda c: -c.get("risk", 0))


@app.post("/review/{cid}")
def review(cid: str, r: Review, x_reviewer: str = Header(...)):
    c = cases.get(cid)
    if not c or c["status"] != "pending_review":
        raise HTTPException(409)
    if r.approve:
        c["refund_ref"], c["status"] = issue_refund(c["order_id"], c["order"]["price"]), "refunded"
    else:
        c["status"] = "rejected"
    c["review"] = {"by": x_reviewer, "note": r.note, "followed_recommendation":
                   (c["decision"].get("recommendation") == "approve") == r.approve}
    cases.save(c)
    audit().log(x_reviewer, "review", cid, c["status"], c["review"])
    send_email(CUSTOMERS[c["order"]["customer_id"]]["email"],
               "Your refund has been approved." if r.approve else
               f"We're unable to approve this return: {r.note}. You can appeal within 7 days.")
    return c
