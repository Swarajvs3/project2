import numpy as np
import pandas as pd

from maintenance.features import FEATURE_COLUMNS, SENSORS, add_features


def make_readings(machine_id: str, rows: int, start: float = 1.0) -> pd.DataFrame:
    data = {s: np.arange(rows, dtype=float) + start for s in SENSORS}
    return pd.DataFrame({"machine_id": machine_id, **data})


def test_adds_every_feature_column():
    result = add_features(make_readings("A", 10))
    assert set(FEATURE_COLUMNS).issubset(result.columns)


def test_missing_values_are_forward_filled():
    readings = make_readings("A", 5)
    readings.loc[2, "temperature"] = np.nan

    result = add_features(readings)

    assert result.loc[2, "temperature"] == readings.loc[1, "temperature"]


def test_machines_do_not_share_history():
    readings = pd.concat([make_readings("A", 8, start=1), make_readings("B", 8, start=1000)], ignore_index=True)

    result = add_features(readings)

    first_of_b = result[result["machine_id"] == "B"].iloc[0]
    assert first_of_b["temperature_mean6"] == first_of_b["temperature"]
    assert first_of_b["temperature_delta6"] == 0
