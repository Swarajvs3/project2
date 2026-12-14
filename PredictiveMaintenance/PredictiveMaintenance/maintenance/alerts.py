import logging
import math
import os
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

import requests

from .config import ALERT_THRESHOLD

log = logging.getLogger("alerts")


@dataclass
class AlertSettings:
    threshold: float = ALERT_THRESHOLD
    cooldown_ticks: int = 30
    webhook_url: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = "alerts@maintenance.local"
    email_to: str = ""

    @classmethod
    def from_env(cls) -> "AlertSettings":
        return cls(
            threshold=ALERT_THRESHOLD,
            cooldown_ticks=int(os.getenv("ALERT_COOLDOWN_TICKS", "30")),
            webhook_url=os.getenv("ALERT_WEBHOOK_URL", ""),
            smtp_host=os.getenv("SMTP_HOST", ""),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=os.getenv("SMTP_USER", ""),
            smtp_password=os.getenv("SMTP_PASSWORD", ""),
            email_from=os.getenv("ALERT_EMAIL_FROM", "alerts@maintenance.local"),
            email_to=os.getenv("ALERT_EMAIL_TO", ""),
        )


class AlertManager:
    """Fires an alert when a machine crosses the threshold, then stays quiet for a cooldown."""

    def __init__(self, settings: AlertSettings):
        self.settings = settings
        self.last_alert_tick: dict[str, int] = {}

    def check(self, tick: int, machine_id: str, probability: float, readings: dict) -> dict | None:
        if probability < self.settings.threshold:
            return None

        last = self.last_alert_tick.get(machine_id)
        if last is not None and tick - last < self.settings.cooldown_ticks:
            return None
        self.last_alert_tick[machine_id] = tick

        message = (
            f"Machine {machine_id} has a {probability:.0%} chance of failing "
            f"within 24 hours. Schedule maintenance."
        )
        payload = {
            "text": message,
            "machine_id": machine_id,
            "probability": round(probability, 4),
            "readings": {k: None if _is_missing(v) else v for k, v in readings.items()},
        }
        channels = self._send(message, payload)
        return {"machine_id": machine_id, "probability": probability, "message": message, "channels": channels}

    def _send(self, message: str, payload: dict) -> list[str]:
        log.warning("ALERT: %s", message)
        channels = ["log"]

        if self.settings.webhook_url and self._send_webhook(payload):
            channels.append("webhook")
        if self.settings.smtp_host and self.settings.email_to and self._send_email(message):
            channels.append("email")
        return channels

    def _send_webhook(self, payload: dict) -> bool:
        try:
            response = requests.post(self.settings.webhook_url, json=payload, timeout=5)
            response.raise_for_status()
            return True
        except requests.RequestException as exc:
            log.error("Webhook alert failed: %s", exc)
            return False

    def _send_email(self, message: str) -> bool:
        email = EmailMessage()
        email["Subject"] = "Predictive maintenance alert"
        email["From"] = self.settings.email_from
        email["To"] = self.settings.email_to
        email.set_content(message)

        try:
            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as server:
                server.starttls()
                if self.settings.smtp_user:
                    server.login(self.settings.smtp_user, self.settings.smtp_password)
                server.send_message(email)
            return True
        except (smtplib.SMTPException, OSError) as exc:
            log.error("Email alert failed: %s", exc)
            return False


def _is_missing(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))
