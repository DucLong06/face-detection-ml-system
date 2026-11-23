from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, File
import uvicorn
from my_yolo import (
    convert_bytes_to_image,
    convert_image_to_bytes,
    detect_faces_in_image,
    draw_detection_boxes
)
import time
import os
from opentelemetry import trace
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from loguru import logger
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from starlette.types import ASGIApp
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from metrics import observe_detections, setup_metrics

# Initialize FastAPI app
app = FastAPI()

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Tracing is OTLP only. The collector endpoint comes from the environment:
# OTEL_EXPORTER_OTLP_ENDPOINT (standard) or OTLP_GRPC_ENDPOINT (legacy name).
# With neither set, spans are created but not exported.
OTLP_ENDPOINT = (
    os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
    or os.environ.get("OTLP_GRPC_ENDPOINT")
)
OTLP_INSECURE = os.environ.get("OTEL_EXPORTER_OTLP_INSECURE", "true").lower() == "true"
SERVICE = os.environ.get("OTEL_SERVICE_NAME", "face-detection")


def setup_tracing(app: ASGIApp, log_correlation: bool = True) -> None:
    try:
        tracer = TracerProvider(
            resource=Resource.create({SERVICE_NAME: SERVICE}),
            sampler=ALWAYS_ON
        )
        trace.set_tracer_provider(tracer)

        if OTLP_ENDPOINT:
            exporter = OTLPSpanExporter(endpoint=OTLP_ENDPOINT, insecure=OTLP_INSECURE)
            tracer.add_span_processor(BatchSpanProcessor(exporter))
            logger.info(f"OTLP trace export enabled, endpoint: {OTLP_ENDPOINT}")
        else:
            logger.info("No OTLP endpoint configured, trace export disabled")

        if log_correlation:
            LoggingInstrumentor().instrument(set_logging_format=True)
        FastAPIInstrumentor.instrument_app(app, tracer_provider=tracer)
        logger.info("Tracing instrumentation completed successfully")
    except Exception as e:
        logger.error(f"Failed to set up tracing instrumentation: {str(e)}")
        raise  # Re-raise the exception to make setup failures visible


setup_tracing(app)
setup_metrics(app)


def run_inference(image):
    """Run the detector and record inference metrics."""
    start = time.perf_counter()
    predictions = detect_faces_in_image(image)
    observe_detections(time.perf_counter() - start, predictions["confidence"])
    return predictions


@app.get('/health')
async def check_health():
    return {'status': 'healthy'}


@app.post("/detect/faces")
async def detect_faces_json(file: bytes = File(...)):
    """Return detections as JSON (pixel coordinates of the input image)."""
    start_time = time.time()

    input_image = convert_bytes_to_image(file)
    predictions = run_inference(input_image)

    boxes = [
        {
            "xmin": float(row.xmin),
            "ymin": float(row.ymin),
            "xmax": float(row.xmax),
            "ymax": float(row.ymax),
            "confidence": float(row.confidence),
            "class_id": int(row.class_id),
            "class_name": str(row.class_name),
        }
        for row in predictions.itertuples(index=False)
    ]
    execution_time = time.time() - start_time
    logger.info(f"Processing time: {execution_time:.2f} seconds")

    return {
        "total_faces": len(boxes),
        "image": {"width": input_image.width, "height": input_image.height},
        "boxes": boxes,
        "processing_time": round(execution_time, 3),
    }


@app.post("/detect/faces/image")
async def detect_faces_image(file: bytes = File(...)):
    start_time = time.time()

    input_image = convert_bytes_to_image(file)
    predictions = run_inference(input_image)
    annotated_image = draw_detection_boxes(
        image=input_image,
        detections=predictions
    )
    image_bytes = convert_image_to_bytes(annotated_image)

    execution_time = time.time() - start_time
    logger.info(f"Processing time: {execution_time:.2f} seconds")

    return StreamingResponse(
        content=image_bytes,
        media_type="image/jpeg",
        headers={
            "X-Total-Faces": str(len(predictions)),
            "X-Processing-Time": f"{execution_time:.2f}"
        }
    )
