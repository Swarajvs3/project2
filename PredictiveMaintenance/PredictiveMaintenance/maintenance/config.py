import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"

MODEL_PATH = Path(os.getenv("MODEL_PATH", BASE_DIR / "models" / "failure_model.joblib"))
DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "data" / "maintenance.db"))

API_URL = os.getenv("API_URL", "http://localhost:8000")
ALERT_THRESHOLD = float(os.getenv("ALERT_THRESHOLD", "0.7"))

NUM_MACHINES = int(os.getenv("NUM_MACHINES", "8"))
TICK_SECONDS = float(os.getenv("TICK_SECONDS", "2"))
DROPOUT_RATE = float(os.getenv("DROPOUT_RATE", "0.03"))
KEEP_READINGS_PER_MACHINE = int(os.getenv("KEEP_READINGS_PER_MACHINE", "2000"))
