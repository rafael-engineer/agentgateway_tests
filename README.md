# Agentgateway local test harness

Prepared by Rafael da Silva Santos, Senior Analyst, Cloud Engineering at Avanade. GitHub: [rafael-engineer](https://github.com/rafael-engineer) | Contact: [contact@rafael.engineer](mailto:contact@rafael.engineer)

This repository is a local integration-test harness for running [agentgateway](https://github.com/agentgateway/agentgateway) behind Kubernetes and verifying that it can expose an OpenAI-compatible chat-completions endpoint, including smoke checks, response-shape checks, and local rate-limiting behavior. The suite is designed for a machine that already has a working OpenAI API key and the Kubernetes tooling needed to run a local cluster with Podman. <sup>[1](https://github.com/agentgateway/agentgateway) [2](https://agentgateway.dev/docs/kubernetes/latest/quickstart/) [3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/) [13](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.5.1) [14](https://podman.io/docs/installation)</sup>

## What this tests

The tests in this repo focus on the path from a local client to `http://localhost:8080/v1/chat/completions` and back again.

- `tests/test_curl.py` checks the basic OpenAI-style chat completion contract and a generic 4xx for invalid paths. <sup>[5](https://agentgateway.dev/docs/kubernetes/latest/quickstart/llm/) [6](https://agentgateway.dev/docs/kubernetes/latest/reference/api/#aibackend)</sup>
- `tests/test_chat_completions.py` checks response shape, `choices`, usage accounting, and basic request forwarding behavior. <sup>[5](https://agentgateway.dev/docs/kubernetes/latest/quickstart/llm/) [10](https://agentgateway.dev/docs/kubernetes/latest/llm/content-routing/) [11](https://agentgateway.dev/docs/standalone/latest/reference/cel/)</sup>
- `tests/test_rate_limiting.py` checks that local rate limiting returns `429` under concurrent load and recovers after the window resets. <sup>[7](https://agentgateway.dev/docs/kubernetes/latest/migrate/examples/rate-limiting/) [8](https://agentgateway.dev/docs/standalone/latest/configuration/policies/conditional-policies/) [9](https://agentgateway.dev/docs/standalone/latest/configuration/policies/attachment/)</sup>

## Expected local setup

Before running the suite, the person running it should already have:

- A local Kubernetes cluster created with Kind and backed by Podman. <sup>[2](https://agentgateway.dev/docs/kubernetes/latest/quickstart/) [13](https://podman.io/docs/installation)</sup>
- `kubectl`, `helm`, and `kind` installed and available in the shell. <sup>[3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/) [13](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.5.1)</sup>
- Python 3.11+ with `pip` available. <sup>[1](https://github.com/agentgateway/agentgateway)</sup>
- A personal OpenAI API key. This repository does not provide one. <sup>[5](https://agentgateway.dev/docs/kubernetes/latest/quickstart/llm/)</sup>

The repo assumes the gateway is reachable at `http://localhost:8080`, usually via `kubectl port-forward svc/agentgateway-proxy -n agentgateway-system 8080:80`. <sup>[3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/) [4](https://agentgateway.dev/docs/kubernetes/latest/setup/gateway/)</sup>

## Repository layout

- `tests/conftest.py` defines the shared fixtures, default base URL, request timeout, model name, and gateway health skip.
- `tests/test_curl.py` contains the cURL-style smoke tests.
- `tests/test_chat_completions.py` contains OpenAI chat-completions contract checks.
- `tests/test_rate_limiting.py` contains concurrency and refill checks for local rate limiting.
- `requirements.txt` lists the Python dependencies.
- `pytest.ini` configures markers, timeouts, and test discovery.
- `.env.example` shows the environment variables that should be copied into `.env`.

## Why these steps exist

This guide is intentionally a little more explanatory than a raw command list, because it is meant to help new team members understand the shape of the local setup, not just copy commands.

- The Gateway API CRD install gives Kubernetes the resource types that agentgateway needs before any `Gateway`, `HTTPRoute`, or policy objects can work.
- The Helm commands install the agentgateway control plane and its CRDs into `agentgateway-system`, which is what turns those Kubernetes resources into a running proxy.
- The `Gateway` manifest creates the local proxy entrypoint that listens on port 80 and exposes it through the Service you port-forward to `localhost:8080`.
- The `Secret`, `AgentgatewayBackend`, and `HTTPRoute` manifests connect your personal OpenAI key to a named backend and then route `/` traffic to that backend.
- The rate-limit policy attaches to the `openai` route and is what the concurrency test exercises when it expects `429` responses.
- The CEL context reference is useful when a future change needs request attributes, backend metadata, LLM metadata, or identity data inside policies. <sup>[11](https://agentgateway.dev/docs/standalone/latest/reference/cel/) [12](https://agentgateway.dev/docs/standalone/latest/reference/cel/cel-context/)</sup>

## Install prerequisites

Use the section for your operating system. These sections are collapsed by default for easier scanning. Podman is the common dependency across all three paths. <sup>[13](https://podman.io/docs/installation) [3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/)</sup>

<details>
<summary>Windows</summary>

1. Install Podman Desktop from the official Podman installation guide. <sup>[14](https://podman.io/docs/installation)</sup>
2. Install Kind, kubectl, and Helm. The simplest path on Windows is Winget:

	 ```powershell
	 winget install Kubernetes.kind
	 winget install Kubernetes.kubectl
	 winget install Helm.Helm
	 ```

3. Start the Podman machine:

	 ```powershell
	 podman machine start
	 ```

4. Persist the Kind provider so you do not need to set it every time:

	 ```powershell
	 [Environment]::SetEnvironmentVariable("KIND_EXPERIMENTAL_PROVIDER", "podman", "User")
	 ```

5. Open a new terminal and verify the tools:

	 ```powershell
	 kind --version
	 kubectl version --client
	 helm version
	 ```

</details>

<details>
<summary>macOS</summary>

1. Install Podman from the official Podman installation guide. <sup>[14](https://podman.io/docs/installation)</sup>
2. Install Kind, kubectl, and Helm. Homebrew is the easiest route:

	 ```bash
	 brew install kind kubectl helm
	 ```

3. Start Podman:

	 ```bash
	 podman machine start
	 ```

4. Persist the Kind provider in your shell profile:

	 ```bash
	 echo 'export KIND_EXPERIMENTAL_PROVIDER="podman"' >> ~/.zshrc
	 source ~/.zshrc
	 ```

5. Verify the tools:

	 ```bash
	 kind --version
	 kubectl version --client
	 helm version
	 ```

</details>

<details>
<summary>Linux (Ubuntu)</summary>

1. Install Podman from the official Podman installation guide. <sup>[14](https://podman.io/docs/installation)</sup>
2. Install Kind, kubectl, and Helm. One straightforward path is:

	 ```bash
	 sudo apt-get update
	 sudo apt-get install -y curl ca-certificates gnupg
	 ```

	 Follow the upstream install instructions for `kind`, `kubectl`, and `helm`, or use your package manager if it provides the required versions. <sup>[3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/)</sup>
3. Start Podman if your setup requires it:

	 ```bash
	 podman machine start
	 ```

4. Persist the Kind provider in your shell profile:

	 ```bash
	 echo 'export KIND_EXPERIMENTAL_PROVIDER="podman"' >> ~/.bashrc
	 source ~/.bashrc
	 ```

5. Verify the tools:

	 ```bash
	 kind --version
	 kubectl version --client
	 helm version
	 ```

</details>

## Create the local cluster

```bash
kind create cluster
```

If Kind cannot find Podman, make sure the `KIND_EXPERIMENTAL_PROVIDER` environment variable is set in the current shell and that a new shell was opened after persisting it. <sup>[2](https://agentgateway.dev/docs/kubernetes/latest/quickstart/) [14](https://podman.io/docs/installation)</sup>

## Install Gateway API and agentgateway

The test harness expects the Gateway API CRDs and the agentgateway control plane to be installed in the cluster. The exact release you use can follow the current agentgateway release stream, but the repository is aligned with the current Kubernetes Gateway API `v1.5.1` release. <sup>[3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/) [13](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.5.1) [1](https://github.com/agentgateway/agentgateway/releases)</sup>

```bash
kubectl apply --server-side --force-conflicts -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml

helm upgrade -i agentgateway-crds oci://cr.agentgateway.dev/charts/agentgateway-crds \
	--create-namespace --namespace agentgateway-system \
	--version v1.3.1

helm upgrade -i agentgateway oci://cr.agentgateway.dev/charts/agentgateway \
	--namespace agentgateway-system \
	--version v1.3.1 \
	--set controller.image.pullPolicy=Always \
	--set controller.extraEnv.KGW_ENABLE_GATEWAY_API_EXPERIMENTAL_FEATURES=true \
	--wait
```

Then confirm the control plane is running:

```bash
kubectl get pods -n agentgateway-system
```

## Create the proxy gateway

### Bash

```bash
kubectl apply -f- <<'EOF'
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
	name: agentgateway-proxy
	namespace: agentgateway-system
spec:
	gatewayClassName: agentgateway
	listeners:
	- protocol: HTTP
		port: 80
		name: http
		allowedRoutes:
			namespaces:
				from: All
EOF
```

### PowerShell

```powershell
@"
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
	name: agentgateway-proxy
	namespace: agentgateway-system
spec:
	gatewayClassName: agentgateway
	listeners:
	- protocol: HTTP
		port: 80
		name: http
		allowedRoutes:
			namespaces:
				from: All
"@ | kubectl apply -f -
```

Expose it locally:

```bash
kubectl port-forward svc/agentgateway-proxy -n agentgateway-system 8080:80
```

## Configure the OpenAI backend

Create a personal OpenAI API key and export it in your shell before applying any manifests. The gateway reads that key from a Kubernetes secret. <sup>[5](https://agentgateway.dev/docs/kubernetes/latest/quickstart/llm/) [6](https://agentgateway.dev/docs/kubernetes/latest/reference/api/#aibackend)</sup>

```bash
export OPENAI_API_KEY='<your-api-key>'
```

### Bash

```bash
kubectl apply -f- <<EOF
apiVersion: v1
kind: Secret
metadata:
	name: openai-secret
	namespace: agentgateway-system
type: Opaque
stringData:
	Authorization: $OPENAI_API_KEY
EOF
```

```bash
kubectl apply -f- <<'EOF'
apiVersion: agentgateway.dev/v1alpha1
kind: AgentgatewayBackend
metadata:
	name: openai
	namespace: agentgateway-system
spec:
	ai:
		provider:
			openai:
				model: gpt-4o
	policies:
		auth:
			secretRef:
				name: openai-secret
EOF
```

```bash
kubectl apply -f- <<'EOF'
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
	name: openai
	namespace: agentgateway-system
spec:
	parentRefs:
		- name: agentgateway-proxy
			namespace: agentgateway-system
	rules:
		- matches:
			- path:
					type: PathPrefix
					value: /
			backendRefs:
				- name: openai
					namespace: agentgateway-system
					group: agentgateway.dev
					kind: AgentgatewayBackend
EOF
```

### PowerShell

```powershell
$env:OPENAI_API_KEY = "<your-api-key>"

@"
apiVersion: v1
kind: Secret
metadata:
  name: openai-secret
  namespace: agentgateway-system
type: Opaque
stringData:
  Authorization: $env:OPENAI_API_KEY
"@ | kubectl apply -f -
```

```powershell
@"
apiVersion: agentgateway.dev/v1alpha1
kind: AgentgatewayBackend
metadata:
  name: openai
  namespace: agentgateway-system
spec:
  ai:
    provider:
      openai:
        model: gpt-4o
  policies:
    auth:
      secretRef:
        name: openai-secret
"@ | kubectl apply -f -
```

```powershell
@"
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: openai
  namespace: agentgateway-system
spec:
  parentRefs:
    - name: agentgateway-proxy
      namespace: agentgateway-system
  rules:
    - matches:
      - path:
          type: PathPrefix
          value: /
      backendRefs:
        - name: openai
          namespace: agentgateway-system
          group: agentgateway.dev
          kind: AgentgatewayBackend
"@ | kubectl apply -f -
```

## Configure the local test environment

Copy `.env.example` to `.env` and set your values there. The repository defaults are intentionally small so the tests are easy to run locally. <sup>[1](https://github.com/agentgateway/agentgateway) [5](https://agentgateway.dev/docs/kubernetes/latest/quickstart/llm/)</sup>

Recommended `.env` contents:

```dotenv
AGENTGATEWAY_BASE_URL=http://localhost:8080
LLM_MODEL=gpt-4o
REQUEST_TIMEOUT=30
```

## Configure rate limiting

The rate-limit test expects a local policy on the `openai` HTTPRoute with `requests: 3`, `unit: Seconds`, and `burst: 3`. The PowerShell form below is the most portable way to apply it on Windows because it preserves the YAML exactly as written. <sup>[7](https://agentgateway.dev/docs/kubernetes/latest/migrate/examples/rate-limiting/) [8](https://agentgateway.dev/docs/standalone/latest/configuration/policies/conditional-policies/) [9](https://agentgateway.dev/docs/standalone/latest/configuration/policies/attachment/)</sup>

### Bash

```bash
kubectl apply -f- <<'EOF'
apiVersion: agentgateway.dev/v1alpha1
kind: AgentgatewayPolicy
metadata:
	name: openai-rate-limit
	namespace: agentgateway-system
spec:
	targetRefs:
		- group: gateway.networking.k8s.io
			kind: HTTPRoute
			name: openai
	traffic:
		rateLimit:
			local:
				- requests: 3
					unit: Seconds
					burst: 3
EOF
```

### PowerShell

```powershell
@"
apiVersion: agentgateway.dev/v1alpha1
kind: AgentgatewayPolicy
metadata:
	name: openai-rate-limit
	namespace: agentgateway-system
spec:
	targetRefs:
		- group: gateway.networking.k8s.io
			kind: HTTPRoute
			name: openai
	traffic:
		rateLimit:
			local:
				- requests: 3
					unit: Seconds
					burst: 3
"@ | kubectl apply -f -
```

## Install Python dependencies

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux, activate the virtual environment with `source .venv/bin/activate` instead. <sup>[1](https://github.com/agentgateway/agentgateway)</sup>

## Run the tests

```bash
pytest
```

Useful selectors:

```bash
pytest -m curl
pytest -m chat_completion
pytest -m rate_limit
```

The suite will skip automatically if the gateway is unreachable, which usually means the port-forward is not running yet. <sup>[3](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/) [4](https://agentgateway.dev/docs/kubernetes/latest/setup/gateway/)</sup>

## Troubleshooting

- If every test is skipped, confirm that `kubectl port-forward svc/agentgateway-proxy -n agentgateway-system 8080:80` is still active.
- If you get `401` or `403` from the chat endpoint, check that `OPENAI_API_KEY` is valid and that the `openai-secret` Kubernetes secret was created in `agentgateway-system`.
- If `429` never appears in the rate-limit test, verify that the policy with `requests: 3`, `unit: Seconds`, and `burst: 3` is installed on the route. <sup>[7](https://agentgateway.dev/docs/kubernetes/latest/migrate/examples/rate-limiting/) [8](https://agentgateway.dev/docs/standalone/latest/configuration/policies/conditional-policies/) [9](https://agentgateway.dev/docs/standalone/latest/configuration/policies/attachment/)</sup>
- If Kind cannot start with Podman, re-check the Podman installation and the persisted `KIND_EXPERIMENTAL_PROVIDER` setting. <sup>[14](https://podman.io/docs/installation)</sup>

## Documentation and videos

### Core docs

1. Agentgateway repository: [agentgateway/agentgateway](https://github.com/agentgateway/agentgateway)
2. Kubernetes quickstart: [Get started with agentgateway on Kubernetes](https://agentgateway.dev/docs/kubernetes/latest/quickstart/)
3. Install guide: [Install agentgateway](https://agentgateway.dev/docs/kubernetes/latest/quickstart/install/)
4. Gateway setup: [Set up an agentgateway proxy](https://agentgateway.dev/docs/kubernetes/latest/setup/gateway/)
5. OpenAI quickstart: [LLM (OpenAI)](https://agentgateway.dev/docs/kubernetes/latest/quickstart/llm/)
6. API reference: [AI backend reference](https://agentgateway.dev/docs/kubernetes/latest/reference/api/#aibackend)
7. Rate limits: [Kubernetes rate limiting migration example](https://agentgateway.dev/docs/kubernetes/latest/migrate/examples/rate-limiting/)
8. Conditional policies: [Standalone conditional policies](https://agentgateway.dev/docs/standalone/latest/configuration/policies/conditional-policies/)
9. Attachment points: [Standalone attachment points](https://agentgateway.dev/docs/standalone/latest/configuration/policies/attachment/)
10. Content routing: [Kubernetes content-based routing](https://agentgateway.dev/docs/kubernetes/latest/llm/content-routing/)
11. CEL reference: [Standalone CEL expressions](https://agentgateway.dev/docs/standalone/latest/reference/cel/)
12. CEL context: [Standalone CEL context reference](https://agentgateway.dev/docs/standalone/latest/reference/cel/cel-context/)
13. Gateway API release: [Gateway API v1.5.1](https://github.com/kubernetes-sigs/gateway-api/releases/tag/v1.5.1)
14. Podman installation: [Podman installation docs](https://podman.io/docs/installation)

### Videos

15. Sebastian Maniak intro video: [YouTube](https://www.youtube.com/watch?v=vhoIDikmG_w)
16. Sebastian Maniak agentgateway video: [YouTube](https://www.youtube.com/watch?v=LFoUbTsg-lk)

Sebastian Maniak is a cloud architect, technology evangelist, and open-source maintainer who helps advocate for agentgateway. <sup>[15](https://www.youtube.com/watch?v=vhoIDikmG_w) [16](https://www.youtube.com/watch?v=LFoUbTsg-lk)</sup>
