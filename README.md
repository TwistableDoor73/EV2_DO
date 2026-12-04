# TaskFlow OpsBoard — CI/CD, Pruebas E2E y Observabilidad con OpenObserve

Implementación completa para la **Especificación de Requerimientos del Proyecto Parcial 2**: flujo de Integración y Despliegue Continuo (CI/CD) con **GitHub Actions** hacia **AWS EC2**, pruebas automatizadas integrales (**pytest**, **Jest**, **Playwright**), instrumentación **OpenTelemetry (OTLP)** y plataforma centralizada de observabilidad con **OpenObserve**.

---

## Arquitectura del Sistema

```mermaid
flowchart LR
    Dev[Commit / Push a main] --> GHA[GitHub Actions CI/CD]
    GHA --> Tests[pytest + Jest + Playwright E2E]
    Tests -->|Fallo: Bloquea SSH| O2API[OpenObserve HTTP/JSON API]
    Tests -->|Éxito: Autoriza Deploy| SSH[SSH Deploy hacia AWS EC2]
    SSH --> EC2[AWS EC2 Docker Compose]
    SSH -->|Evento Deployment| O2API

    subgraph EC2 [AWS EC2 Instance]
        FE[Frontend Nginx :80 / :8080] --> BE[FastAPI Backend :8000]
        BE --> DB[(PostgreSQL 16)]
        BE -->|OTLP Traces/Metrics/Logs| OTEL[OTel Collector :4318]
        HOST[Host CPU / RAM / Red / Temp] -->|hostmetrics + OTLP| OTEL
        OTEL -->|OTLP HTTP| O2[OpenObserve :5080]
    end
```

---

## Trazabilidad de Requerimientos (RF-01 a RF-06)

| Requerimiento | Implementación en el Repositorio |
|---|---|
| **RF-01** Pruebas Integrales | Backend con `pytest` (`backend/tests/test_api.py`), lógica Frontend con `Jest` (`tests/unit/utils.test.js`) y E2E Frontend + Backend con `Playwright` (`tests/e2e/app.spec.js`). |
| **RF-02** Despliegue Condicionado | Job `deploy` en `.github/workflows/ci-cd.yml` con `needs: test` e `if: needs.test.result == 'success'`. Si alguna prueba falla, el despliegue SSH hacia EC2 queda bloqueado. |
| **RF-03** Trazabilidad CI/CD en OpenObserve | `observability/scripts/report_cicd_to_o2.py` transmite vía `POST /api/<org>/cicd_events/_json` el resultado de pruebas, commit, rama, actor, estado de permiso SSH y eventos de despliegue. |
| **RF-04** Observabilidad OTLP de Endpoints | `backend/app/telemetry.py` y middleware en `backend/app/main.py` emiten **Logs** JSON estructurados, **Métricas** (`http_server_requests_total`, `http_server_errors_total`, `http_server_request_duration_ms` con `endpoint`, `statusCode`, `timestamp`) y **Trazas Distribuidas** FastAPI + SQLAlchemy (PostgreSQL). |
| **RF-05** Recursos de Infraestructura | `observability/otel-collector-config.yaml` (`hostmetrics`: CPU, RAM, Red/Ancho de Banda) + `observability/scripts/host_temp_exporter.py` (Temperatura en °C). |
| **RF-06** Tableros y Alertas | Queries listos en `observability/openobserve-queries.md`, plantilla en `observability/openobserve-dashboards.json` y reglas de alerta en `observability/openobserve-alerts.json`. |

---

## Ejecución Local

### 1. Levantar todo el stack con Docker Compose
```bash
cp .env.example .env
docker compose up -d --build
```

Servicios disponibles:
- **Aplicación Web (Frontend + Proxy API)**: http://localhost:8080
- **API Docs (Swagger FastAPI)**: http://localhost:8000/docs
- **OpenObserve UI**: http://localhost:5080 (`admin@example.com` / `Complexpass#123`)

### 2. Ejecutar Pruebas Localmente
```bash
# Backend (pytest)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -v

# Frontend Unit (Jest) y E2E (Playwright con stack corriendo en :8080)
cd ../tests
npm install
npx playwright install chromium
npm run test:unit
npm run test:e2e
```

---

## Despliegue en AWS EC2 y GitHub Actions

### 1. Preparar la instancia EC2 (Ubuntu 22.04 / 24.04)
En el **Security Group** de EC2 abre los puertos:
- `22` (SSH)
- `80` y `8080` (Aplicación Web)
- `5080` (Interfaz y API de OpenObserve)

Conéctate por SSH a tu EC2, clona este repositorio y ejecuta:
```bash
git clone <TU_REPO_URL> ~/EV2_DO
cd ~/EV2_DO
chmod +x scripts/setup-ec2.sh scripts/deploy-ec2.sh
./scripts/setup-ec2.sh
```

### 2. Configurar Secrets en GitHub (`Settings > Secrets and variables > Actions`)
| Secret | Valor de ejemplo |
|---|---|
| `EC2_HOST` | IP pública o DNS de la instancia EC2 |
| `EC2_USER` | `ubuntu` |
| `EC2_SSH_KEY` | Contenido completo de tu llave privada `.pem` |
| `EC2_APP_DIR` | `/home/ubuntu/EV2_DO` |
| `OPENOBSERVE_URL` | `http://<EC2_PUBLIC_IP>:5080` |
| `ZO_ROOT_USER_EMAIL` | `admin@example.com` |
| `ZO_ROOT_USER_PASS` | `Complexpass#123` |
| `ZO_ORG` | `default` |

---

## Validación de Criterios de Aceptación

1. **Criterio 1 (Error intencional bloquea SSH y registra incidente):**
   - Cambia temporalmente en `frontend/public/index.html` el texto de `app-title` (o rompe `/health` en `backend/app/main.py`) y haz `git push` a `main`.
   - GitHub Actions detectará el fallo en `Playwright`/`pytest`, enviará un registro a `cicd_events` en OpenObserve con `status: "failed"` y `ssh_deploy_allowed: false`, y **omitirá el job `deploy`** bloqueando la conexión SSH hacia EC2.
2. **Criterio 2 (Commit válido despliega contenedores y registra evento):**
   - Revierte el error y haz `git push` a `main`.
   - Todas las suites aprueban, GitHub Actions se conecta por SSH a EC2, ejecuta `./scripts/deploy-ec2.sh` y registra el evento `event_type: "deployment"`, `status: "success"` en OpenObserve.
3. **Criterio 3 (Visualización simultánea en OpenObserve):**
   - Abre `http://<EC2_PUBLIC_IP>:5080` y crea el Dashboard usando los queries de `observability/openobserve-queries.md` (o importa `observability/openobserve-dashboards.json`).
   - Presiona **"Simular Latencia"** y **"Simular Error 500"** en la app web para ver en tiempo real trazas distribuidas (FastAPI + SQLAlchemy), métricas de latencia/errores, logs de `cicd_events` y gráficas de CPU, ancho de banda, temperatura y memoria RAM de EC2.
