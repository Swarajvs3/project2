import numpy as np
import pandas as pd

from .features import SENSORS

FAILURE_HORIZON_HOURS = 24

BASELINE = {"temperature": 70.0, "vibration": 2.0, "pressure": 100.0, "rpm": 1500.0, "current": 20.0}
WEAR_EFFECT = {"temperature": 30.0, "vibration": 5.0, "pressure": -18.0, "rpm": -150.0, "current": 9.0}
NOISE = {"temperature": 1.5, "vibration": 0.25, "pressure": 2.0, "rpm": 15.0, "current": 0.8}
CALIBRATION_SPREAD = {"temperature": 2.0, "vibration": 0.15, "pressure": 2.0, "rpm": 15.0, "current": 0.5}
DRIFT_PER_HOUR = {"temperature": 0.002, "vibration": 0.0002, "pressure": -0.003, "rpm": -0.02, "current": 0.001}


class Machine:
    """One simulated machine that wears out over a few hundred hours and then fails."""

    def __init__(self, machine_id: str, rng: np.random.Generator, wear: float = 0.0):
        self.machine_id = machine_id
        self.rng = rng
        self.wear = wear
        self.age = 0
        self.life_hours = self._new_life()
        self.drift_scale = rng.uniform(0.5, 1.5)
        self.offsets = {s: rng.normal(0, CALIBRATION_SPREAD[s]) for s in SENSORS}

    @property
    def failed(self) -> bool:
        return self.wear >= 1.0

    def step(self) -> dict:
        self.age += 1
        self.wear += self.rng.uniform(0.7, 1.3) / self.life_hours
        return self._read()

    def reset(self) -> None:
        self.wear = 0.0
        self.life_hours = self._new_life()

    def _new_life(self) -> int:
        return int(self.rng.integers(500, 900))

    def _read(self) -> dict:
        degradation = min(self.wear, 1.0) ** 3
        reading = {}
        for sensor in SENSORS:
            drift = DRIFT_PER_HOUR[sensor] * self.age * self.drift_scale
            value = (
                BASELINE[sensor]
                + self.offsets[sensor]
                + drift
                + WEAR_EFFECT[sensor] * degradation
                + self.rng.normal(0, NOISE[sensor])
            )
            reading[sensor] = round(float(value), 3)
        return reading


def generate_history(num_machines=40, hours=2500, dropout_rate=0.03, seed=42) -> pd.DataFrame:
    """Create hourly labelled history. failure_24h is 1 when a failure happens within 24 hours."""
    rng = np.random.default_rng(seed)
    frames = []

    for number in range(num_machines):
        machine = Machine(f"H{number:02d}", rng)
        rows, failure_hours = [], set()

        for hour in range(hours):
            rows.append({"machine_id": machine.machine_id, "hour": hour, **machine.step()})
            if machine.failed:
                failure_hours.add(hour)
                machine.reset()

        frame = pd.DataFrame(rows)
        frame["failure_24h"] = _label_failures(hours, failure_hours)
        frames.append(frame)

    history = pd.concat(frames, ignore_index=True)
    dropped = rng.random((len(history), len(SENSORS))) < dropout_rate
    history[SENSORS] = history[SENSORS].mask(dropped)
    return history


def _label_failures(hours: int, failure_hours: set) -> list:
    labels, next_failure = [], None
    for hour in reversed(range(hours)):
        if hour in failure_hours:
            next_failure = hour
        labels.append(int(next_failure is not None and next_failure - hour <= FAILURE_HORIZON_HOURS))
    return labels[::-1]
