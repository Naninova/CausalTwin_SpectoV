from __future__ import annotations

from typing import Any, Dict, List

import httpx

from extensions.temporal_failure_intelligence.config.settings import ExtensionSettings


class NotificationService:
    """Opt-in external notification dispatcher (Telegram & Webhook); never hardcodes credentials."""

    def __init__(self, settings: ExtensionSettings) -> None:
        self.settings = settings

    def status(self) -> Dict[str, Any]:
        return {
            "in_app_enabled": True,
            "telegram_configured": bool(
                self.settings.telegram_bot_token and self.settings.telegram_chat_id
            ),
            "webhook_configured": bool(self.settings.webhook_url),
        }

    def dispatch_alert(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        results: Dict[str, Any] = {"in_app": "recorded", "telegram": "skipped", "webhook": "skipped"}

        if self.settings.telegram_bot_token and self.settings.telegram_chat_id:
            url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
            text = (
                f"[CausalTwin {alert['severity'].upper()}] {alert['description']}\n"
                f"Next: {alert['recommended_next_step']}"
            )
            try:
                resp = httpx.post(
                    url,
                    json={"chat_id": self.settings.telegram_chat_id, "text": text},
                    timeout=5.0,
                )
                results["telegram"] = "sent" if resp.is_success else f"error_{resp.status_code}"
            except Exception as exc:  # noqa: BLE001
                results["telegram"] = f"error:{type(exc).__name__}"

        if self.settings.webhook_url:
            try:
                resp = httpx.post(
                    self.settings.webhook_url,
                    json={"source": "CausalTwin-TFI", "alert": alert},
                    timeout=5.0,
                )
                results["webhook"] = "sent" if resp.is_success else f"error_{resp.status_code}"
            except Exception as exc:  # noqa: BLE001
                results["webhook"] = f"error:{type(exc).__name__}"

        return results
