import pandas as pd

SENSORS = ["temperature", "vibration", "pressure", "rpm", "current"]
WINDOW = 6

MEAN_COLUMNS = [f"{s}_mean{WINDOW}" for s in SENSORS]
DELTA_COLUMNS = [f"{s}_delta{WINDOW}" for s in SENSORS]
FEATURE_COLUMNS = SENSORS + MEAN_COLUMNS + DELTA_COLUMNS


def add_features(readings: pd.DataFrame) -> pd.DataFrame:
    """Add rolling features to readings that are in time order within each machine.

    Missing values are forward-filled per machine. Rolling means smooth out noise,
    and the change over the window is less sensitive to a constant sensor offset
    than the raw value is.
    """
    df = readings.copy()
    df[SENSORS] = df.groupby("machine_id", sort=False)[SENSORS].ffill()

    grouped = df.groupby("machine_id", sort=False)
    for sensor in SENSORS:
        df[f"{sensor}_mean{WINDOW}"] = grouped[sensor].transform(
            lambda s: s.rolling(WINDOW, min_periods=1).mean()
        )
        df[f"{sensor}_delta{WINDOW}"] = (df[sensor] - grouped[sensor].shift(WINDOW)).fillna(0.0)

    return df
