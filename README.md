# network_check

`network_check` is a Kubernetes network probe that checks connectivity between pods and exposes metrics for VictoriaMetrics.

## What this script does

The app runs in each pod (usually as a DaemonSet/ReplicaSet) and:

- fetches other pods with label `name=network-check` in the configured namespace;
- skips the current pod;
- sends periodic HTTP requests to `http://<pod_ip>:8080`;
- measures latency and availability;
- exposes metrics on `/metrics`.

## How it works

1. Loads in-cluster Kubernetes config via `config.load_incluster_config()`.
2. Starts a metrics HTTP server on `METRICS_PORT` (default: `8000`).
3. Background coroutine `update_hostnames()` runs every 5 seconds:
   - lists pods in `NAMESPACE`;
   - keeps only `Ready=True` pods with valid `pod_ip` and `node_name`;
   - updates shared target list `HOSTNAMES`.
4. Coroutine `periodic()`:
   - waits 10 seconds after startup;
   - every 5 seconds runs `test_connection()` in parallel for each target.
5. `test_connection()`:
   - performs `GET http://<ip>:8080` with `timeout=3`;
   - calculates latency in milliseconds;
   - updates metrics:
     - latency value;
     - availability (`1` on success, `0` on error).

## Metrics

- `k8s_network_latency{from="<node>", to="<node>"}` - network latency in ms.
- `k8s_network_available{from="<node>", to="<node>"}` - network availability (`1`/`0`).

Metric names can be overridden with environment variables.

## VictoriaMetrics note

This app does not push data directly to Prometheus.  
It exposes metrics in Prometheus format, and they are intended to be scraped by VictoriaMetrics (for example, via `vmagent`).

## Environment variables

- `NAMESPACE` (default: `network-check`) - namespace for pod discovery.
- `POD_NAME` (default: `network-check`) - current pod name.
- `NODE_NAME` (default: `network-check`) - current node name.
- `METRICS_PORT` (default: `8000`) - `/metrics` port.
- `NETWORK_LATENCY_METRIC` (default: `k8s_network_latency`) - latency metric name.
- `NETWORK_AVAILABLE_METRIC` (default: `k8s_network_available`) - availability metric name.

## Dependencies

See `requirements.txt`:

- `prometheus-client`
- `requests`
- `kubernetes`

## Docker

In `Dockerfile`, the container:

- installs dependencies;
- copies `network-check.py`;
- starts the script as entrypoint: `python3 /app/network-check.py`.
