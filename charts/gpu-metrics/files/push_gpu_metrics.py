"""Read GPU gauges with nvidia-smi and push them to a Prometheus Pushgateway.

The process only queries the driver, it never opens a compute context, so it
does not compete with training or serving workloads for GPU memory.
"""

import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

# nvidia-smi field -> (metric name, help text)
FIELDS = {
    "utilization.gpu": ("gpu_utilization_percent", "GPU utilisation."),
    "utilization.memory": (
        "gpu_memory_utilization_percent",
        "Share of time the GPU memory was being read or written.",
    ),
    "memory.used": ("gpu_memory_used_mebibytes", "GPU memory in use."),
    "memory.total": ("gpu_memory_total_mebibytes", "GPU memory installed."),
    "temperature.gpu": ("gpu_temperature_celsius", "GPU core temperature."),
    "power.draw": ("gpu_power_draw_watts", "GPU power draw."),
    "fan.speed": ("gpu_fan_speed_percent", "GPU fan speed."),
}
QUERY = ["index", "name"] + list(FIELDS)


def read_gpus(run=subprocess.run):
    """Return one dict per GPU, keyed by nvidia-smi field name."""
    out = run(
        [
            "nvidia-smi",
            "--query-gpu=" + ",".join(QUERY),
            "--format=csv,noheader,nounits",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    ).stdout
    gpus = []
    for line in out.strip().splitlines():
        cells = [c.strip() for c in line.split(",")]
        if len(cells) != len(QUERY):
            continue
        gpus.append(dict(zip(QUERY, cells)))
    return gpus


def _escape(value):
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def render(gpus):
    """Render the Prometheus text exposition format."""
    lines = [
        "# HELP gpu_info GPU inventory, value is always 1.",
        "# TYPE gpu_info gauge",
    ]
    for gpu in gpus:
        lines.append(
            'gpu_info{gpu="%s",name="%s"} 1'
            % (_escape(gpu["index"]), _escape(gpu["name"]))
        )
    for field, (metric, help_text) in FIELDS.items():
        samples = []
        for gpu in gpus:
            try:
                value = float(gpu[field])
            except ValueError:
                # Not every card reports every field ("[N/A]").
                continue
            samples.append('%s{gpu="%s"} %g' % (metric, _escape(gpu["index"]), value))
        if samples:
            lines.append("# HELP %s %s" % (metric, help_text))
            lines.append("# TYPE %s gauge" % metric)
            lines.extend(samples)
    return "\n".join(lines) + "\n"


def group_url(base, job, instance):
    return "%s/metrics/job/%s/instance/%s" % (base.rstrip("/"), job, instance)


def send(url, method, body=None):
    request = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        request.add_header("Content-Type", "text/plain; version=0.0.4")
    # Cluster-internal target: never go through an HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=10) as response:
        return response.status


def main():
    base = os.environ["PUSHGATEWAY_URL"]
    job = os.environ.get("PUSH_JOB", "gpu-metrics")
    instance = os.environ.get("PUSH_INSTANCE", "local")
    interval = float(os.environ.get("PUSH_INTERVAL_SECONDS", "15"))
    url = group_url(base, job, instance)

    stopping = []

    def stop(*_):
        stopping.append(True)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    while not stopping:
        try:
            send(url, "PUT", render(read_gpus()).encode())
        except (
            subprocess.SubprocessError,
            urllib.error.URLError,
            OSError,
        ) as exc:
            print("push failed: %r" % (exc,), file=sys.stderr, flush=True)
        deadline = time.monotonic() + interval
        while not stopping and time.monotonic() < deadline:
            time.sleep(0.5)

    # Drop the group so stale gauges do not linger after shutdown.
    try:
        send(url, "DELETE")
    except (urllib.error.URLError, OSError) as exc:
        print("cleanup failed: %r" % (exc,), file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
