"""Offline checks for rendered chart wiring; requires PyYAML (validation tool only)."""
import sys
from pathlib import Path

import yaml


class Loader(yaml.SafeLoader):
    pass


# Upstream CRD enums contain plain '='; PyYAML's YAML 1.1 resolver tags it specially.
Loader.add_constructor("tag:yaml.org,2002:value", lambda loader, node: node.value)
rendered = [d for d in yaml.load_all(Path(sys.argv[1]).read_text(), Loader=Loader) if d]
application = list(yaml.safe_load_all(Path("monitoring/application.yaml").read_text()))
assert not any(d["kind"] in {"Ingress", "PersistentVolumeClaim", "Alertmanager"} for d in rendered)
for obj in rendered:
    if obj["kind"] == "Service":
        assert obj["spec"].get("type", "ClusterIP") == "ClusterIP"
        assert not obj["spec"].get("externalIPs")
    if obj["kind"] in {"Deployment", "DaemonSet"}:
        for container in obj["spec"]["template"]["spec"]["containers"]:
            assert {"requests", "limits"} <= container["resources"].keys()
prom = next(d["spec"] for d in rendered if d["kind"] == "Prometheus")
assert prom["retention"] == "6h" and prom["storage"]["emptyDir"]["sizeLimit"] == "2Gi"
service, monitor = application
assert all(monitor["metadata"]["labels"].get(k) == v for k, v in prom["serviceMonitorSelector"]["matchLabels"].items())
assert monitor["metadata"]["namespace"] == prom["serviceMonitorNamespaceSelector"]["matchLabels"]["kubernetes.io/metadata.name"]
assert service["metadata"]["namespace"] in monitor["spec"]["namespaceSelector"]["matchNames"]
assert all(service["metadata"]["labels"].get(k) == v for k, v in monitor["spec"]["selector"]["matchLabels"].items())
deployment = yaml.safe_load(Path("kubernetes/deployment.yaml").read_text())
assert service["spec"]["selector"] == deployment["spec"]["template"]["metadata"]["labels"]
assert monitor["spec"]["endpoints"][0]["port"] == service["spec"]["ports"][0]["name"]
assert service["spec"]["ports"][0]["targetPort"] in {p["name"] for p in deployment["spec"]["template"]["spec"]["containers"][0]["ports"]}
monitors = [d for d in rendered if d["kind"] == "ServiceMonitor"]
assert any(any(e.get("path") == "/metrics/cadvisor" for e in d["spec"]["endpoints"]) for d in monitors)
assert any("kube-state-metrics" in d["metadata"]["name"] for d in monitors)
assert any("node-exporter" in d["metadata"]["name"] for d in monitors)
assert not any(d["kind"] == "Secret" and "grafana" in d["metadata"]["name"] for d in rendered)
print(f"PASS: {len(rendered)} chart objects; internal services, resources, storage, exporters and application selectors")
