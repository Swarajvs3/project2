from maintenance.features import SENSORS
from maintenance.simulator import generate_history


def test_history_has_five_or_more_sensors():
    assert len(SENSORS) >= 5


def test_history_is_labelled_with_a_realistic_failure_rate():
    history = generate_history(num_machines=5, hours=1500)
    rate = history["failure_24h"].mean()
    assert 0.01 < rate < 0.10


def test_history_contains_missing_values():
    history = generate_history(num_machines=2, hours=500, dropout_rate=0.1)
    assert history[SENSORS].isna().any().any()
