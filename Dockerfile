FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    YOLO_CONFIG_DIR=/tmp/Ultralytics

# Shared libraries needed by OpenCV
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Copy application code and models
COPY api/ /app/api
COPY models/ /app/models/

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app/api

# Test image: docker build --target test -t face-detection:test .
FROM base AS test
COPY requirements-dev.txt /tmp/requirements-dev.txt
RUN pip install --no-cache-dir -r /tmp/requirements-dev.txt
USER 10001
CMD ["pytest", "-v", "-p", "no:cacheprovider"]

# Runtime image (default target)
FROM base AS runtime
USER 10001
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
