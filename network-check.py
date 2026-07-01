import asyncio
import logging
import os
import time
from prometheus_client import CollectorRegistry, Gauge, start_http_server
import requests
from kubernetes import client, config

config.load_incluster_config()

NAMESPACE = os.environ.get('NAMESPACE', 'network-check')
CURRENT_POD_NAME = os.environ.get('POD_NAME', 'network-check')
CURRENT_POD_NODE = os.environ.get('NODE_NAME', 'network-check')
METRICS_PORT = int(os.environ.get('METRICS_PORT', '8000'))
NETWORK_LATENCY_METRIC = os.environ.get('NETWORK_LATENCY_METRIC', 'k8s_network_latency')
NETWORK_AVAILABLE_METRIC = os.environ.get('NETWORK_AVAILABLE_METRIC', 'k8s_network_available')

LOGGER = logging.getLogger("network-checker")
LOGGER.setLevel(logging.DEBUG)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
LOGGER.addHandler(handler)

v1 = client.CoreV1Api()

registry = CollectorRegistry()
network_latency = Gauge(NETWORK_LATENCY_METRIC, 'Network latency', ['from', 'to'], registry=registry)
network_available = Gauge(NETWORK_AVAILABLE_METRIC, 'Network available', ['from', 'to'], registry=registry)

HOSTNAMES = []

async def update_hostnames():
    while True:
        pods = v1.list_namespaced_pod(NAMESPACE, label_selector='name=network-check').items
        hostnames = []
        for pod in pods:
            if pod.metadata.name == CURRENT_POD_NAME:
                continue
            is_ready = any(
                c.type == "Ready" and c.status == "True"
                for c in (pod.status.conditions or [])
            )
            if is_ready and pod.status.pod_ip and pod.spec.node_name:
                hostnames.append({
                    "node": pod.spec.node_name,
                    "pod": pod.metadata.name,
                    "ip": pod.status.pod_ip
                })
            else:
                LOGGER.debug(f"skipping {pod.metadata.name}: ready={is_ready}")
        if hostnames != HOSTNAMES:
            LOGGER.info(f'target hosts: {len(hostnames)} ready pods')
            HOSTNAMES.clear()
            HOSTNAMES.extend(hostnames)
        await asyncio.sleep(5)

async def test_connection(hostname):
    node_to = hostname['node']
    try:
        start = time.perf_counter()
        response = requests.get(f"http://{hostname['ip']}:8080", timeout=3)
        latency_ms = (time.perf_counter() - start) * 1000
        LOGGER.info(f"{CURRENT_POD_NODE} to {node_to}: {latency_ms:.2f}ms")
        network_latency.labels(CURRENT_POD_NODE, node_to).set(latency_ms)
        network_available.labels(CURRENT_POD_NODE, node_to).set(1)
    except Exception as e:
        LOGGER.error(f"{CURRENT_POD_NODE} to {node_to}: {type(e).name}")
        network_available.labels(CURRENT_POD_NODE, node_to).set(0)

async def periodic():
    await asyncio.sleep(10)
    LOGGER.info("Starting network checks.")
    while True:
        if HOSTNAMES:
            await asyncio.gather(*[test_connection(h) for h in HOSTNAMES])
        else:
            LOGGER.debug("No targets yet")
        await asyncio.sleep(5)

async def main():
    LOGGER.info(f"ыtarting metrics server on port {METRICS_PORT}")
    start_http_server(METRICS_PORT, registry=registry)
    LOGGER.info(f"Pod: {CURRENT_POD_NAME}, Hode: {CURRENT_POD_NODE}")
    await asyncio.gather(periodic(), update_hostnames())

if name == "main":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        LOGGER.info("Virubilsy, ShutDown...")