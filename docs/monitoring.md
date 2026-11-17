# Bonus 3 — Minikube monitoring

Prepared for the existing `minikube` context; nothing here has been installed.
The assignment asks for service metrics. This adds HTTP count/latency and process
metrics alongside Kubernetes CPU, memory, replica, and Pod state metrics.

## Decisions

- Pin `prometheus-community/kube-prometheus-stack` to **93.3.1**, release and
  namespace **monitoring**. Values: `monitoring/values-minikube.yaml`.
- One Prometheus replica, 30-second scrapes/evaluation, six-hour retention,
  512MB block retention and 2Gi disk-backed emptyDir. Retention size excludes
  WAL/head; emptyDir is a capacity bound, not reserved disk. No PVCs. Data is
  lost when the Pod is replaced; disk pressure can evict it sooner.
- Grafana storage is ephemeral. Chart dashboards/datasource are provisioned;
  export local dashboard edits before restarting. Credentials come from an
  existing Kubernetes Secret, never a password in values or Git.
- Keep kubelet/cAdvisor (container CPU/memory), kube-state-metrics (Pod state,
  requests/limits, deployment/HPA state), node-exporter (node resources), API
  server/CoreDNS scrapes, default recording rules and Kubernetes dashboards.
- Disable Alertmanager because notification delivery is outside this metrics lab.
  Disable etcd (certificate configuration), scheduler/controller-manager
  (commonly loopback-only in Minikube), and kube-proxy (not needed for resource
  metrics). Disable their corresponding rule groups. Some remaining cluster
  alerts may be noisy in a single-node lab; inspect rather than treating all
  alerts as production incidents.
- Explicit requests/limits cover Prometheus, reloader, operator, Grafana and its
  sidecars, exporters and webhook patch jobs. Approximately 280m CPU / 768Mi
  steady memory requested on one node, in addition to existing workloads;
  limits total roughly 2.05 CPU / 2.2Gi. Allow extra capacity for startup, jobs,
  rolling updates, Jenkins agents and HPA scale-out. Check capacity first; do
  not reduce application requests or change HPA to make monitoring fit.
- Node-exporter uses chart host access to observe the Minikube node (the Docker
  node/container, not necessarily your physical host). The operator installs
  cluster-scoped CRDs/RBAC; a dedicated namespace is not a security boundary.
- No changes to Metrics Server, HPA, Jenkins, existing Service or Ingress.
  Prometheus does not replace the Metrics API used by HPA.

## Application metrics

`GET /metrics` uses pinned `prometheus-client`, exporting
`aui_http_requests_total{method,route,status}` and
`aui_http_request_duration_seconds{method,route}` plus Python/process metrics.
Route templates and a single `unmatched` label bound path cardinality; methods
are bounded, and query strings, bodies and headers are never metric labels.
Scrapes are excluded; probes are included. Latency measures response creation,
not network transfer. Unhandled exceptions escaping middleware are not counted;
this minimal lab instrumentation is not a complete availability/SLO system.
Counters reset per process/Pod; use `rate()` and aggregate across replicas.
The Docker command runs one worker. Multiple workers would require a reviewed
multiprocess metrics setup.

`monitoring/application.yaml` adds an internal metrics Service selecting the
existing app Pods and a ServiceMonitor in `monitoring` selecting that Service
in `devops`. Its `release: monitoring` label matches the Prometheus selector.
The extra Service avoids changing the application Service managed by Jenkins.

The endpoint uses the existing port 8000 and therefore is also reachable through
existing HTTPS prefix `/` ingress. It exposes operational metadata without
payloads/secrets; do not add sensitive labels. Prometheus and Grafana themselves
remain internal. A requirement to hide the app endpoint externally would need
an approved ingress restriction or separate metrics listener. No routing change
is included here.

## Offline review (no cluster mutations)

