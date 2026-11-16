Pipeline 3 checklist: implemented text input, dedicated ConfigMap, read-only mount,
rollout, byte verification, existing agent/credential reuse, and scoped RBAC.
Review: unique per-run Pod-template label plus application label excludes old
revision Pods; the final Deployment generation check rejects concurrent changes.
No ReplicaSet permissions are needed. Coordinate jobs: this is not a lock.

Create a trusted Pipeline-from-SCM job using jenkins/Jenkinsfile.pipeline3.
After review and explicit approval, an operator must apply deployment-rbac.yaml,
refresh devops-kubeconfig if needed, then run the job with non-secret text.
Keep at least one replica and coordinate all deployment jobs (job concurrency
controls do not serialize different jobs). Capture a successful log as evidence.
The pipeline mounts /app/injected/user-content.txt, preserving exact UTF-8 bytes,
including empty content and trailing newlines. Mounting hides existing directory
contents, so keep this directory reserved and empty in future images. The current
Dockerfile creates it empty and copies application code into /app/app. Inspect
live mounts before deployment for conflicts at /app/injected or volume user-file.
The application image must provide Python for verification.

ConfigMaps and Jenkins text parameters are not secret stores. Parameters remain
in Jenkins build metadata; restrict job/build access. Payloads and API errors are
suppressed in logs. Temporary files are created with mode 0600 in a unique 0700
directory; shell traps and stage post cleanup remove them on normal failures and
aborts. Agent loss or SIGKILL can prevent cleanup; use disposable agents/workspaces.
ConfigMap create permission necessarily covers the namespace; exec permission
also covers all devops Pods because their names are dynamic. Use a dedicated
namespace/identity and trusted job authors. pods/exec create is retained only for
byte verification; it permits arbitrary commands in any container in this namespace,
including access to files and mounted credentials. RBAC cannot constrain the command
or label selector. Pod get/list supports selection and kubectl exec preflight.
Deployment get/list/watch/patch remains name-scoped and shared with Pipelines 1–2;
ConfigMap get/patch is name-scoped. No Secret permissions are added.

Direct copying into a Pod is ephemeral. A ConfigMap volume survives replacement
Pods, but updates and Deployment changes are not transactional: a failed rollout
may leave the ConfigMap updated. Production alternatives include versioned
ConfigMaps managed declaratively, or a secret manager/CSI driver for secrets.
Do not reapply the base Deployment without accounting for the pipeline mount.

Local validation does not establish Jenkins runtime or cluster success. Manual
acceptance: run multiline text, empty text, and shell-looking literal text;
confirm verification succeeds and logs contain no payload. Replace a Pod through
an approved operation and rerun verification to demonstrate persistence.
