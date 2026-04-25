# autopatent

An experiment in autonomous patent disclosure drafting. Inspired by [autoresearch](https://github.com/karpathy/autoresearch) — give the LLM a fixed evaluation harness and a single editable artifact, then let it iterate.

## What it does

Given a 3-5 line seed idea (`idea.md`), an LLM agent autonomously:

1. Drafts a full patent disclosure document (`*_交底书.md`) following the structure in `template.md`.
2. Runs `prepare.py evaluate` to score the draft on four dimensions: structure completeness, mermaid validity, technical depth, and claim abstractness.
3. Edits, commits, and re-evaluates in a loop, keeping improvements and reverting regressions, until `quality_score >= 0.90`.
4. Converts the final markdown to `.docx`.

## Quick start

```bash
uv sync
# Open Claude Code (or any agent harness) at the repo root and tell it:
# "Read PROGRAM.md and start a run on examples/lru_cache/idea.md"
```

The agent reads `PROGRAM.md`, which is the single source of truth for the protocol, writing rules, evaluation format, and iteration loop.

## Files

| File | Role |
|---|---|
| `PROGRAM.md` | Agent protocol — writing rules, evaluation harness, iteration loop |
| `prepare.py` | Fixed evaluation + DOCX conversion (do not modify) |
| `TEMPLATE.md` | Required section structure (do not modify) |
| `pyproject.toml` | Minimal dependencies |
| `examples/lru_cache/idea.md` | A public-domain example seed |

## Manual usage

```bash
# Score an existing disclosure
uv run prepare.py evaluate path/to/disclosure_交底书.md

# Convert to .docx (requires pandoc + optionally mmdc for mermaid rendering)
uv run prepare.py to_docx path/to/disclosure_交底书.md
```

## Design notes

- `results.tsv` tracks every iteration's commit hash + score; it's gitignored so it survives `git reset` rewinds.
- The agent edits **only** the `*_交底书.md` artifact. Everything else is read-only by protocol.
- No web automation, no organization-specific submission logic — that's intentionally out of scope.
