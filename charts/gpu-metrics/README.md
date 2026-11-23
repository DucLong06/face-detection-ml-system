# gpu-metrics

Reads GPU gauges with `nvidia-smi` every few seconds and pushes them to a
Prometheus Pushgateway. Meant for cards or drivers that the DCGM exporter
does not cover.

- Runs under the `nvidia` RuntimeClass with the `utility` driver capability
  only. It does not request a GPU resource and never opens a compute
  context, so it can run next to a training or serving workload.
- Metrics: `gpu_info`, `gpu_utilization_percent`,
  `gpu_memory_utilization_percent`, `gpu_memory_used_mebibytes`,
  `gpu_memory_total_mebibytes`, `gpu_temperature_celsius`,
  `gpu_power_draw_watts`, `gpu_fan_speed_percent`, all labelled with `gpu`
  (device index). Fields a card does not report are skipped.
- On shutdown the push group is deleted, so stale gauges do not linger.
- Alert rules (`rules.enabled`): `GpuMetricsStale`, `GpuTemperatureHigh`,
  `GpuMemoryAlmostFull`.

```bash
helm install gpu-metrics charts/gpu-metrics -n observability \
  --set pushgateway.url=http://pushgateway:9091
```
