# Consultas y Configuración de Tableros en OpenObserve (RF-05, RF-06 y Criterio 3)

Accede a OpenObserve en `http://<EC2_PUBLIC_IP>:5080` con las credenciales de `.env` (`admin@example.com` / `Complexpass#123`).

---

## 1. Panel de Trazabilidad CI/CD (`cicd_events` - Logs SQL)

- **Stream**: `cicd_events` (Logs)
- **Consulta SQL**:
```sql
SELECT
  _timestamp,
  event_type,
  status,
  commit_short,
  branch,
  actor,
  pytest_status,
  jest_status,
  playwright_status,
  ssh_deploy_allowed,
  message
FROM cicd_events
ORDER BY _timestamp DESC
LIMIT 50
```

---

## 2. Monitoreo de Endpoints y Aplicación (OTLP Metrics & Logs)

- **Volumen de peticiones por segundo (RPS) por endpoint y statusCode** (PromQL):
  ```promql
  sum by (endpoint, statusCode) (rate(http_server_requests_total[1m]))
  ```
- **Latencia promedio por endpoint (ms)** (PromQL):
  ```promql
  sum by (endpoint) (rate(http_server_request_duration_ms_sum[1m]))
  / sum by (endpoint) (rate(http_server_request_duration_ms_count[1m]))
  ```
- **Tasa de errores HTTP (4xx / 5xx) por endpoint** (PromQL):
  ```promql
  sum by (endpoint, statusCode) (rate(http_server_errors_total[1m]))
  ```
- **Logs estructurados y excepciones** (Logs SQL en stream `default`):
  ```sql
  SELECT _timestamp, level, service_name, body, trace_id
  FROM "default"
  ORDER BY _timestamp DESC
  LIMIT 100
  ```
- **Trazas Distribuidas (Traces)**:
  - Ve al menú **Traces** → selecciona el stream `default` y servicio `taskflow-api`.
  - Podrás inspeccionar cada petición HTTP (`GET /api/tasks`, `POST /api/tasks`, `/api/simulate-slow`) junto con sus spans internos (`service.list_tasks`, `service.create_task`) y las consultas SQL ejecutadas contra PostgreSQL (`SELECT`, `INSERT`).

---

## 3. Monitoreo de Infraestructura EC2 (Dashboards PromQL)

- **Consumo de CPU (%)**:
  ```promql
  avg(system_cpu_utilization) * 100
  ```
- **Consumo de Memoria RAM (%)**:
  ```promql
  avg(system_memory_utilization{state="used"}) * 100
  ```
- **Ancho de Banda de Red (Bytes/s entrada y salida)**:
  ```promql
  sum by (direction) (rate(system_network_io[1m]))
  ```
- **Temperatura del Servidor (°C)**:
  ```promql
  avg by (sensor_mode) (system_temperature_celsius)
  ```
  > Nota: Si el hipervisor de AWS EC2 no expone sensores físicos en `/sys/class/thermal`, `host_temp_exporter.py` calcula automáticamente una estimación térmica calibrada a partir del uso real de CPU (`sensor_mode="ec2_thermal_estimate"`).
