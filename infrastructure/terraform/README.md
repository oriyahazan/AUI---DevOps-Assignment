# AWS infrastructure

## Scope and architecture

User-approved design: AWS `il-central-1`, single-node K3s on EC2. The assignment
PDF requires Kubernetes but does not require EKS or high availability. The existing
FastAPI app is stateless and listens on port 8000; no database is needed. Its
non-root Dockerfile and application are unchanged.

One public subnet in one availability zone contains a `t3.medium` Ubuntu 24.04
amd64 instance (2 vCPU, 4 GiB), a 30 GiB encrypted gp3 root disk, and a stable
Elastic IP. K3s runs its control plane and workloads on this node. Jenkins and
the application will later share the cluster. Run Jenkins builds serially and
set workload requests/limits; resize only if measured memory or CPU demand requires it.
T3 standard credits avoid surplus CPU credit charges but throttle sustained builds.

No EKS, NAT gateway, AWS load balancer, ECR, Route 53 zone, database, or dedicated
Jenkins VM is required. The assignment uses private Docker Hub, configured later.
Flat Terraform files form one small root module; extra module layers add little here.

## Security and availability

- Only TCP 443 is allowed inbound. SSH, port 80, the Kubernetes API (6443),
  NodePorts, Jenkins 8080, and application 8000 remain inaccessible from outside.
- Administration uses AWS Session Manager over outbound connections. The instance
  role has only the five Session Manager agent permissions documented by AWS.
  Their wildcard resources are required by those APIs. Operator session access
  must be separately granted with least privilege for this instance.
- Egress is unrestricted for OS/package repositories, container registries, GitHub,
  SSM, DNS, and certificate renewal. Domain-aware egress filtering would require
  additional infrastructure; it is a documented learning-project trade-off.
- IMDSv2 is mandatory with hop limit 1, reducing ordinary Pod access to node IAM
  credentials. Do not grant host networking or privileged access to untrusted Pods.
- EBS uses the AWS-managed encryption key. K3s encrypts Kubernetes Secrets at rest
  and keeps its admin kubeconfig root-readable only. No credentials or K3s join
  token are passed through Terraform. Use short-lived AWS login/profile credentials.
- K3s is pinned by required input and its binary is verified against its release
  checksum. Both come from GitHub over HTTPS; this checks integrity, not independent
  publisher attestation. The AMI defaults to latest Canonical Ubuntu; inspect the
  plan and pin `ami_id` before applying for reproducibility.
- One node and one disk are single points of failure. No automated backup is
  provisioned. Root-disk deletion on instance termination loses K3s/Jenkins data.
  Back up data before replacement; AMI or bootstrap changes replace the instance.

## DNS and HTTPS prerequisites — deferred

Before implementing DNS/TLS, arrange:

1. A domain/subdomain you control, with two distinct hostnames for app and Jenkins.
   Registration has a registrar/TLD-dependent annual charge. Existing domain
   ownership can avoid a new registration. DNS hosting may be included by the
   registrar or available at no extra charge. Route 53 is optional and is not
   provisioned; a standard hosted zone starts at $0.50/month plus queries.
2. A DNS provider with an API supported by the eventual ACME client. The proposed
   approach is Let's Encrypt DNS-01, so port 80 remains closed. Automated TXT-record
   updates require narrowly scoped DNS credentials, stored in Kubernetes Secrets
   or another secret store, never in Terraform input/state, Git, or Jenkins logs.
   Manual TXT updates do not provide unattended certificate renewal.
3. After deployment approval, two DNS A records pointing to `public_ip`. Do not
   add AAAA records: this design has no IPv6. Check CAA records allow Let's Encrypt.
4. A contact email and an approved Kubernetes ingress/certificate installation.
   Use Let's Encrypt staging first, then production, with renewal monitoring.

Let's Encrypt certificates are free. DNS-01 validates domain control without public
HTTP access. HTTP-01 requires TCP 80, so it is not the proposed approach. The future
ingress should bind only HTTPS 443, route the two names to internal ClusterIP
Services, and expose neither Jenkins nor the app until trusted TLS is ready.
K3s's bundled Traefik is disabled to defer ingress/TLS installation. The bundled
ServiceLB can later expose a 443-only ingress Service without an AWS load balancer.
Hostname variables are configuration placeholders/outputs only, not DNS records
or certificates. Changing them does not replace the node.

## Configure and validate

Run from this directory. Requirements: Terraform >=1.10 and <2, AWS CLI, an AWS
profile/session, and internet access for the provider and read-only AWS APIs.

```bash
cp terraform.tfvars.example terraform.tfvars
# Edit account ID, exact supported K3s release, and optionally hostnames/AMI.
aws sts get-caller-identity
terraform init
terraform fmt -check -recursive
terraform validate
terraform workspace show
terraform plan -input=false
```

`terraform.tfvars` is ignored. Select a supported release from the official K3s
release page; the example intentionally has no floating/default release. Never
copy credentials into that file. `allowed_account_ids` guards the target account.
The provider lockfile fixes the downloaded provider version/checksums and should
be version controlled when committing is separately authorized.