Run from the project root; Helm 3 and Python with PyYAML are required for checks.
The chart includes its dependencies. Review upstream
[versioned chart source](https://github.com/prometheus-community/helm-charts/tree/kube-prometheus-stack-93.3.1/charts/kube-prometheus-stack).

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update prometheus-community
helm pull prometheus-community/kube-prometheus-stack --version 93.3.1 --destination /tmp
helm lint /tmp/kube-prometheus-stack-93.3.1.tgz -f monitoring/values-minikube.yaml
helm template monitoring /tmp/kube-prometheus-stack-93.3.1.tgz \
  --namespace monitoring --kube-version 1.35.1 --include-crds \
  -f monitoring/values-minikube.yaml > /tmp/aui-monitoring-rendered.yaml
.venv/bin/python monitoring/validate.py /tmp/aui-monitoring-rendered.yaml
.venv/bin/python -B -m pytest -q -p no:cacheprovider
git diff --check
```

Inspect the rendered YAML and `monitoring/application.yaml`. Rendering validates
neither admission nor actual scrape connectivity. Confirm context/version and
available resources with these read-only commands before requesting installation:

```bash
kubectl --context=minikube get nodes -o wide
kubectl --context=minikube describe nodes
kubectl --context=minikube top nodes
kubectl --context=minikube get crds
helm list --kube-context minikube --all-namespaces
```

If another Prometheus operator/release owns the CRDs, stop and review coexistence
rather than taking ownership. Chart upgrades and CRD migrations need separate
review; do not substitute an unpinned chart.

## Later installation — explicit approval required

All following mutations are instructions only. Obtain approval before namespace,
Secret, Helm installation, image rollout, ServiceMonitor apply or cleanup.
No AWS resources are involved. Local monitoring consumes host CPU, RAM and disk.

Create the namespace and random Grafana credentials without committing or
printing the Secret. Run with shell tracing disabled. The user is `admin`;
use the generated password from the Secret for login. Remove temporary files
immediately; the Secret remains stored in Kubernetes (base64 is not encryption).

```bash
kubectl --context=minikube apply -f monitoring/namespace.yaml
MONITORING_SECRET_DIR=$(mktemp -d /tmp/aui-monitoring-secret.XXXXXX)
chmod 700 "$MONITORING_SECRET_DIR"
printf '%s' admin > "$MONITORING_SECRET_DIR/admin-user"
openssl rand -hex 32 | tr -d '\n' > "$MONITORING_SECRET_DIR/admin-password"
chmod 600 "$MONITORING_SECRET_DIR"/*
kubectl --context=minikube -n monitoring create secret generic monitoring-grafana-admin \
  --from-file=admin-user="$MONITORING_SECRET_DIR/admin-user" \
  --from-file=admin-password="$MONITORING_SECRET_DIR/admin-password"
rm -r "$MONITORING_SECRET_DIR"
helm install monitoring prometheus-community/kube-prometheus-stack --version 93.3.1 \
  --kube-context minikube --namespace monitoring \
  -f monitoring/values-minikube.yaml --wait --timeout 10m
kubectl --context=minikube wait --for=condition=Established \
  crd/servicemonitors.monitoring.coreos.com --timeout=120s
```

Helm `--wait` does not guarantee operator-created Prometheus Pods are ready.
If installation fails, inspect release status/events before retrying or cleaning
up; do not blindly run another install. Do not reuse existing Grafana credentials
or overwrite another release's Secret.

The deployed image must contain the new instrumentation. Use the existing CI/CD
pipeline to build/push/deploy a new immutable tag, or, for the existing local
`imagePullPolicy: Never` deployment only, approve and run the following. This
updates the image without writing replica counts, leaving HPA ownership intact.
Record the previous image first for rollback, and do not overlap a Jenkins rollout.

```bash
kubectl --context=minikube -n devops get deployment aui-devops \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
export AUI_MONITORING_TAG="metrics-$(date -u +%Y%m%d%H%M%S)"
docker build -t "aui-devops:$AUI_MONITORING_TAG" .
minikube -p minikube image load "aui-devops:$AUI_MONITORING_TAG"
kubectl --context=minikube -n devops set image deployment/aui-devops \
  "app=aui-devops:$AUI_MONITORING_TAG"
kubectl --context=minikube -n devops rollout status deployment/aui-devops --timeout=180s
kubectl --context=minikube apply -f monitoring/application.yaml
```

## Verification and access

```bash
kubectl --context=minikube -n monitoring get pods,services,servicemonitors,prometheus
kubectl --context=minikube -n monitoring rollout status deployment/monitoring-grafana --timeout=180s
kubectl --context=minikube -n monitoring rollout status \
  statefulset/prometheus-monitoring-kube-prometheus-prometheus --timeout=300s
kubectl --context=minikube -n devops get endpointslices \
  -l kubernetes.io/service-name=aui-devops-metrics
kubectl --context=minikube -n devops get hpa aui-devops
```

In separate terminals, keep these running. Bind to loopback only; internal HTTP
is accessed locally through the authenticated Kubernetes API tunnel. No ingress,
NodePort, public listener or external TLS endpoint is created for either UI.

```bash
kubectl --context=minikube -n monitoring port-forward --address=127.0.0.1 \
  service/monitoring-kube-prometheus-prometheus 9090:9090
kubectl --context=minikube -n monitoring port-forward --address=127.0.0.1 \
  service/monitoring-grafana 3000:80
```

Open <http://127.0.0.1:9090/targets> and <http://127.0.0.1:3000>.
Retrieve the password only in a private terminal (never record it in evidence):

```bash
kubectl --context=minikube -n monitoring get secret monitoring-grafana-admin \
  -o jsonpath='{.data.admin-password}' | base64 --decode
```

After at least two scrapes, app targets should be UP for each ready app Pod.
Use the Prometheus datasource in Grafana Explore with these queries:

```promql
up{namespace="devops",service="aui-devops-metrics"}
sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="devops",container="app"}[5m]))
sum by (pod) (container_memory_working_set_bytes{namespace="devops",container="app"})
kube_pod_status_phase{namespace="devops",phase="Running"} == 1
sum by (route,status) (rate(aui_http_requests_total{namespace="devops"}[5m]))
histogram_quantile(0.95, sum by (le,route) (rate(aui_http_request_duration_seconds_bucket{namespace="devops"}[5m])))
```

CPU is cores; memory is bytes. Generate ordinary app requests before querying
HTTP metrics; five-minute rate queries need multiple samples. Metrics may briefly
include terminating Pods during rollouts. In Grafana Dashboards browse/search
**Kubernetes / Compute Resources / Namespace (Pods)** and
**Kubernetes / Compute Resources / Pod**, selecting namespace `devops` and the
app Pod. **Node Exporter / Nodes** covers node resources. App metrics are available
in Explore; no custom dashboard import or external dashboard ID is required.
If a target is absent, inspect ServiceMonitor labels, namespaces, Service ports,
Endpointslices and Prometheus operator logs; if DOWN, inspect scrape errors,
image version, endpoint responses, TLS/auth and any NetworkPolicies.

## Cleanup — explicit approval required

Stop port-forwards with Ctrl+C. Remove only this bonus's application objects and
release, not application/HPA/Jenkins resources:

```bash
kubectl --context=minikube delete -f monitoring/application.yaml
helm uninstall monitoring --kube-context minikube --namespace monitoring --wait --timeout 5m
kubectl --context=minikube -n monitoring delete secret monitoring-grafana-admin
kubectl --context=minikube -n monitoring get all,configmaps,secrets
```

Helm retains CRDs; do not delete shared CRDs or cluster-scoped resources blindly.
Only if the namespace is confirmed dedicated and empty of unrelated resources,
approve and run `kubectl --context=minikube delete -f monitoring/namespace.yaml`.
Uninstalling loses ephemeral metrics/dashboards. Application instrumentation can
remain dormant; reverting the image is a separate approved rollout using the
previous recorded image, without changing replicas.

## Progress and acceptance checklist

- [x] Assignment, project instructions, app, Kubernetes and autoscaling docs inspected.
- [x] Pinned, resource-bounded internal stack and application ServiceMonitor prepared.
- [x] Helm lint and template passed for chart 93.3.1 / Kubernetes 1.35.1.
- [x] Offline YAML/render checks passed for 111 chart objects, selectors, named
  ports, exporters, storage, resources and absence of public services/PVCs.
- [x] 12 application tests passed, including existing endpoints, metrics parsing,
  count increments, validation errors, bounded labels and latency observations.
  One existing Starlette/AnyIO deprecation warning remains.
- [x] `git diff --check` passed. No cluster/AWS changes or Helm releases installed.
- [ ] After approval: ready stack, all application targets UP, CPU/memory/Pod
  queries populated, Grafana dashboards working, existing HPA still healthy.
- [ ] Capture timestamped targets, dashboard and query screenshots without secrets.

Checks recorded 2026-11-17. Tests required execution outside the filesystem
sandbox because TestClient stalled inside it. This is preparation evidence;
no successful live monitoring deployment or dashboard evidence is claimed.
