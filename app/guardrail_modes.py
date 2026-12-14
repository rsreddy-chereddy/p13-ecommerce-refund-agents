"""Guardrails with four modes, switchable per environment without code changes (GUARDRAIL_MODE):
off      - no checks (load tests only)
monitor  - check and log violations, change nothing (shadow mode before go-live)
redact   - mask PII, let the request through
block    - refuse on injection/abuse and mask PII (production default)"""
from __future__ import annotations

import logging
import os

from aicommon import Guardrails

log = logging.getLogger("guardrails")
MODES = {"off", "monitor", "redact", "block"}


class ModalGuardrails:
    def __init__(self, mode: str | None = None):
        self.mode = mode or os.getenv("GUARDRAIL_MODE", "block")
        assert self.mode in MODES, f"GUARDRAIL_MODE must be one of {MODES}"
        self.g = Guardrails()

    def apply(self, text: str) -> tuple[bool, str, list[str]]:
        if self.mode == "off":
            return True, text, []
        r = self.g.check_input(text)
        if self.mode == "monitor":
            if r.violations:
                log.warning("guardrail violations (monitor): %s", r.violations)
            return True, text, r.violations
        if self.mode == "redact":
            redacted, found = Guardrails.redact(text)
            return True, redacted, r.violations or [f"pii:{f}" for f in found]
        return r.allowed, r.text, r.violations
