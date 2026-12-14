import json
from contextlib import asynccontextmanager, closing

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .config import ALERT_THRESHOLD, MODEL_PATH, STATIC_DIR
from .features import FEATURE_COLUMNS, SENSORS


class PredictRequest(BaseModel):
    rows: list[dict[str, float | None]] = Field(min_length=1, max_length=1000)


class PredictResponse(BaseModel):
    probabilities: list[float]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = joblib.load(MODEL_PATH)
    db.init_db()
    yield


app = FastAPI(title="Predictive Maintenance API", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict", response_model=PredictResponse)
def predict(body: PredictRequest, request: Request):
    frame = pd.DataFrame(body.rows).reindex(columns=FEATURE_COLUMNS).astype(float)
    probabilities = request.app.state.model.predict_proba(frame)[:, 1]
    return PredictResponse(probabilities=[round(float(p), 4) for p in probabilities])


@app.get("/api/config")
def config():
    metrics_path = MODEL_PATH.with_suffix(".json")
    metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
    return {"threshold": ALERT_THRESHOLD, "sensors": SENSORS, "model": metrics}


@app.get("/api/fleet")
def fleet():
    with closing(db.connect()) as conn:
        return db.latest_per_machine(conn)


@app.get("/api/machines/{machine_id}/history")
def history(machine_id: str, limit: int = Query(60, ge=1, le=500)):
    with closing(db.connect()) as conn:
        rows = db.machine_history(conn, machine_id, limit)
    if not rows:
        raise HTTPException(status_code=404, detail="Unknown machine")
    return rows


@app.get("/api/alerts")
def alerts(limit: int = Query(20, ge=1, le=200)):
    with closing(db.connect()) as conn:
        return db.recent_alerts(conn, limit)


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="dashboard")
