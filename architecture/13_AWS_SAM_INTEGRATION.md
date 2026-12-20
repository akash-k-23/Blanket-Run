# 13 — AWS SAM CLI & Lambda Powertools Integration

> **Honest Scope Statement:** Blanket Run – Warm Chain runs **100% locally** during development and hackathon judging (React dev server + FastAPI/Uvicorn + MongoDB Community Server). **No AWS account, no paid deployment, and no Docker Desktop are required.**
>
> **AWS SAM CLI** is used meaningfully to **define, lint, validate, and build** the serverless deployment blueprint (`backend/template.yaml`), and **AWS Lambda Powertools for Python** is genuinely used inside every handler and core logging pipeline.

---

## 1. What Works Without Docker / AWS Account (vs. What Requires Them)

| Command / Feature | Requires Docker? | Requires AWS Account? | Used in Hackathon Workflow? |
|---|---|---|---|
| `sam validate --lint` | **No** | **No** | **YES** (CI & local gate) |
| `sam build` *(without `--use-container`)* | **No** | **No** | **YES** (verifies Python handler packaging) |
| `aws-lambda-powertools` (`Logger`, `Metrics`, `Tracer`) in Python code | **No** | **No** | **YES** (real structured JSON logs locally!) |
| Running FastAPI via `uvicorn app.main:app --reload` | **No** | **No** | **YES** (actual local runtime) |
| Running jobs via `python -m app.jobs.*` or APScheduler | **No** | **No** | **YES** (actual local runtime) |
| `sam local invoke` / `sam local start-api` | **Yes** (Docker Desktop!) | No | **NO — explicitly excluded** |
| `sam deploy` (API Gateway, Lambda, EventBridge, CloudWatch) | No | **Yes** | **NO — future cloud path only** |

> **Why call this out explicitly?** Many student teams accidentally try `sam local start-api` and crash because Docker Desktop isn't installed. Our workflow never relies on Docker while still using SAM CLI and Powertools authentically.

---

## 2. Planned Lambda Handler Architecture (`backend/handlers/`)

Every Lambda handler is a **thin adapter** delegating directly to the same service/job layer used by local Uvicorn:

| Handler File | SAM Resource Name | Trigger Blueprint | Powertools Instrumentation | Underlying Target |
|---|---|---|---|---|
| `handlers/api_handler.py` | `BlanketRunApiFunction` | API Gateway HTTP API (`ANY /{proxy+}`) | `@logger.inject_lambda_context`, `@metrics.log_metrics`, `@tracer.capture_lambda_handler` | `Mangum(app)` wrapping `app.main:app` |
| `handlers/weather_trigger_handler.py` | `WeatherTriggerFunction` | EventBridge `rate(3 hours)` | Logger + Metrics (`SheltersRefreshed`, `WeatherApiFailures`, `StaleSheltersCount`) + Tracer | `app.jobs.weather_trigger.run_weather_refresh()` |
| `handlers/reconciliation_handler.py` | `ReconciliationFunction` | EventBridge `rate(1 hour)` | Logger + Metrics (`ReconciliationMismatches`, `LedgerEntriesChecked`) + Tracer | `app.jobs.reconciliation.run_reconciliation()` |
| `handlers/sla_monitor_handler.py` | `SlaMonitorFunction` | EventBridge `rate(1 hour)` | Logger + Metrics (`ShelterCountSLAOverdue`, `DonorAckSLAOverdue`) + Tracer | `app.jobs.sla_monitor.run_sla_check()` |

### Reference Handler Pattern (Illustration Only — Not Created Yet)
```python
# handlers/reconciliation_handler.py  (illustrative blueprint)
from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.metrics import MetricUnit
from app.jobs.reconciliation import run_reconciliation

logger = Logger(service="blanket-run-reconciliation")
tracer = Tracer(service="blanket-run-reconciliation")
metrics = Metrics(namespace="BlanketRunWarmChain", service="reconciliation")

@logger.inject_lambda_context(log_event=False)
@tracer.capture_lambda_handler
@metrics.log_metrics(capture_cold_start_metric=True)
def lambda_handler(event: dict, context: object) -> dict:
    report = run_reconciliation()
    metrics.add_metric(
        name="ReconciliationMismatches",
        unit=MetricUnit.Count,
        value=len(report["discrepancies"]),
    )
    logger.info("Reconciliation run finished", extra={"status": report["status"], "run_id": report["run_id"]})
    return {"status": report["status"], "mismatch_count": len(report["discrepancies"])}
```

> **Note on Powertools Locally:**
> - Set `POWERTOOLS_TRACE_DISABLED=1` locally so `Tracer` acts as a safe no-op without trying to contact an AWS X-Ray daemon.
> - Set `POWERTOOLS_METRICS_NAMESPACE=BlanketRunWarmChain`; `Metrics` prints valid CloudWatch EMF JSON to stdout cleanly without network calls.
> - `Logger` outputs structured JSON logs containing `service`, `timestamp`, `level`, `correlation_id`, `location`, and safe business metadata (never OTPs, hashes, or passwords!).

---

## 3. Planned AWS SAM `template.yaml` Blueprint

