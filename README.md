# Jhan-PLMS

My personal learning management system: a knowledge graph of concepts and competencies, evidence-based diagnosis of strengths and gaps, and practice through tasks, quizzes and spaced review.

Status: stage 1 — data schema, sample catalog (2×2 diagonalization) and the `plms` CLI.

## Docs (Polish)

- [docs/ONTOLOGY.md](docs/ONTOLOGY.md) — data model and diagnosis rules (v0.2).
- [docs/SCHEMA.md](docs/SCHEMA.md) — files, events and CLI (v0.1).
- [docs/ROADMAP.md](docs/ROADMAP.md) — plan of work.

## Quick start

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run plms validate
uv run pytest

# Replay the synthetic T_E scenario into a scratch data dir and resume from it
export PLMS_DATA=$(mktemp -d)
uv run bash examples/te_scenario.sh
uv run plms next
uv run plms status --all
uv run plms graph
```

The catalog (`catalog/`) is public. Learner data (the event log) lives outside the repo in `$PLMS_DATA`, default `~/edu/plms-data`.
