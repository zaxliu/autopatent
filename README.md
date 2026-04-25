# autopatent

An experiment in autonomous patent disclosure drafting. Inspired by [autoresearch](https://github.com/karpathy/autoresearch) — give the LLM a fixed evaluation harness and a single editable artifact, then let it iterate.

## What it does

Given a 3-5 line seed idea (`idea.md`), an LLM agent autonomously:

1. Drafts a full patent disclosure document (`*_交底书.md`) following the structure in `TEMPLATE.md`.
2. Runs `prepare.py evaluate` to score the draft on four dimensions: structure completeness, mermaid validity, technical depth, and claim abstractness.
3. Edits, commits, and re-evaluates in a loop, keeping improvements and reverting regressions, until `quality_score >= 0.90`.
4. Converts the final markdown to `.docx`.

## Architecture

The autopatent repo is a **tool library** — it contains the evaluation harness, template, and agent protocol. Each patent lives in its own **independent git repository**.

```
autopatent/                     # This repo (tool library)
├── PROGRAM.md                  # Agent protocol
├── prepare.py                  # Evaluation + DOCX conversion
├── TEMPLATE.md                 # Required section structure
└── examples/lru_cache/idea.md  # Example seed

~/patents/lru_cache/            # A patent work repo (separate git repo)
├── idea.md                     # Seed idea
├── lru_cache_交底书.md          # Agent-generated disclosure
├── results.tsv                 # Iteration log (gitignored)
└── eval.log                    # Latest evaluation (gitignored)
```

## Quick start

```bash
# 1. Clone autopatent and install dependencies
git clone <this-repo> && cd autopatent && uv sync
export AUTOPATENT_ROOT=$(pwd)

# 2. Create a patent work directory
mkdir -p ~/patents/my_idea && cd ~/patents/my_idea
git init
cp $AUTOPATENT_ROOT/patent.gitignore .gitignore
# Write your idea.md (3-5 lines: name, pain point, core protection point)

# 3. Open Claude Code in the work directory and tell it:
# "Read $AUTOPATENT_ROOT/PROGRAM.md and start a run"
```

The agent reads `PROGRAM.md`, which is the single source of truth for the protocol, writing rules, evaluation format, and iteration loop.

## Files

| File | Role |
|---|---|
| `PROGRAM.md` | Agent protocol — writing rules, evaluation harness, iteration loop |
| `prepare.py` | Fixed evaluation + DOCX conversion (do not modify) |
| `TEMPLATE.md` | Required section structure (do not modify) |
| `patent.gitignore` | Template .gitignore for patent work repos |
| `pyproject.toml` | Minimal dependencies |
| `examples/lru_cache/idea.md` | A public-domain example seed |

## Manual usage

```bash
# Score an existing disclosure
uv run $AUTOPATENT_ROOT/prepare.py evaluate path/to/disclosure_交底书.md

# Convert to .docx (requires pandoc + optionally mmdc for mermaid rendering)
uv run $AUTOPATENT_ROOT/prepare.py to_docx path/to/disclosure_交底书.md
```

## Design notes

- Each patent is an independent git repo — full isolation, easy parallel runs, clean `git reset` rewinds.
- `results.tsv` tracks every iteration's commit hash + score; it's gitignored so it survives rewinds.
- The agent edits **only** the `*_交底书.md` artifact. Everything else is read-only by protocol.
- No web automation, no organization-specific submission logic — that's intentionally out of scope.
