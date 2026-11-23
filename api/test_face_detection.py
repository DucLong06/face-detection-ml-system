from fastapi.testclient import TestClient
from main import app
import os

client = TestClient(app)


def test_face_detection_endpoint():
    """
    Basic test to check if the face detection endpoint is working with a test image.
    Tests:
    1. Endpoint accessibility
    2. Response status code
    3. Response headers
    4. Response content type
    """
    # Path to test image
    current_dir = os.path.dirname(os.path.abspath(__file__))
    test_image_path = os.path.join(current_dir, "test_face.jpg")

    # Read test image
    with open(test_image_path, "rb") as image_file:
        image_bytes = image_file.read()

    # Send request to the endpoint
    response = client.post(
        "/detect/faces/image",
        files={"file": ("test_face.jpg", image_bytes, "image/jpeg")}
    )

    # Basic assertions
    assert response.status_code == 200, "API should return 200 OK"
    assert response.headers["content-type"] == "image/jpeg", "Response should be a JPEG image"
    assert "X-Total-Faces" in response.headers, "Response should include X-Total-Faces header"
    assert "X-Processing-Time" in response.headers, "Response should include X-Processing-Time header"

    # Print useful information
    print(f"Number of faces detected: {response.headers['X-Total-Faces']}")
    print(f"Processing time: {response.headers['X-Processing-Time']} seconds")


def test_face_detection_json_endpoint():
    """
    The JSON endpoint returns one box per detected face, inside the image bounds.
    """
    current_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(current_dir, "test_face.jpg"), "rb") as image_file:
        image_bytes = image_file.read()

    response = client.post(
        "/detect/faces",
        files={"file": ("test_face.jpg", image_bytes, "image/jpeg")}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_faces"] == len(body["boxes"])
    assert body["total_faces"] >= 1, "Test image contains faces"

    width, height = body["image"]["width"], body["image"]["height"]
    for box in body["boxes"]:
        assert 0 <= box["xmin"] < box["xmax"] <= width
        assert 0 <= box["ymin"] < box["ymax"] <= height
        assert 0.5 <= box["confidence"] <= 1.0
        assert isinstance(box["class_name"], str)


def test_health_endpoint():
    """
    Test the health check endpoint
    """
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def _sample(text: str, name: str) -> float:
    """Sum every sample of a metric family in a Prometheus text exposition."""
    total = 0.0
    for line in text.splitlines():
        if line.startswith(name + "{") or line.startswith(name + " "):
            total += float(line.rsplit(" ", 1)[1])
    return total


def test_metrics_endpoint():
    """
    /metrics exposes request and inference metrics, and they move with traffic.
    """
    before = client.get("/metrics")
    assert before.status_code == 200
    assert before.headers["content-type"].startswith("text/plain")

    current_dir = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(current_dir, "test_face.jpg"), "rb") as image_file:
        image_bytes = image_file.read()
    response = client.post(
        "/detect/faces",
        files={"file": ("test_face.jpg", image_bytes, "image/jpeg")}
    )
    faces = response.json()["total_faces"]
    client.get("/no-such-path")

    after = client.get("/metrics").text
    inference = "face_detection_inference_duration_seconds_count"
    assert _sample(after, inference) == _sample(before.text, inference) + 1
    confidence = "face_detection_confidence_count"
    assert _sample(after, confidence) == _sample(before.text, confidence) + faces
    assert 'handler="/detect/faces",method="POST",status="200"' in after
    assert 'handler="unmatched",method="GET",status="404"' in after
    # The scrape endpoint does not count itself.
    assert 'handler="/metrics"' not in after
