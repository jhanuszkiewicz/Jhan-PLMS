# Jhan-PLMS

My personal learning management system: a knowledge graph of concepts and competencies, evidence-based diagnosis of strengths and gaps, and practice through tasks, quizzes and spaced review.

Status: stage 2 — tutor protocol for Pi (`skills/plms-tutor/`) on top of the stage 1 schema, catalog and `plms` CLI.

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

## Learning in Claude Code

The `tutor` output style turns a Claude Code session into a tutor that explains like Claude chat and saves attempts and conversation insights (questions, unclear concepts, recurring errors) to `~/edu/**/postep.yaml`. Setup and details: [docs/TUTOR.md](docs/TUTOR.md).

## Tutor in Pi

```bash
uv tool install --editable .                               # `plms` on PATH, uses this repo's catalog
ln -s "$PWD/skills/plms-tutor" ~/.pi/agent/skills/plms-tutor
ln -s "$PWD/pi/extensions/plms-rubric.ts" ~/.pi/agent/extensions/plms-rubric.ts
```

The `plms-rubric` extension gives the tutor a `plms_rubric` tool whose output (criteria, accept rules, reference solution) reaches the model but is hidden in the TUI, and blocks full `plms show <task>` in bash, so the rubric never appears on screen during an attempt.

Then start Pi in any directory and ask for a PLMS session (or `/skill:plms-tutor`).

The catalog (`catalog/`) is public. Learner data (the event log) lives outside the repo in `$PLMS_DATA`, default `~/edu/plms-data`.
