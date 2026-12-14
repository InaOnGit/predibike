"""Instrumentation Prometheus commune aux API (C11 / C20) : requêtes, latence, erreurs."""
from __future__ import annotations

import time

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from predibike.logging_config import get_logger

HTTP_REQUESTS = Counter("predibike_http_requests_total", "Requêtes HTTP", ["service", "method", "endpoint", "status"])
HTTP_LATENCY = Histogram(
    "predibike_http_request_duration_seconds", "Latence HTTP", ["service", "endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


def instrument(app: FastAPI, service: str) -> None:
    log = get_logger(f"predibike.{service}")

    @app.middleware("http")
    async def _metrics_middleware(request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            endpoint = getattr(route, "path", request.url.path)
            duration = time.perf_counter() - start
            if endpoint != "/metrics":
                HTTP_REQUESTS.labels(service, request.method, endpoint, str(status)).inc()
                HTTP_LATENCY.labels(service, endpoint).observe(duration)
                log.info(
                    f"{request.method} {endpoint} {status}",
                    extra={"endpoint": endpoint, "status_code": status, "duration_ms": round(duration * 1000, 1)},
                )

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
