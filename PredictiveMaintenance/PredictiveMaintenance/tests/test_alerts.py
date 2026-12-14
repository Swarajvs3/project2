import requests

from maintenance import alerts
from maintenance.alerts import AlertManager, AlertSettings

READINGS = {"temperature": 95.0, "vibration": float("nan")}


def make_manager(**overrides) -> AlertManager:
    return AlertManager(AlertSettings(threshold=0.7, cooldown_ticks=5, **overrides))


def test_no_alert_below_threshold():
    assert make_manager().check(0, "M01", 0.69, READINGS) is None


def test_alert_fires_at_threshold():
    alert = make_manager().check(0, "M01", 0.7, READINGS)
    assert alert["machine_id"] == "M01"
    assert alert["channels"] == ["log"]


def test_cooldown_blocks_repeat_alerts_then_allows_again():
    manager = make_manager()
    assert manager.check(0, "M01", 0.9, READINGS) is not None
    assert manager.check(3, "M01", 0.9, READINGS) is None
    assert manager.check(5, "M01", 0.9, READINGS) is not None


def test_cooldown_is_tracked_per_machine():
    manager = make_manager()
    manager.check(0, "M01", 0.9, READINGS)
    assert manager.check(1, "M02", 0.9, READINGS) is not None


def test_webhook_receives_json_without_nan(monkeypatch):
    sent = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

    def fake_post(url, json, timeout):
        sent.update(url=url, json=json)
        return FakeResponse()

    monkeypatch.setattr(alerts.requests, "post", fake_post)

    alert = make_manager(webhook_url="http://hook.test").check(0, "M01", 0.9, READINGS)

    assert alert["channels"] == ["log", "webhook"]
    assert sent["json"]["readings"]["vibration"] is None


def test_failed_webhook_does_not_raise(monkeypatch):
    def broken_post(*args, **kwargs):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(alerts.requests, "post", broken_post)

    alert = make_manager(webhook_url="http://hook.test").check(0, "M01", 0.9, READINGS)

    assert alert["channels"] == ["log"]