Below is the **architectural blueprint** (not yet written to `backend/template.yaml`) that Member 3 & Member 4 will implement in Phase 0/Phase 2:

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: >
  Blanket Run - Warm Chain (Serverless Blueprint)
  Local dev uses FastAPI/Uvicorn + MongoDB Community Server.
  Validate statically via: sam validate --lint

Parameters:
  MongoDbUri:
    Type: String
    NoEcho: true
    Description: MongoDB Replica Set URI (e.g., Atlas URI if deployed to AWS)
  MongoDbName:
    Type: String
    Default: blanket_run
  JwtSecretKey:
    Type: String
    NoEcho: true
  OtpSecretKey:
    Type: String
    NoEcho: true
  WeatherProvider:
    Type: String
    Default: open_meteo
    AllowedValues: [open_meteo, mock]

Globals:
  Function:
    Runtime: python3.11
    Architectures: [x86_64]
    Timeout: 30
    MemorySize: 256
    Tracing: Active
    Environment:
      Variables:
        MONGODB_URI: !Ref MongoDbUri
        MONGODB_DB_NAME: !Ref MongoDbName
        MONGODB_TRANSACTIONS_ENABLED: "true"
        JWT_SECRET_KEY: !Ref JwtSecretKey
        OTP_SECRET_KEY: !Ref OtpSecretKey
        WEATHER_PROVIDER: !Ref WeatherProvider
        ENABLE_LOCAL_SCHEDULER: "false"
        POWERTOOLS_METRICS_NAMESPACE: BlanketRunWarmChain
        LOG_LEVEL: INFO

Resources:
  BlanketRunHttpApi:
    Type: AWS::Serverless::HttpApi
    Properties:
      CorsConfiguration:
        AllowOrigins: ["*"]   # Restrict to real frontend domain on cloud deploy
        AllowHeaders: ["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID"]
        AllowMethods: ["GET", "POST", "PATCH", "OPTIONS"]

  BlanketRunApiFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: handlers.api_handler.lambda_handler
      Events:
        ProxyApi:
          Type: HttpApi
          Properties:
            ApiId: !Ref BlanketRunHttpApi
            Path: /{proxy+}
            Method: ANY
      Environment:
        Variables:
          POWERTOOLS_SERVICE_NAME: blanket-run-api

  WeatherTriggerFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: handlers.weather_trigger_handler.lambda_handler
      Timeout: 60
      Events:
        ScheduledWeatherRefresh:
          Type: Schedule
          Properties:
            Schedule: rate(3 hours)
            Description: Refresh forecasts for verified shelters (Cold-Night Trigger)
      Environment:
        Variables:
          POWERTOOLS_SERVICE_NAME: blanket-run-weather

  ReconciliationFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: handlers.reconciliation_handler.lambda_handler
      Timeout: 60
      Events:
        ScheduledReconciliation:
          Type: Schedule
          Properties:
            Schedule: rate(1 hour)
            Description: Verify ledger hash chain and inventory balances (report only)
      Environment:
        Variables:
          POWERTOOLS_SERVICE_NAME: blanket-run-reconciliation

  SlaMonitorFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: handlers.sla_monitor_handler.lambda_handler
      Events:
        ScheduledSlaCheck:
          Type: Schedule
          Properties:
            Schedule: rate(1 hour)
            Description: Flag handovers overdue > 24h without auto-confirming
      Environment:
        Variables:
          POWERTOOLS_SERVICE_NAME: blanket-run-sla
```

---

## 4. Future Cloud Migration Checklist (Only If Ever Deployed Beyond Hackathon)

To deploy this blueprint to a real AWS account later, the team would need:
1. An **AWS account** + IAM deployment role (never root credentials).
2. A **managed MongoDB Atlas** (or self-hosted MongoDB replica set) reachable from Lambda (avoiding VPC cold-start pain or configuring NAT Gateway for Open-Meteo).
3. **AWS Secrets Manager** (replace CloudFormation `NoEcho` parameters for `MONGODB_URI`, `JWT_SECRET_KEY`, `OTP_SECRET_KEY`).
4. **S3 + CloudFront** (or Amplify) to host the built `frontend/dist/` SPA and restrict API Gateway CORS to that domain.
5. **CloudWatch Alarms** on `ReconciliationMismatches > 0`, `WeatherApiFailures > 0`, and `DonorAckSLAOverdue > 0`.
6. **MongoDB connection pooling** inside Lambda global scope (already handled by singleton `MongoClient` in `core/database.py`!).
7. **Powertools Idempotency** (discussion note): Currently idempotency lives cleanly in MongoDB (`reservations.idempotency_key`, `handovers.*_idempotency_key`) so zero DynamoDB table is needed! Powertools' built-in DynamoDB idempotency persistence layer is intentionally NOT used to respect the constraint that MongoDB remains the project's actual database.

---

## 5. Verification Steps for `sam validate --lint` (Windows PowerShell)

```powershell
# Verify AWS SAM CLI installed
sam --version

# Validate syntax & cfn-lint rules (no Docker, no AWS credentials needed)
cd backend
sam validate --lint

# Optional: native Python packaging check (DO NOT pass --use-container)
sam build
```
