import logging
import time
from collections import deque
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests

from . import db
from .alerts import AlertManager, AlertSettings
from .config import API_URL, DROPOUT_RATE, KEEP_READINGS_PER_MACHINE, NUM_MACHINES, TICK_SECONDS
from .features import FEATURE_COLUMNS, SENSORS, WINDOW, add_features
from .simulator import Machine

log = logging.getLogger("pipeline")

BUFFER_SIZE = WINDOW * 2
PRUNE_EVERY_TICKS = 500


class Pipeline:
    """Simulates sensor streams, scores every machine each tick and raises alerts."""

    def __init__(self):
        self.rng = np.random.default_rng()
        self.machines = [
            Machine(f"M{number:02d}", self.rng, wear=self.rng.uniform(0.3, 0.95))
            for number in range(1, NUM_MACHINES + 1)
        ]
        self.buffers = {m.machine_id: deque(maxlen=BUFFER_SIZE) for m in self.machines}
        self.alerts = AlertManager(AlertSettings.from_env())
        self.session = requests.Session()
        self.conn = db.connect()

    def run(self) -> None:
        self._wait_for_api()
        log.info("Streaming %d machines every %.1fs", len(self.machines), TICK_SECONDS)

        tick = 0
        while True:
            started = time.monotonic()
            try:
                self._run_tick(tick)
            except requests.RequestException as exc:
                log.warning("Prediction service unavailable, skipping tick: %s", exc)

            if tick % PRUNE_EVERY_TICKS == 0:
                db.prune_readings(self.conn, KEEP_READINGS_PER_MACHINE * len(self.machines))
            tick += 1
            time.sleep(max(0.0, TICK_SECONDS - (time.monotonic() - started)))

    def _run_tick(self, tick: int) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        raw = {}

        for machine in self.machines:
            reading = self._drop_values(machine.step())
            raw[machine.machine_id] = reading
            self.buffers[machine.machine_id].append({"machine_id": machine.machine_id, **reading})
            if machine.failed:
                log.error("%s failed - simulating repair and restart", machine.machine_id)
                machine.reset()

        frame = pd.DataFrame([row for buffer in self.buffers.values() for row in buffer])
        latest = add_features(frame).groupby("machine_id", sort=False).tail(1)
        probabilities = self._predict(latest[FEATURE_COLUMNS])

        rows = []
        for machine_id, probability in zip(latest["machine_id"], probabilities):
            reading = raw[machine_id]
            rows.append({
                "machine_id": machine_id,
                "probability": probability,
                **{s: None if np.isnan(v) else v for s, v in reading.items()},
            })
        db.insert_readings(self.conn, now, rows)

        for machine_id, probability in zip(latest["machine_id"], probabilities):
            alert = self.alerts.check(tick, machine_id, probability, raw[machine_id])
            if alert:
                db.insert_alert(self.conn, now, machine_id, probability, alert["message"], alert["channels"])

    def _drop_values(self, reading: dict) -> dict:
        return {s: np.nan if self.rng.random() < DROPOUT_RATE else v for s, v in reading.items()}

    def _predict(self, features: pd.DataFrame) -> list[float]:
        rows = [
            {name: None if pd.isna(value) else float(value) for name, value in row.items()}
            for row in features.to_dict("records")
        ]
        response = self.session.post(f"{API_URL}/predict", json={"rows": rows}, timeout=5)
        response.raise_for_status()
        return response.json()["probabilities"]

    def _wait_for_api(self, attempts: int = 60) -> None:
        for _ in range(attempts):
            try:
                if self.session.get(f"{API_URL}/health", timeout=3).ok:
                    return
            except requests.RequestException:
                pass
            log.info("Waiting for prediction service at %s", API_URL)
            time.sleep(2)
        raise SystemExit("Prediction service never became available")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    db.init_db()
    Pipeline().run()


if __name__ == "__main__":
    main()
