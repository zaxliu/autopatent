# autopatent

This is an experiment to have the LLM autonomously generate and iterate patent disclosure documents (交底书) until they meet a quality threshold.

## Architecture

The autopatent repo is a **tool library** — it contains the evaluation harness, template, and protocol. Each patent lives in its own **independent git repository** (the "work repo"). The agent runs inside the work repo and calls back to autopatent for evaluation.

Environment variable `AUTOPATENT_ROOT` must point to the autopatent checkout (e.g. `~/code/autopatent`).

## Setup

To set up a new run, work with the user to:

1. **Confirm the idea file**: Ask the user for a directory containing an `idea.md` file (the seed idea: 3-5 lines — name, background pain point, core protection point, optional references).
2. **Derive the tag**: Use the directory name as the tag (e.g. directory `lru_cache/` → tag `lru_cache`).
3. **Initialize the work repo**: If the directory is not already a git repo, run `git init` inside it.
4. **Set up .gitignore**: Copy `$AUTOPATENT_ROOT/patent.gitignore` to `.gitignore` in the work repo (if not already present).
5. **Read the autopatent files**: Read these files from `$AUTOPATENT_ROOT` for full context:
   - `README.md` — repository context.
   - `prepare.py` — fixed evaluation, structure validator, mermaid checker, DOCX converter. Do not modify.
   - `TEMPLATE.md` — the required section structure for every disclosure document.
6. **Initialize results.tsv**: Create `results.tsv` with just the header row. The first iteration will be recorded after it runs.
7. **Confirm and go**: Confirm setup looks good.

Once you get confirmation, kick off the iteration loop.

## The disclosure file

The artifact you produce and iterate is a single Markdown file in the work repo root:

```
<tag>_交底书.md
```

For example, in a work repo at `~/patents/lru_cache/`, you produce `lru_cache_交底书.md`.

**What you CAN do:**
- Edit `<tag>_交底书.md` — this is the only file you edit. Section content, mermaid diagrams, claim wording, examples — everything is fair game.

**What you CANNOT do:**
- Modify `prepare.py`. It is read-only and contains the ground-truth evaluation.
- Modify `TEMPLATE.md`. It defines the required structure.
- Modify the seed `idea.md`.

## Writing rules

These rules apply to every disclosure document you produce:

1. **Strictly follow `TEMPLATE.md`** — every required section must be present in the right order, with the right heading depth.
2. **Clarify before writing** — if the seed idea is ambiguous about scope, target platform, or core mechanism, ask the user before drafting. Do not invent facts.
3. **Two-level bullets in §3.2.x** — under each technical-solution sub-section (3.2.1, 3.2.2, ...), provide two levels of bullet points. The deepest level uses prose to expand technical detail, gives multiple concrete examples, and ends each example list with "等" to preserve scope.
4. **Abstract dependent claims** — §4.2 dependent claims must stay abstract. Do not bake in specific numerical values, brand names, or implementation choices that would narrow the protection scope.
5. **No emojis in mermaid** — mermaid code blocks must contain no emoji characters. Use plain ASCII / CJK only.
6. **Professional register** — no colloquialisms, no metaphors, no marketing language. Patent prose only.

## Evaluation harness

After each edit, run:

```
uv run $AUTOPATENT_ROOT/prepare.py evaluate <tag>_交底书.md > eval.log 2>&1
```

The script prints a summary like this:

```
---
quality_score:        0.87
structure_complete:   1.00
mermaid_valid:        1.00
technical_depth:      0.85
claim_quality:        0.75
issues:               2
---
issue: §3.2.2 missing second-level bullet expansion
issue: §4.2 dependent claim 5 too specific (mentions "INT8")
```

Extract the key metric:

```
grep "^quality_score:" eval.log
```

The threshold for "done" is **`quality_score >= 0.90`**.

## Logging results

Log every iteration to `results.tsv` (tab-separated, NOT comma-separated).

The TSV has a header row and 5 columns:

```
commit	quality_score	issues_count	status	description
```

1. git commit hash (short, 7 chars)
2. quality_score (e.g. `0.870000`) — use `0.000000` for crashes
3. number of issues reported by the harness — use `0` for crashes
4. status: `keep`, `discard`, or `crash`
5. short text description of what this iteration tried

Example:

```
commit	quality_score	issues_count	status	description
a1b2c3d	0.620000	8	keep	initial draft from idea.md
b2c3d4e	0.780000	4	keep	expanded §3.2.1-3 with two-level bullets
c3d4e5f	0.760000	5	discard	added §3.4 alternative embodiments — broke structure
d4e5f6g	0.870000	2	keep	abstracted dependent claims, fixed mermaid emoji
```

`results.tsv` is gitignored in the work repo. It survives across `git reset` so iteration history is preserved.

## The iteration loop

The iteration runs directly on the work repo's main branch.

LOOP UNTIL `quality_score >= 0.90`:

1. Look at the git state: current commit.
2. Read the latest `eval.log` to see the issues list.
3. Edit `<tag>_交底书.md` to address one or more issues.
4. `git add` and `git commit` with a one-line description.
5. Run: `uv run $AUTOPATENT_ROOT/prepare.py evaluate <tag>_交底书.md > eval.log 2>&1`
6. Read out the score: `grep "^quality_score:\|^issues:" eval.log`
7. If `eval.log` is empty or no `quality_score:` line, the run crashed — read the tail of `eval.log` for the stack trace and attempt a fix.
8. Append the result to `results.tsv`.
9. If `quality_score` improved, keep the commit and continue from it.
10. If `quality_score` is equal or worse, `git reset --hard HEAD~1` to revert.

The idea: you are an autonomous patent-drafting agent. Try things, keep what works, discard what doesn't.

**NEVER STOP** before reaching the threshold. Do not pause to ask "should I keep going?". The user expects you to iterate until quality_score >= 0.90 or until you exhaust ideas after many attempts. If you feel stuck, re-read `TEMPLATE.md`, re-read the issues list more carefully, try restructuring rather than tweaking.

**Crash handling**: If a run crashes (e.g., malformed mermaid that breaks the parser), use your judgment. If it's a typo, fix and retry. If the structural change is fundamentally broken, log `crash` and revert.

## Final stage

Once `quality_score >= 0.90`:

1. Run: `uv run $AUTOPATENT_ROOT/prepare.py to_docx <tag>_交底书.md`
2. The script prints the output `.docx` path.
3. Report the path to the user. Stop. Do **not** attempt any submission step — that is out of scope for this framework.
