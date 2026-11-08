# AUI DevOps practice application

A minimal FastAPI application for practicing DevOps workflows. Requires Python
3.10 or newer. Run the following commands from the project root.

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Visit http://127.0.0.1:8000. Interactive API documentation is available at
http://127.0.0.1:8000/docs. The local development server uses HTTP on loopback;
HTTPS configuration for deployment is a future infrastructure task.

| Endpoint | Response |
| --- | --- |
| `GET /` | `{"message": "Welcome to the AUI DevOps application!"}` |
| `GET /healthcheck` | `{"status": "ok"}` |
| `GET /version` | `{"version": "0.1.0"}` |
| `POST /echo` | The submitted JSON payload |

```bash
curl -X POST http://127.0.0.1:8000/echo \
  -H 'Content-Type: application/json' \
  -d '{"message": "hello"}'
```

The application version is defined in `app/main.py`. Direct dependencies are
pinned in `requirements.txt`; pytest and HTTPX support endpoint testing.

## Test

```bash
python -m pytest -q
```

Tests exercise all endpoints, JSON round trips, and invalid JSON rejection.

## Docker

Build the image from the project root:

```bash
docker build -t aui-devops:local .
docker run --rm --name aui-devops-local \
  --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  -p 127.0.0.1:8000:8000 aui-devops:local
```

Use the endpoint examples above to test it, then stop it with Ctrl+C.
The HTTP binding is restricted to local development on loopback. Deployment
must provide HTTPS through a later ingress/TLS configuration before public access.

The image runs Uvicorn without reload as UID/GID 10001, keeps application code
root-owned, and installs only `requirements-runtime.txt`. The existing
`requirements.txt` includes those runtime dependencies plus test dependencies.
The build context allows only the Dockerfile, runtime requirements, and application
Python files, excluding credentials, Git history, tests, and local environments.
A Docker health check calls `/healthcheck`; Kubernetes probes will be configured
separately in the deployment manifests.

`/app/injected` is reserved for the later file-injection pipeline. With a read-only
root filesystem it will require a writable volume mounted there. Injected Pod files
are ephemeral; production alternatives include ConfigMaps, Secrets, and persistent
volumes according to the data's sensitivity and lifetime.

Reproducibility limitation: direct dependencies are pinned, but transitive packages
and the `python:3.12-slim` base tag can change. Lock dependencies and pin a reviewed
base-image digest before final submission, with a process for security updates.

## Kubernetes on Minikube

The four manifests in `kubernetes/` create namespace `devops`, a two-replica
Deployment, an internal ClusterIP Service on port 8000, and a TLS Ingress for
`aui-devops.test`. The image is the existing `aui-devops:local`; `imagePullPolicy:
Never` prevents registry pulls. No application or Dockerfile changes are needed.

Each Pod requests 100m CPU / 64Mi memory and is limited to 500m CPU / 256Mi.
Startup, readiness, and liveness probes use `/healthcheck`. Pods run as UID/GID
10001 with a read-only root filesystem, RuntimeDefault seccomp, all capabilities
dropped, no privilege escalation, and no service-account token mounted. Rolling
updates allow one extra Pod and no unavailable Pods. Two replicas help during
Pod restarts but do not protect against failure of a single Minikube/K3s node.
Allow capacity for three application Pods during updates, plus cluster components.
No writable injection volume is added at this stage; the future injection pipeline
must add one at `/app/injected`. Pod-local files are ephemeral; use ConfigMaps,
Secrets, or persistent volumes in production according to sensitivity and lifetime.

### Prepare and deploy — only after explicit approval

**These commands are instructions, not executed deployment steps.** Obtain approval
before starting/configuring Minikube, installing the controller, creating the TLS
Secret, or applying manifests. Use a dedicated profile/context to avoid AWS.
Prerequisites: Docker with `aui-devops:local`, Minikube, kubectl, Helm 3, OpenSSL,
and internet access for cluster/controller images. Run from the project root.

