# canvas-eval

Runs an agent on course questions, once per component config, and stores a trace per
question: the answer, every model call (tokens) and tool call, and the full transcript.
Judging and reporting are not implemented yet. See [SCAFFOLD.md](SCAFFOLD.md) for the layout.

## Run

From the repo root, after `uv sync --all-packages`:

```bash
uv run canvas-eval run \
  --datasets experiments/datasets/smoke.jsonl \
  --components experiments/configs/components/baseline.yaml experiments/configs/components/browse.yaml
```

- `--agent` picks the model config: `configs/agent.yaml` (Claude Haiku, the default) or
  `configs/agent-vllm.yaml` (a local model on vLLM).
- Traces go to `experiments/results/<run_id>/traces.jsonl`, one line per question, written as
  each question finishes. Re-run with `--run-id <run_id>` to resume: answered questions are
  skipped, errored ones run again.
- `--limit N` runs only the first N questions; `--concurrency N` (default 4) runs N at once.
- Every question gets a fresh `canvas-mcp serve` subprocess, started in `server/` so it reads
  `server/.env`. `CANVAS_*` variables in your environment are passed on too.
  `baseline` starts no server.

Keys: `ANTHROPIC_API_KEY` for Claude; the Canvas settings in `server/.env` for every config
except `baseline`.

## Local model (vLLM)

Needs a CUDA GPU. vLLM lives in its own project, [`inference/`](../inference/), outside the uv
workspace, so its pinned dependencies never touch the server's. In one terminal:

```bash
uv run --project inference vllm serve Qwen/Qwen3.5-9B --language-model-only \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3
```

Then run with `--agent experiments/configs/agent-vllm.yaml`. The `model` there must match the
served model. The tool-call parser is model-specific: check the
[vLLM recipe](https://docs.vllm.ai/projects/recipes/) for the model you serve.

`baseline` needs neither a Canvas token nor an API key, so it is the first check of a new model:

```bash
uv run canvas-eval run --agent experiments/configs/agent-vllm.yaml \
  --datasets experiments/datasets/smoke.jsonl --components experiments/configs/components/baseline.yaml
```

## Trace

One JSON object per line (`agent/trace.py`):

| Field | |
|---|---|
| `question_id`, `components` | Which question, which component config (`Components.key`) |
| `provider`, `model` | Which model answered |
| `answer` | The model's final reply; empty unless `stopped_by` is `answer` |
| `stopped_by` | `answer`, `max_turns`, `context_limit` or `error` (with `error` set) |
| `turns` | One per model call: `usage` (input tokens incl. cached, output tokens) and its tool calls |
| `messages` | The full transcript |
| `started_at`, `duration_s` | Wall clock |

Bad tool calls (unknown tool, arguments that are not JSON, a tool that fails) are not errors:
the model gets the error as the tool result and can try again within `max_turns`.
