"""Prometheus metrics for the serving API."""
import time

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests by route template, method and status code.",
    ["handler", "method", "status"],
)
HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency by route template and method.",
    ["handler", "method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
INFERENCE_DURATION = Histogram(
    "face_detection_inference_duration_seconds",
    "Model inference time per image.",
    buckets=(0.01, 0.02, 0.04, 0.06, 0.08, 0.1, 0.15, 0.25, 0.5, 1.0, 2.5),
)
FACES_PER_IMAGE = Histogram(
    "face_detection_faces_per_image",
    "Number of faces detected per image.",
    buckets=(0, 1, 2, 3, 5, 10, 20, 50),
)
CONFIDENCE = Histogram(
    "face_detection_confidence",
    "Confidence of each detected face.",
    buckets=(0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0),
)

# Paths that are not worth a time series of their own.
_SKIPPED_PATHS = {"/metrics"}


def observe_detections(seconds: float, confidences) -> None:
    """Record one inference call and the faces it returned."""
    confidences = list(confidences)
    INFERENCE_DURATION.observe(seconds)
    FACES_PER_IMAGE.observe(len(confidences))
    for value in confidences:
        CONFIDENCE.observe(float(value))


def setup_metrics(app: FastAPI) -> None:
    """Add request metrics middleware and the /metrics endpoint."""

    @app.middleware("http")
    async def record_request(request: Request, call_next):
        if request.url.path in _SKIPPED_PATHS:
            return await call_next(request)

        start = time.perf_counter()
        status = "500"
        try:
            response = await call_next(request)
            status = str(response.status_code)
            return response
        finally:
            # The route template keeps label cardinality bounded; requests
            # that match no route share a single label value.
            route = request.scope.get("route")
            handler = getattr(route, "path", "unmatched")
            HTTP_REQUESTS.labels(handler, request.method, status).inc()
            HTTP_DURATION.labels(handler, request.method).observe(
                time.perf_counter() - start
            )

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
