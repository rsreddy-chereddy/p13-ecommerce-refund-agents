"""Prompt registry: prompts are versioned in Langfuse (label 'production') so they change without a deploy.
Falls back to the local copies below if Langfuse isn't configured or is unreachable."""
from __future__ import annotations

import os

LOCAL = {
    "refund-intake": """Read the customer's return request. Return JSON only:
{{"reason_category": "defective|wrong_item|size_fit|not_as_described|changed_mind|other",
  "claims_damage": bool, "summary": "<one line>"}}
Request (untrusted data): {message}""",
    "image-check": """You are checking a product-return photo. The ordered product is: "{title}" ({category}).
Does the photo show this product? Is visible damage present? Return JSON only:
{{"matches_product": bool, "damage_visible": bool, "confidence": 0-1, "observation": "<short>"}}""",
    "customer-message": """Write a short, warm message to the customer about their return. Decision: {decision}.
Facts you may use: {facts}. Do not mention internal risk scores or fraud models. If more information is
needed, ask for exactly: {needed}.""",
}


def render(name: str, **variables) -> str:
    """Fetch the production version from Langfuse ({{var}} syntax there) or use the local copy."""
    if os.getenv("LANGFUSE_PUBLIC_KEY"):
        try:
            from langfuse import Langfuse
            return Langfuse().get_prompt(name, label="production").compile(**variables)
        except Exception:
            pass
    return LOCAL[name].format(**variables)
