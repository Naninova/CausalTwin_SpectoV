from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings


class OptionalLlmAdapter:
    """Optional LLM phrasing adapter; deterministic reasoning remains the source of truth."""

    def __init__(self, settings: ExtensionSettings) -> None:
        self.url = settings.llm_api_url.strip()
        self.api_key = settings.llm_api_key.strip()
        self.model = settings.llm_model.strip() or "gpt-4o-mini"

    @property
    def is_enabled(self) -> bool:
        return bool(self.url and self.api_key)

    def summarize_grounded(
        self,
        question: str,
        deterministic_answer: str,
        evidence_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        if not self.is_enabled:
            return {
                "used_llm": False,
                "text": deterministic_answer,
                "label": "Deterministic Evidence-Grounded Reasoning",
            }

        system_prompt = (
            "You are JARVIS, an industrial telemetry investigation assistant. "
            "Rewrite or clarify the deterministic findings below for a reliability engineer. "
            "STRICT RULES: Never invent sensor readings, timestamps, incident history, or root causes. "
            "Never claim a confirmed failure unless engineer_verified is true."
        )
        user_prompt = (
            f"Engineer question: {question}\n\n"
            f"Verified deterministic findings:\n{deterministic_answer}\n\n"
            f"Structured evidence context: {evidence_context}"
        )

        try:
            resp = httpx.post(
                self.url,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.1,
                },
                timeout=8.0,
            )
            if resp.is_success:
                data = resp.json()
                content = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                if content:
                    return {
                        "used_llm": True,
                        "text": f"[LLM-Assisted Summary — Grounded in Project Evidence]\n{content}",
                        "label": "LLM-Assisted (Grounded)",
                    }
        except Exception:
            pass

        return {
            "used_llm": False,
            "text": deterministic_answer,
            "label": "Deterministic Fallback (LLM Unavailable)",
        }
