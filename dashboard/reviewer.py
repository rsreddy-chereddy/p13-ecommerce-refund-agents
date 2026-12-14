"""Reviewer dashboard (Streamlit): queue sorted by risk, evidence, the agent's recommendation and reasons,
approve/reject with a mandatory note. API_URL=http://localhost:8080 streamlit run dashboard/reviewer.py"""
import os

import httpx
import streamlit as st

API = os.getenv("API_URL", "http://localhost:8080")
st.set_page_config(page_title="Refund review", layout="wide")
reviewer = st.sidebar.text_input("Reviewer id", "reviewer1")
st.title("Refund review queue")

queue = httpx.get(f"{API}/review/queue", headers={"X-Reviewer": reviewer}, timeout=20).json()
st.caption(f"{len(queue)} cases waiting · the agent can approve on its own but never reject")
for c in queue:
    d = c["decision"]
    with st.expander(f"{c['id']} · {c['order']['title']} · ₹{c['order']['price']} · risk {c['risk']:.2f} · "
                     f"recommends {d.get('recommendation', '-').upper()}"):
        col1, col2 = st.columns(2)
        col1.write("**Customer said**")
        col1.write(c["message"])
        col1.write("**Intake**")
        col1.json(c["intake"])
        col2.write("**Why it's here**")
        for reason in d["reasons"]:
            col2.write(f"- {reason}")
        if c.get("image"):
            col2.write("**Photo check**")
            col2.json(c["image"])
        note = st.text_input("Note (required)", key=f"n{c['id']}")
        a, b = st.columns(2)
        for label, approve, col in (("Approve refund", True, a), ("Reject", False, b)):
            if col.button(label, key=f"{label}{c['id']}", disabled=len(note) < 3):
                httpx.post(f"{API}/review/{c['id']}", json={"approve": approve, "note": note},
                           headers={"X-Reviewer": reviewer}, timeout=20)
                st.rerun()
