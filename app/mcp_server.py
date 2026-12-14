"""Custom MCP server exposing the commerce tools, so any MCP client (the agent, Claude Desktop, or an
MCP gateway such as IBM ContextForge that adds auth, rate limits and a tool catalogue) can use them.
Run: python -m app.mcp_server   (streamable HTTP on :8765/mcp)"""
from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from . import policy
from .store import CUSTOMERS, ORDERS

mcp = FastMCP("commerce-tools", host="0.0.0.0", port=int(os.getenv("MCP_PORT", "8765")))


@mcp.tool()
def get_order(order_id: str) -> dict:
    """Return order details: product, category, price and days since delivery."""
    return ORDERS.get(order_id) or {"error": "order not found"}


@mcp.tool()
def get_customer_history(customer_id: str) -> dict:
    """Return the customer's account age and order/return counts for the last 90 days (no contact data)."""
    c = CUSTOMERS.get(customer_id)
    return {k: v for k, v in c.items() if k != "email"} if c else {"error": "customer not found"}


@mcp.tool()
def refund_policy() -> dict:
    """Return the refund policy limits the agent must respect."""
    return {"return_window_days": policy.RETURN_WINDOW_DAYS, "auto_approve_max_value": policy.AUTO_APPROVE_MAX_VALUE,
            "non_returnable": sorted(policy.NON_RETURNABLE),
            "rule": "the system may approve or ask for information; only a human can reject"}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
