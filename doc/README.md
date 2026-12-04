*This project has been created as part of the 42 curriculum by advacher, bcondemi, flauweri.*
## Description

**Agent Smith** implements a code-based tool-calling agent without external orchestration frameworks. It solves algorithmic problems (**MBPP**) and real-world repository bugs (**SWE-bench**). The code runs inside a restricted sandbox, calls external tools over the **Model Context Protocol (MCP)**, and returns execution outputs to the model until a verified solution is submitted.

### Repository Structure

```text
Agent-Smith-42/
├── Makefile                  # Setup, linting, sandbox, and benchmark targets
├── pyproject.toml            # uv workspace configuration (Python 3.10)
├── sandbox_template.json     # Default SandboxConfig rules and limits
├── mbpp_config.json          # MBPP iteration, token, and timeout limits
├── swebench_config.json      # SWE-bench iteration, token, and timeout limits
├── mcp_tools_mbpp.py         # FastMCP server for MBPP (run_tests)
├── mcp_tools_swebench.py     # FastMCP server for SWE-bench (9 mandatory tools)
├── gitinette                 # Git workflow checker (commits, branches, merges)
├── sandbox/                  # Isolated Python execution package & REPL CLI
└── student/                  # Agent framework
    ├── agent_common/         # Base Agent loop, LLMClient, Extractor, Pydantic models
    ├── agent_mbpp/           # MBPP agent logic and prompt writer
    └── agent_swebench/       # SWE-bench agent, Docker manager, and prompt writer
```

---

## Instructions

### Prerequisites

