# Container and cloud deployment runbook

This portfolio project includes an application container and deployment templates for **Google Cloud Run** and **Amazon ECS on Fargate**. This is an implementation guide, not evidence of a live cloud deployment. No cloud account, registry, service, networking, or IAM resource was provisioned by this revision.

## 1. Local verification first

Install Docker Engine/Desktop on a supported computer. Build from the repository root; the default is Linux/amd64 to match the ECS template and Cloud Run.

```bash
docker build --platform linux/amd64 -t trust-memory:demo .
docker run --rm --name trust-memory-demo -p 127.0.0.1:8080:8080 trust-memory:demo
```

From another terminal:

```bash
curl -fsS http://127.0.0.1:8080/_stcore/health
docker inspect --format '{{.State.Health.Status}}' trust-memory-demo
```

Open [http://localhost:8080](http://localhost:8080), verify 49 claims load at default capacity, set the replay count to 0 and capacity to 3, and inspect the exact belief history and export. Stop with `Ctrl+C` or `docker stop trust-memory-demo`. Binding the host port to 127.0.0.1 keeps this local test off other network interfaces.

The launcher validates and replays the packaged dataset before starting Streamlit, binds to 0.0.0.0 inside the container, and reads the port from `PORT` (8080 by default). It uses process replacement for signal delivery. The health check checks only HTTP server liveness, not decision correctness; the regression suite tests the latter. Use `docker run --rm -e PORT=8090 -p 127.0.0.1:8090:8090 trust-memory:demo` to exercise port configuration.

If Docker is unavailable, install `requirements.txt`, run `PORT=8080 python deploy/start.py` and check `python deploy/healthcheck.py` from another terminal. This checks the real entry point but does not verify an image build or container UID.

**What is packaged:** application, deterministic fixture and Streamlit configuration, with explicit copy paths, a strict build-context ignore list, pinned direct dependency, and a non-root UID (10001). The dashboard computes per-session views locally; no paid model, cloud credentials, API key, database, or writeable project artifacts are required. Before a real release, pin the reviewed base image digest, record an image SBOM, lock reviewed transitive dependencies and scan both base image and dependencies for vulnerabilities. Do not claim these checks passed until they actually ran.

## 2. Google Cloud Run (authenticated default)

Prerequisites: an existing billing-enabled GCP project, regional availability, Google Cloud CLI, Docker and permissions for Cloud Run, Artifact Registry and a dedicated runtime service account. The runtime account needs no application-level cloud resource access; use a dedicated minimally privileged account rather than granting project-wide editor. Use an administrator to provision permissions as necessary.

The commands below are **examples to run only after accepting charges**. Supply real values; no credentials should be committed to the repo.

```bash
export PROJECT_ID="your-existing-project-id"
export REGION="asia-south1"
export REPOSITORY="trust-memory-demo"
export SERVICE="trust-memory-demo"
export RELEASE="reviewed-demo-01"
export RUNTIME_SA="existing-minimal-sa@$PROJECT_ID.iam.gserviceaccount.com"

gcloud services enable run.googleapis.com artifactregistry.googleapis.com --project "$PROJECT_ID"
# Create once; if an approved private Docker repository already exists, reuse it.
gcloud artifacts repositories create "$REPOSITORY" \
  --project "$PROJECT_ID" --location "$REGION" --repository-format docker
gcloud auth configure-docker "$REGION-docker.pkg.dev"

export IMAGE="$REGION-docker.pkg.dev/$PROJECT_ID/$REPOSITORY/dashboard:$RELEASE"
docker build --platform linux/amd64 -t "$IMAGE" .
docker push "$IMAGE"

gcloud run deploy "$SERVICE" --project "$PROJECT_ID" --region "$REGION" \
  --image "$IMAGE" --service-account "$RUNTIME_SA" \
  --port 8080 --cpu 1 --memory 1Gi --min-instances 0 --max-instances 1 \
  --concurrency 4 --timeout 900s --session-affinity \
  --invoker-iam-check --no-allow-unauthenticated \
  --startup-probe=httpGet.path=/_stcore/health,httpGet.port=8080,periodSeconds=5,timeoutSeconds=3,failureThreshold=12 \
  --liveness-probe=httpGet.path=/_stcore/health,httpGet.port=8080,periodSeconds=30,timeoutSeconds=5,failureThreshold=3
```

Use a new dedicated service name to avoid changing an existing service. For repeat releases, use unique reviewed tags or image digests rather than overwriting tags. Verify the service IAM policy has no `allUsers` or `allAuthenticatedUsers` invoker binding and the Invoker IAM check remains on. Default network ingress may accept authenticated requests from the Internet, but anonymous requests must be denied. If internal-only networking is an organizational requirement, configure internal ingress separately with the required authorized network path.

Grant `roles/run.invoker` only to the intended individual/group as approved by the project administrator. Test in a local browser using the authenticated Cloud Run CLI proxy (requires invoker permission), not public access:

```bash
gcloud run services describe "$SERVICE" --project "$PROJECT_ID" --region "$REGION"
gcloud run services get-iam-policy "$SERVICE" --project "$PROJECT_ID" --region "$REGION"
gcloud run services proxy "$SERVICE" --project "$PROJECT_ID" --region "$REGION" --port 8080
```

Open the proxy at localhost:8080 and exercise the UI. Check revision status and logs in the Cloud Run console. Also verify that an unauthenticated request to the cloud service URL is denied. This service uses WebSockets; connections count as requests, can be closed at the configured limit or instance restarts, and session affinity is best effort. A reconnect may lose selected controls. It is not durable shared state. Keeping instances low is a demonstration budget bound, not a guaranteed billing cap.

**Costs and teardown:** Cloud Run compute and requests, Artifact Registry storage/egress, observability, and other project resources may cost money, even where free tier allowances are available. WebSocket sessions can keep instances active. Inspect the pricing calculator and set budget alerts before deploying (alerts generally do not stop usage). For a disposable demo you created, delete the dedicated service and image/repository when finished, after verifying they are not shared:

```bash
gcloud run services delete "$SERVICE" --project "$PROJECT_ID" --region "$REGION"
# Only delete this repository if it was created solely for this demo.
gcloud artifacts repositories delete "$REPOSITORY" --project "$PROJECT_ID" --location "$REGION"
```

Official references: [Deploy images](https://docs.cloud.google.com/run/docs/deploying), [container ports](https://docs.cloud.google.com/run/docs/configuring/services/containers), [health checks](https://docs.cloud.google.com/run/docs/configuring/healthchecks), [authenticated local proxy](https://docs.cloud.google.com/run/docs/authenticating/developers), [WebSocket behavior](https://docs.cloud.google.com/run/docs/triggering/websockets), [pricing](https://cloud.google.com/run/pricing).

## 3. AWS ECS on Fargate (private networking)

Prerequisites: an authorized AWS account, AWS CLI v2, Docker, a private ECR repo (or permission to create one), a dedicated ECS task execution role with ECR pull and CloudWatch logging permissions, an approved ECS cluster, and existing private VPC subnets/security group.

Tasks in the selected subnets need outbound connectivity to ECR/image-storage and CloudWatch Logs via an approved NAT path or correctly configured VPC endpoints. NAT gateways and interface endpoints can have hourly/data charges. Do not create networking casually. The application needs no task role because it does not call AWS APIs. The execution role is for the ECS platform.

```bash
export AWS_REGION="ap-south-1"
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export REPOSITORY="trust-memory-demo"
export RELEASE="reviewed-demo-01"
export REGISTRY="$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"
export IMAGE="$REGISTRY/$REPOSITORY:$RELEASE"
export ECS_CLUSTER="trust-memory-demo"
export EXECUTION_ROLE_ARN="arn:aws:iam::$AWS_ACCOUNT_ID:role/your-approved-task-execution-role"
export LOG_GROUP="/ecs/trust-memory-demo"

# One-time creation of dedicated repo/log group/cluster; reuse approved resources if available.
aws ecr create-repository --region "$AWS_REGION" --repository-name "$REPOSITORY" --image-tag-mutability IMMUTABLE
aws logs create-log-group --region "$AWS_REGION" --log-group-name "$LOG_GROUP"
aws logs put-retention-policy --region "$AWS_REGION" --log-group-name "$LOG_GROUP" --retention-in-days 7
aws ecs create-cluster --region "$AWS_REGION" --cluster-name "$ECS_CLUSTER"

aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin "$REGISTRY"
docker build --platform linux/amd64 -t "$IMAGE" .
docker push "$IMAGE"

python deploy/render_ecs_task.py --image "$IMAGE" \
  --execution-role "$EXECUTION_ROLE_ARN" --region "$AWS_REGION" \
  --log-group "$LOG_GROUP" > deploy/ecs-task.rendered.json

export TASK_ARN="$(aws ecs register-task-definition --region "$AWS_REGION" \
  --cli-input-json file://deploy/ecs-task.rendered.json \
  --query 'taskDefinition.taskDefinitionArn' --output text)"
```

The JSON task template specifies Linux x86-64, 0.5 vCPU and 1 GiB memory, non-root UID, private ECR image, platform role, CloudWatch logging, HTTP health check, and port 8080. ECS requires health checks in the task definition even when an image already defines one. The renderer only writes local JSON, never makes cloud calls.

Choose actual approved private subnets and a security group; no public inbound rules. Allow port TCP 8080 only from a trusted private client security group/network (or internal load balancer security group) when required, not 0.0.0.0/0.

```bash
export PRIVATE_SUBNETS="subnet-replace-this,subnet-replace-that"
export PRIVATE_TASK_SG="sg-replace-this"

aws ecs create-service --region "$AWS_REGION" --cluster "$ECS_CLUSTER" \
  --service-name trust-memory-demo --task-definition "$TASK_ARN" \
  --desired-count 1 --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[$PRIVATE_SUBNETS],securityGroups=[$PRIVATE_TASK_SG],assignPublicIp=DISABLED}" \
  --deployment-configuration 'deploymentCircuitBreaker={enable=true,rollback=true}'

aws ecs wait services-stable --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --services trust-memory-demo
aws ecs describe-services --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --services trust-memory-demo
aws ecs list-tasks --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --service-name trust-memory-demo
```

Inspect service events, running task health and CloudWatch logs. The private task has no public URL. Use an approved client inside the VPC to test its private IP on port 8080, or an administrator-provided internal TLS-enabled load balancer and identity control. This runbook does not provision an ALB, VPN, ECS Exec IAM role or port-forwarding access. Do not expose this UI directly without authenticated access.

**Costs and teardown:** Fargate compute continues while desired tasks are running; ECR image storage, CloudWatch logs, NAT, VPC endpoints, and optional ALBs incur regional charges. To stop a newly created disposable service, after confirming the names:

```bash
aws ecs update-service --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --service trust-memory-demo --desired-count 0
aws ecs wait services-stable --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --services trust-memory-demo
aws ecs delete-service --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --service trust-memory-demo
aws ecs wait services-inactive --region "$AWS_REGION" --cluster "$ECS_CLUSTER" --services trust-memory-demo
aws ecs deregister-task-definition --region "$AWS_REGION" --task-definition "$TASK_ARN"
# Only for dedicated resources created by this walkthrough, not shared infrastructure:
aws ecs delete-cluster --region "$AWS_REGION" --cluster "$ECS_CLUSTER"
aws logs delete-log-group --region "$AWS_REGION" --log-group-name "$LOG_GROUP"
aws ecr batch-delete-image --region "$AWS_REGION" --repository-name "$REPOSITORY" --image-ids imageTag="$RELEASE"
aws ecr delete-repository --region "$AWS_REGION" --repository-name "$REPOSITORY"
```

Do not delete a shared IAM role, subnet, network, NAT gateway, endpoint, or artifact registry. Review remaining resources and billing console for ongoing charges.

Official references: [Fargate CLI](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ECS_AWSCLI_Fargate.html), [Task definition parameters](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definition_parameters.html), [Execution IAM role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html), [Health checks](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/healthcheck.html), [ECR push](https://docs.aws.amazon.com/AmazonECR/latest/userguide/docker-push-ecr-image.html), [Fargate pricing](https://aws.amazon.com/fargate/pricing/).

## 4. What still separates this from production

- The deterministic decision engine accepts a packaged dataset and does not authenticate users itself, ingest customer data, or publish stable machine-facing prediction APIs. Cloud IAM/network boundaries must supply authentication/isolation.
- Streamlit session state is process-local and ephemeral. Multiple replicas, rolling updates and reconnects can reset UI selections. For durable or shared business data, introduce per-tenant authorization, external state with a persistence model and concurrency controls, and retention policies before adding scale.
- Run dependency/image scans, immutable artifact promotion, CI integration, cloud environment deployment tests, budget guards, access-control verification, load/latency testing and rollback drills. A health check confirms the server responds, not model accuracy.
- Application logs go to stdout/stderr through provider-native collection. The included engine scores structured fixture evidence heuristically; no live RAG/LLM model or trained classifier is claimed.
