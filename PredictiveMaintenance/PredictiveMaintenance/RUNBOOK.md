# Runbook

## 1. Prerequisites

- Docker 24+ with Docker Compose v2 (`docker compose version`)
- Port 8000 free on the host
- Internet access for the browser (the dashboard loads Chart.js from a CDN)

## 2. Deploy

```bash
cp .env.example .env        # optional, only needed to change settings
docker compose up --build -d
```

The image build trains the model (about 10 seconds). Compose starts `api`, waits for its health
check, then starts `pipeline`.

## 3. Verify

```bash
docker compose ps                         # both services "running", api "healthy"
curl http://localhost:8000/health         # {"status":"ok"}
curl http://localhost:8000/api/fleet      # one row per machine after a few seconds
docker compose logs -f pipeline           # look for "ALERT:" lines
```

Open http://localhost:8000. You should see the fleet list, live sensor values, the probability
chart with the dashed threshold line, and the alert table.

## 4. Configure

Settings go in `.env` (see `.env.example`), then run `docker compose up -d` to apply them.

| Variable               | Default | Meaning                                              |
|------------------------|---------|------------------------------------------------------|
| `ALERT_THRESHOLD`      | 0.7     | Probability that triggers an alert                   |
| `ALERT_COOLDOWN_TICKS` | 30      | Ticks before the same machine can alert again        |
| `NUM_MACHINES`         | 8       | Simulated machines                                   |
| `TICK_SECONDS`         | 2       | Seconds between readings (one tick is one sim hour)  |
| `DROPOUT_RATE`         | 0.03    | Share of sensor readings dropped to test missing data |

### Alert channels

Every alert is written to the log and the alerts table. Add either channel below as needed.

- **Webhook:** set `ALERT_WEBHOOK_URL`. The service sends a JSON POST with `text`, `machine_id`,
  `probability` and `readings`. `text` works with Slack and Teams incoming webhooks. For SMS,
  point it at an SMS gateway function (for example a Twilio Function) that forwards `text`.
  To test quickly, create a free URL at webhook.site and watch the alerts arrive.
- **Email:** set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ALERT_EMAIL_FROM`
  and `ALERT_EMAIL_TO`. The service uses STARTTLS. A failed channel is logged and never stops the
  pipeline.

### Trigger alerts faster for a demo

Set `ALERT_THRESHOLD=0.3` and `TICK_SECONDS=1` in `.env`, then `docker compose up -d`.

## 5. Operate

| Task                      | Command                                               |
|---------------------------|-------------------------------------------------------|
| View logs                 | `docker compose logs -f api pipeline`                 |
| Restart a service         | `docker compose restart pipeline`                     |
| Stop                      | `docker compose down`                                 |
| Stop and delete all data  | `docker compose down -v`                              |

Readings are pruned automatically to the latest 2000 per machine. Alerts are kept.

## 6. Retrain the model

The model is trained during the image build from `generate_history()` in `simulator.py`.

- To retrain on the simulator: `docker compose build --no-cache && docker compose up -d`
- To use real history: replace `generate_history()` in `train.py` with a loader that returns the
  same columns (`machine_id`, the five sensors, `failure_24h`), then rebuild.

Retrain on a schedule, because sensor drift slowly lowers accuracy. Track precision and recall
on recent labelled failures.

## 7. Troubleshooting

| Symptom                                   | Likely cause and fix                                              |
|-------------------------------------------|-------------------------------------------------------------------|
| Dashboard says "Waiting for pipeline data" | Pipeline is starting. Check `docker compose logs pipeline`.       |
| Dashboard says "Disconnected"             | `api` is down. Check `docker compose logs api`.                   |
| Charts are blank, page otherwise loads    | Browser cannot reach the Chart.js CDN.                            |
| Pipeline logs "Prediction service unavailable" | `api` restarted or is unhealthy. The pipeline retries on its own. |
| No alerts appear                          | Threshold too high for current wear. Lower `ALERT_THRESHOLD`.     |
| Log says "Webhook alert failed"           | Wrong URL or endpoint not reachable from the container.           |
| Log says "Email alert failed"             | Check SMTP host, port, credentials and that STARTTLS is supported. |
| Port 8000 already in use                  | Change the left side of `8000:8000` in `docker-compose.yml`.      |

## 8. Moving toward production

- Replace the simulator loop with a Kafka consumer and keep the feature and scoring code.
- Replace SQLite with PostgreSQL or TimescaleDB so several writers and readers can scale.
- Put the API behind HTTPS and authentication, and keep SMTP and webhook secrets in a secret store.
- Scale `api` behind a load balancer; the model is loaded read-only in each instance.