- **Python 3.10**
- **[uv](https://docs.astral.sh/uv/)** package manager
- **Docker** (required for SWE-bench tasks)

### Installation

Install workspace dependencies:

```bash
uv sync
```

Or initialize dependencies, the `cache/` folder, and the local `moulinette/` archive via `make`:

```bash
make install
```

### Environment Configuration

Copy `.env.example` to `.env` at the repository root (or inside `student/` when running directly from `student/`). Add one or more free-tier API keys per provider to enable automatic key rotation:

```env
OPENROUTER_API_KEY_1="your_key_1"
OPENROUTER_API_KEY_2="your_key_2"
GOOGLE_API_KEY_1="your_key_1"
GROQ_API_KEY_1="your_key_1"
```

Supported `--provider-url` endpoints include OpenRouter (`https://openrouter.ai/api/v1`), Google (`https://generativelanguage.googleapis.com/v1beta/openai`), Groq (`https://api.groq.com/openai/v1`), Mistral (`https://api.mistral.ai/v1`), Together, Cerebras, Fireworks, DeepSeek, OpenAI, and Anthropic.

### Interactive Sandbox CLI

Run from the repository root:

```bash
# Default REPL (uses sandbox_template.json)
uv run sandbox

# Custom configuration file
uv run sandbox sandbox_template.json

# With MBPP or SWE-bench MCP tools over stdio
uv run sandbox --mcp-stdio "python mcp_tools_mbpp.py" sandbox_template.json
uv run sandbox --mcp-stdio "python mcp_tools_swebench.py" sandbox_template.json

# With an MCP server over HTTP
uv run sandbox --mcp-server <URL>
```

### Running the Agents

Run from the `student/` directory (if `--provider-url` and `--model-name` are omitted, an interactive menu prompts for selection):

```bash
cd student

# MBPP agent
uv run python -m agent_mbpp \
  --task-file ../cache/mbpp_task.json \
  --output ../cache/mbpp_solution.json \
  --model-name "openai/gpt-oss-120b" \
  --provider-url "https://api.groq.com/openai/v1"

# SWE-bench agent
uv run python -m agent_swebench \
  --task-file ../cache/swebench_task.json \
  --output ../cache/swebench_solution.json \
  --model-name "gemini-3.5-flash-lite" \
  --provider-url "https://generativelanguage.googleapis.com/v1beta/openai"
```

Shortcut targets from the repository root:

```bash
make task-mbpp && make run-mbpp && make validate-mbpp
make task-swebench && make run-swebench && make validate-swebench
make lint
```

---

## System Architecture

```mermaid
flowchart LR
    Task["Task JSON"] --> Agent["Agent Loop"]
    Agent <--> LLM["LLM Client"]
    Agent --> Extractor["Code Extractor"]
    Extractor --> Sandbox["Secure Sandbox"]
    Sandbox <--> MCP["MCP Server / Docker"]
    Sandbox --> Agent
    Agent --> Out["Solution JSON"]
```

### Agent Loop

`Agent` (`student/agent_common/agent_abc.py`) drives a **Thought → Extracting → Acting → Observation** cycle up to `max_iterations`:

1. **Thought**: `LLMClient` sends the prompt and message history over HTTP, tracks token usage and latency (`StepMetrics`), enforces the cumulative `output_token_limit`, retries transient errors (`408`, `429`, `5xx`), and rotates API keys on `401`/`402` or repeated failures.
2. **Extracting**: `Extractor` isolates the latest ```` ```python ... ``` ```` block from the LLM output (falling back to `reasoning` when `content` is empty) and normalizes valid syntax with `ast`.
3. **Acting**: `Sandbox.execute()` runs the code in a persistent dictionary namespace and captures `stdout`, `stderr`, and any `final_answer()` call.
4. **Observation**: `Writer` translates the step `Status` (missing code block, empty response, crash, failed assertion, silent run, or passed tests) into explicit feedback for the next turn.
5. **Output & Shutdown**: When `final_answer()` is called or limits are reached, the agent writes `SolutionOutput` (`solution.json`). A `SIGTERM` handler (`sys.exit(143)`) guarantees clean context-manager teardown on timeout.

### Sandbox Design

`Sandbox` (`sandbox/sandbox/sandbox.py`) isolates untrusted code using only Python standard libraries and `SandboxConfig`:

- **AST Static Policy**: Blocks `eval`, `exec`, `compile`, internal frame/code attributes (`f_globals`, `gi_frame`, `func_globals`), and unauthorized dunder names before execution.
- **Restricted Builtins & Protected Bindings**: Exposes a strict whitelist of safe builtins and restores protected symbols (`__builtins__`, `final_answer`, MCP wrappers) before every run.
- **Import & Network Blocking**: `_secure_importer` enforces the `authorized_imports` allowlist via `fnmatch` (`math.*`, `collections.*`). System and network modules (`os`, `sys`, `subprocess`, `socket`, `requests`) are denied.
- **Filesystem Allowlist**: `_secure_open` resolves paths (`Path.resolve()`) and blocks access outside `allowed_directories` (`/testbed`, `/tmp/agent`).
- **Timeout & Memory Caps**: `signal.ITIMER_REAL` stops code exceeding `max_execution_time_seconds` (30s) and pauses during external MCP calls. `resource.RLIMIT_AS` caps memory growth at `max_memory_mb` (512 MB).
- **Built-in `final_answer()`**: Injected directly by the sandbox (independent of MCP) to capture the final function or Git patch.

### MCP & Tool Implementation

`McpClient` supports both `stdio` and streamable `HTTP` transports via `FastMCP`. At startup, `Transformator` converts MCP tool schemas (`json_schema_to_pydantic`), prompts, and resources into a dynamic manual for the system prompt and injects callable Python wrappers into the sandbox namespace.

- **MBPP (`mcp_tools_mbpp.py`)**: Exposes `run_tests(code, test_list)` (executes each assertion in a subprocess with a 5s timeout) and the `mbpp://environment` resource.
- **SWE-bench (`mcp_tools_swebench.py` & `docker.py`)**:
  - `SWEBenchDockerManager` pulls the task image, starts a `--rm --init` container kept alive via an open `stdin` pipe (`mkdir -p /tmp/agent && cat` — automatically removed even on `SIGKILL`), writes `/tmp/eval.sh`, ensures `ripgrep` is installed, and passes `CONTAINER_NAME` and `TESTBED_PATH=/testbed` to the MCP server.
  - Exposes all 9 mandatory tools (`docker exec` in container mode, or local `TESTBED_PATH` in standalone mode):
    - **Filesystem**: `read_file` (line-numbered, max 500 lines), `edit_file` (exact replacement + `ast.parse` syntax warning), `list_files` (`rg --files`, max 100 entries).
    - **Search**: `search_code`, `search_function_or_class_definition_in_code`, `find_references` (powered by `ripgrep`).
    - **Execution**: `run_tests` (`/tmp/eval.sh`), `get_patch` (`git -c core.fileMode=false --no-pager diff`), `run_command` (JSON result, output tail-truncated at 20,000 chars).
  - Exposes `repo://tree` and `repo://environment` resources.

---

## Benchmark Limits & Analysis

### Results

- **Benchmark snapshot**: On the 10-model × 7-task SWE-bench panel, 29 runs were confirmed Final Passes, 25 were known non-passes, and 16 outcomes remained unknown. A Final Pass requires Moulinette correctness validation and compliance with the limits above.

### Analysis

- **Observed leaders**: `gemini-3.5-flash-lite` and `ernie-5.5-flash-preview:free` each passed 6/7 tasks. The report identifies Gemini as the primary candidate by observed speed and Ernie as the token-efficiency fallback; provider reliability and incomplete records remain important caveats.
- **Ablations**: Five cached runs on one separate task all passed Moulinette. Lower read/output limits and a shorter system prompt coincided with lower token use and elapsed time, but each configuration ran only once, so these results are exploratory rather than generalizable.
- See the [full benchmark report](BENCHMARK_REPORT.md) for per-model results, methodology, and the detailed ablation data.
- **Token Budget Control**: `LLMClient` caps per-step `max_tokens` against remaining cumulative `output_token_limit` and sets minimal/low reasoning effort on OpenRouter and Google models so reasoning tokens do not exhaust output quotas.
- **Iteration signal**: Runs that called `run_tests` had a higher observed pass rate, but the association is selection-biased and does not establish that testing caused the higher success rate. See the report's intermediary metrics for details.
---

## Project Management

Development was organized on **GitHub** using **Milestones** and tracked through **GitHub Projects** (issues, feature branches, and pull requests).

```mermaid
flowchart LR
    M1["M1: Init & CI"] --> M2["M2: Core Loop"]
    M2 --> M3["M3: Pydantic & MBPP"]
    M3 --> M4["M4: MCP Protocol"]
    M4 --> M5["M5: Security & SWE-bench"]
    M5 --> M6["M6: Optimization & Docs"]
```

- **Milestones Breakdown**:
  - **M1**: Repository setup, `uv` workspace, `Makefile`, and `gitinette`.
  - **M2**: Core `Thought → Code → Observation` loop, `Extractor`, and base `Sandbox` with `final_answer()`.
  - **M3**: Official Pydantic models (`StepMetrics`, `SolutionOutput`), `agent_mbpp` CLI, `.env` key loading, and `sandbox` REPL.
  - **M4**: `FastMCP` client/server over `stdio` and `HTTP`, dynamic tool discovery, and `mcp_tools_mbpp.py`.
  - **M5**: 5-layer sandbox security, `SWEBenchDockerManager`, the 9 SWE-bench MCP tools (`mcp_tools_swebench.py`), and MCP resources/prompts.
  - **M6**: Multi-key rotation, prompt optimization from SWE-bench traces, and documentation.
- **Git & CI Workflow**: Short-lived `<type>/<name>` branches (`feat/*`, `fix/*`, `refactor/*`) are validated by GitHub Actions (`.github/workflows/lint.yml`) running `mypy`, `flake8`, and `./gitinette` (enforcing Conventional Commits and merge commits) before merging into milestone branches and `main`.

---

## Resources

### References

- [Model Context Protocol (MCP) Specification](https://modelcontextprotocol.io/)
- [FastMCP Documentation](https://gofastmcp.com/)
- [SWE-bench Benchmark](https://www.swebench.com/) & [MBPP Dataset](https://github.com/google-research/google-research/tree/master/mbpp)  
- [Sandbox](https://youtu.be/sL_syMmRkoU?si=GwYPiu2SpdAcXnDL)


### AI Usage

AI tools were used during the project for:

- Technical research and concept summaries (`archives/`).
- The SWE-bench benchmark report and its reproducible aggregation/forensic scripts were drafted with AI assistance and are intended for human review.
- Log inspection and failure categorization on SWE-bench runs (`archives/improvement.md`) to refine prompt rules.
- Structuring and formatting project documentation (`README.md`).

All core components — agent orchestration, sandbox AST/runtime security, MCP servers, and Docker lifecycle management — were designed, implemented, and reviewed by the team.