Local state is deliberate for this single-operator learning stage. Keep it on
encrypted storage with restricted access and a secure backup; do not share it in
Git. Plans can contain sensitive values and are ignored too. For collaboration,
agree on an encrypted remote backend and locking before provisioning. The PDF's
request to share state must be reconciled with the project's no-state-in-Git rule:
share reviewed/redacted evidence or arrange secure out-of-band transfer.

## Deployment gate and later verification

Do not run apply yet. Before **each** apply, present the actual plan, all creates/
updates/deletes, costs, account, region, workspace, and exact command, then obtain
explicit approval under `AGENTS.md`. Saved plans do not waive this requirement.
Kubernetes apply/delete and Helm install/upgrade need separate approval too.

After an approved apply, use `ssm_command` (AWS CLI Session Manager plugin required,
or the AWS console). Verify on the node:

```bash
sudo cloud-init status --wait
sudo systemctl status k3s --no-pager
sudo k3s kubectl get nodes
sudo k3s kubectl get pods -A
```

Bootstrap is not a Terraform health check: EC2 creation can succeed while bootstrap
fails. Inspect `/var/log/cloud-init-output.log` and `journalctl -u k3s` on failure.
No public API access or copied kubeconfig is needed; administer using `sudo k3s
kubectl` over SSM. No AWS resources have been provisioned or bootstrap commands
executed during local implementation.

Remaining application stage: approved installation of ingress and certificate
automation; Jenkins with durable local storage/authentication; namespace `devops`;
private Docker Hub pull credentials; namespace-scoped pipeline RBAC; all three
pipelines; TLS verification and submission evidence. File injection should mount
a writable volume at `/app/injected`; injected files are ephemeral. ConfigMaps,
Secrets, or persistent volumes are safer production alternatives depending on data.

## Planned resources and costs

Expected fresh deployment: 14 Terraform-managed resources: VPC, subnet, internet
gateway, route table, default route, subnet association, security group, HTTPS
ingress rule, egress rule, IAM role, inline IAM policy, instance profile, EC2
instance (including encrypted disk), and Elastic IP. Actual plan is authoritative.

Budget roughly **$40–60/month** for continuous light use as a planning allowance,
not a verified regional quote. Before apply, use AWS Pricing Calculator for
`il-central-1`: 730 hours of Linux `t3.medium`, 30 GiB gp3, and outbound traffic.
The one public IPv4 costs $0.005/hour (about $3.65 per 730-hour month), included
in that allowance. The initial auto-assigned IP is replaced by the EIP; they are
not two steady-state addresses. Disk and EIP charges continue when EC2 is stopped.
Transfer, snapshots if later added, tax, domain registration, DNS hosting, and
any Docker Hub subscription are additional. No free-tier discount is assumed.

Sources: [K3s configuration](https://docs.k3s.io/cli/server),
[K3s releases](https://github.com/k3s-io/k3s/releases),
[minimal SSM role](https://docs.aws.amazon.com/systems-manager/latest/userguide/getting-started-create-iam-instance-profile.html),
[Let's Encrypt challenges](https://letsencrypt.org/docs/challenge-types/),
[Route 53 pricing](https://aws.amazon.com/route53/pricing/),
[public IPv4 pricing](https://aws.amazon.com/vpc/pricing/),
[AWS calculator](https://calculator.aws/).

## Requirements checklist

Local verification on 2026-11-03:

- `terraform init -backend=false -input=false`: passed; AWS provider 6.71.0 locked.
- `terraform fmt -check -recursive`: passed.
- `terraform validate -no-color`: passed against the final configuration.
- `bash -n templates/cloud-init.sh.tftpl` and `git diff --check`: passed.
- `terraform plan -input=false -no-color -var=aws_account_id=195076803195
  -var=k3s_version=v1.37.1+k3s1`: passed against account `195076803195`, region
  `il-central-1`, workspace `default`; **14 to add, 0 to change, 0 to destroy**.
  Resolved AZ `il-central-1a` and AMI `ami-0d90db2309bc7836b`. No deployable saved
  plan was created. Raw final output is local at `/tmp/aui-infra-plan.txt`.

Provider initialization, validation, and AWS reads required execution outside the
sandbox after network/plugin restrictions. No apply, destroy, Kubernetes mutation,
Helm installation, commit, or push was performed. Bootstrap and live workload/TLS
behavior remain untested until approved deployment. App tests were not rerun because
application and Dockerfile content did not change.

- [x] Review assignment PDF, application, and Dockerfile; leave source/image unchanged.
- [x] Implement user-approved AWS/K3s foundation as Terraform.
- [x] Document DNS/TLS prerequisites and costs before implementing them.
- [ ] Provision resources (explicitly deferred).
- [ ] Verify node/bootstrap and secure Kubernetes workloads on live infrastructure.
- [ ] Install Jenkins, configure pipelines, private Docker Hub, and `devops` namespace.
- [ ] Configure DNS, Let's Encrypt, and HTTPS-only ingress.
- [ ] Collect successful pipeline logs, REST screenshots, and deployment evidence.