```bash
docker image inspect aui-devops:local --format '{{.Id}}'
minikube start -p aui-local --driver=docker --cpus=2 --memory=4096
kubectl --context=aui-local get nodes
minikube -p aui-local image load aui-devops:local
kubectl --context=aui-local apply -f kubernetes/namespace.yaml
```

Use Traefik with only HTTPS exposed and its dashboard disabled. The Minikube
ingress-nginx addon is avoided because [ingress-nginx was retired in March
2026](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
The separate `kubernetes/minikube/traefik-values.yaml` is Helm configuration;
do not pass it to `kubectl apply`. Chart 42.3.0 is pinned for reproducibility.
See the [Traefik installation documentation](https://doc.traefik.io/traefik/setup/kubernetes/).

```bash
helm repo add traefik https://traefik.github.io/charts
helm repo update traefik
helm install traefik traefik/traefik --version 42.3.0 \
  --kube-context aui-local --namespace traefik --create-namespace \
  --skip-crds -f kubernetes/minikube/traefik-values.yaml --wait --timeout 180s
```

Create a short-lived self-signed local certificate outside the repository. The
certificate includes a DNS SAN; clients below trust it explicitly with `--cacert`.
Never commit the private key or generated Secret YAML. For public AWS deployment,
replace this certificate with a trusted, automatically renewed certificate.

```bash
TLS_DIR=$(mktemp -d /tmp/aui-local-tls.XXXXXX)
chmod 700 "$TLS_DIR"
openssl req -x509 -nodes -newkey rsa:2048 -days 30 \
  -keyout "$TLS_DIR/tls.key" -out "$TLS_DIR/tls.crt" \
  -subj '/CN=aui-devops.test' -addext 'subjectAltName=DNS:aui-devops.test'
kubectl --context=aui-local -n devops create secret tls aui-devops-tls \
  --cert="$TLS_DIR/tls.crt" --key="$TLS_DIR/tls.key"
kubectl --context=aui-local apply -f kubernetes/deployment.yaml \
  -f kubernetes/service.yaml -f kubernetes/ingress.yaml
kubectl --context=aui-local -n devops rollout status deployment/aui-devops --timeout=120s
```

### Verify after deployment

```bash
kubectl --context=aui-local -n devops get deployment,pods,service,ingress
kubectl --context=aui-local -n devops get endpointslices \
  -l kubernetes.io/service-name=aui-devops
kubectl --context=aui-local -n traefik get service traefik
kubectl --context=aui-local -n traefik port-forward \
  --address=127.0.0.1 service/traefik 8443:443
```

Expect Deployment `READY 2/2`, two ready Pods, and two ready application endpoints.
The controller Service should expose only port 443. Keep port-forward running;
it reaches the HTTPS Ingress through loopback without driver-specific routing,
DNS edits, NodePorts, or `minikube tunnel`. In another terminal, set `TLS_DIR` to
the directory printed by `echo "$TLS_DIR"` in the certificate-creation terminal:

```bash
export TLS_DIR=/tmp/aui-local-tls.REPLACE_ME
curl --fail --cacert "$TLS_DIR/tls.crt" \
  --resolve aui-devops.test:8443:127.0.0.1 https://aui-devops.test:8443/
curl --fail --cacert "$TLS_DIR/tls.crt" \
  --resolve aui-devops.test:8443:127.0.0.1 https://aui-devops.test:8443/healthcheck
curl --fail --cacert "$TLS_DIR/tls.crt" \
  --resolve aui-devops.test:8443:127.0.0.1 https://aui-devops.test:8443/version
curl --fail --cacert "$TLS_DIR/tls.crt" \
  --resolve aui-devops.test:8443:127.0.0.1 https://aui-devops.test:8443/echo \
  -H 'Content-Type: application/json' -d '{"message":"hello"}'
```

Expect the welcome message, `{"status":"ok"}`, `{"version":"0.1.0"}`, and
the echoed payload. `/docs` provides interactive API documentation. External
traffic terminates TLS at Traefik; Service traffic and kubelet probes use internal
HTTP. There is no HTTP application route on the controller's `web` entrypoint.
For failures, inspect `kubectl --context=aui-local -n devops describe pods`,
`kubectl --context=aui-local -n devops logs deployment/aui-devops`, and namespace
events. `ErrImageNeverPull` means the image must be loaded onto the node;
certificate errors require checking SAN, Secret, expiry, and the trusted CRT path.

### Reuse on AWS/K3s

Keep the Namespace, selectors, Service, probes, resources, and security settings.
Replace the local image with a private Docker Hub image/tag (prefer a digest),
change pull policy to `IfNotPresent`, and configure a namespace-scoped registry
pull Secret without storing credentials in Git. Replace the Ingress hostname and
TLS Secret with the approved public DNS name and trusted certificate. The
Traefik-specific HTTPS annotations are documented in the [Ingress reference](https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/ingress/).
K3s bootstrap currently disables bundled Traefik; installing an ingress controller
is a separate approved step. The local ClusterIP controller values are for
loopback testing; AWS needs an approved 443-only exposure configuration. Do not
apply these local image/TLS settings to AWS unchanged.

### Validation record

Local checks on 2026-11-03:

- All four application YAML files parsed successfully with PyYAML 6.0.3 and
  passed JSON Schema validation with jsonschema 4.26.0 against the strict,
  standalone [Kubernetes v1.36.0 schemas](https://github.com/yannh/kubernetes-json-schema/tree/master/v1.36.0-standalone-strict).
- Cross-resource checks passed for namespaces, selectors, named ports, Ingress
  backend/TLS hostname, two replicas, probe paths, local image policy, and security.
- `helm lint /tmp/aui-traefik-chart.tgz -f kubernetes/minikube/traefik-values.yaml`
  passed for downloaded chart 42.3.0. `helm template` passed; the rendered controller
  Service is ClusterIP with only TCP 443, and no CRDs are rendered.
- `docker image inspect aui-devops:local` confirmed the existing image, ID
  `sha256:60ebf9835031c6787afb16c9fc2c0dc00c47dee6b7f3645c953dea40daa54292`.
- `git diff --check` passed. The application, Dockerfile, and Terraform were unchanged.

Validation tools, downloaded chart, and schemas were kept in `/tmp`. To repeat
strict application schema checks with an installed kubeconform CLI:

```bash
kubeconform -strict -summary -kubernetes-version 1.36.0 \
  kubernetes/namespace.yaml kubernetes/deployment.yaml \
  kubernetes/service.yaml kubernetes/ingress.yaml
```

This equivalent kubeconform command is provided for convenience; it was not run
here. Schema validation does not exercise admission policies or runtime behavior.
No Minikube setup, Kubernetes mutations, Helm installation, AWS changes, or
Terraform apply were executed. Live rollout, two ready replicas, probe behavior,
HTTPS responses, and REST API evidence remain pending deployment approval.

### Approved local deployment — 2026-11-05

Deployment and endpoint verification passed on the existing `minikube` profile
and context (Kubernetes v1.35.1). This profile was stopped and was restarted;
its unrelated workloads and existing ingress-nginx addon were left unchanged.
All Kubernetes/Helm commands explicitly selected `minikube`. The commands above
use `aui-local` for a separate fresh profile; substitute `minikube` to administer
this verified deployment.

- Deployment: 2/2 available; both application Pods Running, Ready, zero restarts.
- Service: ClusterIP `10.96.153.23:8000`, two ready endpoints.
- Traefik: chart 42.3.0 / v3.7.17, release revision 2, Ready; its ClusterIP
  Service exposes only TCP 443. Local values disable public-address publication
  because there is no public ingress address. This resolves the initial status
  update error caused by watching only `devops` while trying to read the
  controller Service in `traefik`. An empty Ingress ADDRESS is expected here;
  the Ingress list's generic `80,443` display does not describe exposed Service ports.
- Service DNS tests from an application Pod: `GET /`, `/healthcheck`, `/version`,
  and `POST /echo` all returned HTTP 200 with the expected JSON.
- The same four tests passed through Traefik over HTTPS, with certificate-chain
  and hostname verification enabled. Plain HTTP on the forwarded port returned
  Traefik 404 instead of reaching the application. An initial negative test
  incorrectly expected 400; the observed 404 behavior was verified explicitly.
- No warning events were present in `devops` at final inspection. Traefik emits
  default configuration advisories for encoded paths and header aliases; the
  earlier status-publication error is resolved. Application endpoints passed.

The local self-signed certificate is valid until **2026-12-05 08:52:02 UTC**,
with SAN `aui-devops.test`; key/certificate files remain outside Git in
`/tmp/aui-local-tls.bdaZfF`. They are temporary and may disappear after cleanup
or reboot. No system/browser trust-store changes were made.

The loopback port-forward was left running for local access. If it stops, run:

```bash
kubectl --context=minikube -n traefik port-forward \
  --address=127.0.0.1 service/traefik 8443:443
```

In another terminal:

```bash
curl --fail --noproxy '*' --cacert /tmp/aui-local-tls.bdaZfF/tls.crt \
  --resolve aui-devops.test:8443:127.0.0.1 \
  https://aui-devops.test:8443/healthcheck
```

Executed deployment operations: `minikube start -p minikube`,
`minikube -p minikube image load aui-devops:local`, namespace apply, Helm install
from the previously downloaded chart, OpenSSL certificate generation, TLS Secret
creation, application manifest apply, and rollout verification. A Helm upgrade
applied the small `publishedService.enabled: false` correction using the same
chart and prepared values. Checks used `kubectl get`, logs/events, in-Pod Python
requests through Service DNS, and curl assertions through the HTTPS port-forward.
An initial Service test script used `Request.method` instead of `get_method()`;
it was corrected and all four assertions passed on rerun.

AWS resources, Terraform, application source, and Dockerfile were unchanged.
No commits or pushes were performed. Screenshots and AWS deployment evidence
remain outstanding.

## Requirements checklist

- [x] Welcome, healthcheck, version, and echo endpoints
- [x] Automated endpoint tests
- [x] Dependency file and local setup instructions
- [x] Dockerfile, restricted build context, and local container verification
- [x] Local Kubernetes manifests and Minikube deployment procedure
- [x] Terraform configuration (AWS provisioning deferred)
- [x] Local Kubernetes rollout, Service, and HTTPS endpoint verification
- [ ] Jenkins pipelines
- [ ] HTTPS deployment and submission evidence

## Decisions and progress

- Provider: AWS, confirmed by the user; use the existing FastAPI application.
- Cost approach: implement and validate locally before provisioning cloud resources.
- Docker stage: application source unchanged; runtime and test requirements separated.
- Cloud provisioning remains deferred. Every Terraform apply needs separate explicit
  approval, including the exact command and reviewed plan. Kubernetes mutations and
  Helm installation/upgrade also require approval under `AGENTS.md`.

- Infrastructure design confirmed: single EC2 K3s node in `il-central-1`.
  Terraform configuration, deployment instructions, DNS/TLS prerequisites, costs,
  and the remaining checklist are in [infrastructure/terraform](infrastructure/terraform/README.md).
  DNS and Let's Encrypt installation remain deferred until a domain is available.

Verification on 2026-11-03: the Docker image built successfully; existing endpoint
tests passed (11 tests, one dependency deprecation warning). Tests required execution
outside the sandbox after the sandboxed run stalled.
The temporary container smoke test also passed for all four endpoints while running
as UID 10001 with a read-only filesystem, all capabilities dropped, and privilege
escalation disabled. It confirmed pytest was absent from the runtime image and
removed the temporary container on exit. `git diff --check` passed.
