"""OpenTelemetry (Traces, Metrics, Logs) setup and structured logging."""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from sqlalchemy.engine import Engine


class StructuredJsonFormatter(logging.Formatter):
    """Format log records as structured JSON correlated with active OTel trace context."""

    def format(self, record: logging.LogRecord) -> str:
        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        trace_id = format(ctx.trace_id, "032x") if ctx and ctx.is_valid else None
        span_id = format(ctx.span_id, "016x") if ctx and ctx.is_valid else None

        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "service": os.getenv("OTEL_SERVICE_NAME", "taskflow-api"),
            "environment": os.getenv("APP_ENV", "development"),
            "message": record.getMessage(),
            "trace_id": trace_id,
            "span_id": span_id,
        }

        for extra_key in ("endpoint", "method", "statusCode", "duration_ms"):
            if hasattr(record, extra_key):
                payload[extra_key] = getattr(record, extra_key)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


class AppTelemetry:
    """Holds OpenTelemetry instruments for application endpoint metrics."""

    def __init__(self) -> None:
        meter = metrics.get_meter("taskflow.http")
        self.request_counter = meter.create_counter(
            name="http_server_requests_total",
            description="Total HTTP requests processed per endpoint and statusCode",
            unit="1",
        )
        self.error_counter = meter.create_counter(
            name="http_server_errors_total",
            description="Total HTTP 4xx/5xx error responses per endpoint and statusCode",
            unit="1",
        )
        self.latency_histogram = meter.create_histogram(
            name="http_server_request_duration_ms",
            description="HTTP request latency in milliseconds per endpoint",
            unit="ms",
        )


def configure_telemetry(app: FastAPI, db_engine: Optional[Engine] = None) -> AppTelemetry:
    """Configure OTLP Traces, Metrics, Logs and instrument FastAPI & SQLAlchemy."""
    service_name = os.getenv("OTEL_SERVICE_NAME", "taskflow-api")
    environment = os.getenv("APP_ENV", "development")
    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4318").rstrip("/")
    otel_enabled = os.getenv("OTEL_ENABLED", "true").lower() == "true"

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    if not any(isinstance(h, logging.StreamHandler) for h in root_logger.handlers):
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(StructuredJsonFormatter())
        root_logger.addHandler(stream_handler)

    if otel_enabled:
        resource = Resource.create(
            {
                "service.name": service_name,
                "service.version": "1.0.0",
                "deployment.environment": environment,
            }
        )

        # 1. Traces
        tracer_provider = TracerProvider(resource=resource)
        span_exporter = OTLPSpanExporter(endpoint=f"{otlp_endpoint}/v1/traces")
        tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
        trace.set_tracer_provider(tracer_provider)

        # 2. Metrics
        metric_exporter = OTLPMetricExporter(endpoint=f"{otlp_endpoint}/v1/metrics")
        metric_reader = PeriodicExportingMetricReader(
            metric_exporter,
            export_interval_millis=10000,
        )
        meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
        metrics.set_meter_provider(meter_provider)

        # 3. Logs
        logger_provider = LoggerProvider(resource=resource)
        log_exporter = OTLPLogExporter(endpoint=f"{otlp_endpoint}/v1/logs")
        logger_provider.add_log_record_processor(BatchLogRecordProcessor(log_exporter))
        set_logger_provider(logger_provider)

        otel_log_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
        root_logger.addHandler(otel_log_handler)

        FastAPIInstrumentor.instrument_app(app, excluded_urls="health")
        if db_engine is not None:
            SQLAlchemyInstrumentor().instrument(engine=db_engine, enable_commenter=True)

    return AppTelemetry()
