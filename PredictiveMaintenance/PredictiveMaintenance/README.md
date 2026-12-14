# Predictive Maintenance Dashboard with Real-Time Alerts

An end-to-end predictive maintenance demo. A simulated sensor stream is scored by a Random Forest
that predicts failure within 24 hours, results are shown on a live dashboard, and an alert fires
when the failure probability reaches the threshold (default 0.7).

## Architecture

```
 sensor simulator ──► pipeline ──► POST /predict ──► model API (FastAPI + Random Forest)
 (8 machines,           │                                      │
  5 sensors,            ├──► SQLite (readings, alerts) ◄───────┤
  missing values)       │                                      ▼
                        └──► alerts: log / webhook / email   dashboard (/)
```

Two containers share one image and one volume:

| Service    | Command                          | Role                                              |
|------------|----------------------------------|---------------------------------------------------|
| `api`      | `uvicorn maintenance.api:app`    | Model serving, dashboard and its JSON endpoints   |
| `pipeline` | `python -m maintenance.pipeline` | Streams sensor data, scores it, stores it, alerts |

## Quick start

```bash
docker compose up --build -d
```

Open http://localhost:8000. Machines start at random wear levels, so the first alerts usually
appear within a minute. See `RUNBOOK.md` for configuration, alert setup and troubleshooting.

Run without Docker:

```bash
pip install -r requirements.txt
python -m maintenance.train
uvicorn maintenance.api:app --port 8000          # terminal 1
python -m maintenance.pipeline                   # terminal 2
```

Run the tests:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## How the requirements are met

| Requirement                       | Where                                                                                |
|-----------------------------------|--------------------------------------------------------------------------------------|
| Streaming data, 5+ sensors        | `simulator.py` and `pipeline.py`: temperature, vibration, pressure, rpm, current     |
| Binary classifier, 24h window     | `train.py`: Random Forest, label `failure_24h` from simulated labelled history       |
| Live dashboard                    | `static/index.html`: live values, probability chart with threshold, alert table      |
| Alerting on probability threshold | `alerts.py`: log, webhook (Slack/Teams/SMS gateway) and email, with per-machine cooldown |
| Docker and runbook                | `Dockerfile`, `docker-compose.yml`, `RUNBOOK.md`                                     |

## Model results

Evaluated on 25% of machines held out entirely from training (simulated data):

| Metric                      | Value |
|-----------------------------|-------|
| ROC-AUC                     | 0.996 |
| Precision at 0.7 threshold  | 0.80  |
| Recall at 0.7 threshold     | 0.73  |

Failures are about 3% of rows, so the model uses balanced class weights. The most important
features are vibration, temperature and their rolling means. The data is simulated, so expect
lower numbers on real equipment.

## Robustness

- **Missing data:** readings are randomly dropped (3% by default). Gaps are forward-filled per
  machine, and anything still missing is imputed by the model's median imputer. The model was
  trained on data with the same gaps.
- **Sensor drift:** training data includes per-machine calibration offsets and slow drift.
  Features use rolling means and changes over a 6-step window, which are less sensitive to a
  constant offset than raw values. There is no automatic drift alarm, so retrain periodically.
- **High-velocity streams:** each tick scores all machines in one batched API call. To use Kafka,
  replace the simulator loop in `pipeline.py` with a consumer; the feature and scoring code stays
  the same.

## Project layout

```
maintenance/
  simulator.py   machine wear model and labelled history
  features.py    forward-fill and rolling features, shared by training and live scoring
  train.py       trains and saves the model and its metrics
  api.py         /predict, dashboard endpoints, static dashboard
  pipeline.py    streaming loop: simulate, score, store, alert
  alerts.py      threshold, cooldown, webhook and email
  db.py          SQLite access
  static/        dashboard (Chart.js)
tests/           unit tests for features, alerts and the simulator
```
