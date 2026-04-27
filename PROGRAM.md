# autopatent

This is an experiment to have the LLM autonomously generate and iterate patent disclosure documents (交底书) until they meet a quality threshold.

## Architecture

The autopatent repo is a **tool library** — it contains the evaluation harness, template, and protocol. Each patent lives in its own **independent git repository** (the "work repo"). The agent runs inside the work repo and calls back to autopatent for evaluation.

The autopatent repo path is determined automatically: it is the directory containing this `PROGRAM.md` file (i.e. the repo root where the agent session starts). No environment variable is needed.

## Setup

To set up a new run, work with the user to:

0. **Locate autopatent root**: The autopatent root is the directory containing `PROGRAM.md` (i.e. the current working directory when the agent session starts). Store this path for use in subsequent commands.
1. **Confirm language preference**: Ask the user which language they prefer for the run. Use that language for brainstorming, prior-art explanations, research summaries, disclosure drafting, iteration notes, and final reporting unless the user later requests otherwise. The disclosure itself should generally be written in Chinese unless the user explicitly asks for another language.
2. **Confirm the idea file**: Ask the user for a directory containing an `idea.md` file (the seed idea: 3-5 lines — name, background pain point, core protection point, optional references).
3. **Derive the tag**: Use the directory name as the tag (e.g. directory `lru_cache/` → tag `lru_cache`).
4. **Detect resume vs. fresh start**: Check whether the work repo already contains `<tag>_交底书.md` and at least one commit touching it. If so, this is a **resume**: read `results.tsv` (if present) to find the last `keep` commit, evaluate the current disclosure to learn its score, and continue from there — do NOT regenerate the draft from scratch. Otherwise it is a **fresh start**.
5. **Initialize the work repo**: If the directory is not already a git repo, run `git init` inside it.
6. **Set up .gitignore**: Copy `<autopatent_root>/patent.gitignore` to `.gitignore` in the work repo (if not already present).
7. **Read the autopatent files**: Read these files from `<autopatent_root>` for full context:
   - `README.md` — repository context.
   - `prepare.py` — fixed evaluation, structure validator, mermaid checker, DOCX converter. Do not modify.
   - `TEMPLATE.md` — the required section structure for every disclosure document.
8. **Brainstorm with the user**: Based on `idea.md` and the autopatent context, conduct a brainstorming discussion with the user before writing anything. Cover these topics:
   - Core innovation and intended protection scope — what exactly is novel?
   - **Refining the invention title**: the title in `idea.md` is a working title. Propose a more precise/professional title if warranted, and update `idea.md` if the user agrees. Title refinement is allowed ONLY in this brainstorming phase.
   - Technical variants and alternative embodiments worth including.
   - Claim hierarchy design — which aspects become independent vs. dependent claims.
   - **Prior art research** (required step, not optional — see §Prior art research protocol below for the full procedure).
   - Any ambiguities in the seed idea that need clarification.
   After the discussion converges, save the agreed-upon key points to `brainstorm.md` in the work repo for reference during iteration. `brainstorm.md` is gitignored and read-only after creation — do not modify it during the iteration loop.
9. **Initialize results.tsv**: Create `results.tsv` with just the header row (skip if already present from a resumed run).
10. **Confirm and go**: Confirm setup looks good.

Once you get confirmation, kick off the iteration loop.

## Prior art research protocol

Prior art research is the most critical step for patent quality. A shallow search that misses key related work will produce a disclosure with weak differentiation. Follow this multi-round protocol.

### Search strategy: multiple angles per round

Each search round must cover **all** of the following angles. Do not rely on a single query.

1. **Technique-centric**: search for the core technical mechanism (e.g. "circular buffer KV cache RoPE re-encoding").
2. **Problem-centric**: search for the problem being solved (e.g. "zero-copy KV cache eviction contiguous memory").
3. **Application-centric**: search for the target application scenario (e.g. "sliding window attention KV cache management LLM inference").
4. **Implementation-centric**: search for known open-source implementations and their source code (e.g. "Mistral mistral-src rolling buffer cache implementation").
5. **Patent-centric**: search patent databases for related filings (e.g. "patent KV cache circular buffer position encoding").

For each angle, use multiple query variations (synonyms, Chinese/English, different phrasing). Cast a wide net — it is far worse to miss a relevant work than to read an irrelevant one.

### Multi-round convergence

Prior art search runs in **rounds** until convergence:

```
ROUND 1: Initial broad search across all 5 angles above.
         → Identify N related works.
         → For each work: fetch full details (paper, source code, patents).
         → Record findings.

ROUND 2: Informed follow-up search.
         → Use terms, authors, and citations discovered in Round 1.
         → Search for works that cite or are cited by Round 1 findings.
         → Search for the specific differentiating claims you plan to make
           (e.g. if you claim "zero data movement", search explicitly for
           prior art that also claims zero data movement).
         → Record any new findings.

ROUND 3+: Repeat until a round produces NO new relevant works.
```

**Convergence criterion**: a round is "empty" if every search returns only works already recorded. Only then is the prior art phase complete.

**Why multi-round matters**: Round 1 often misses works that use different terminology for similar concepts (e.g. "rolling buffer" vs. "circular queue" vs. "ring buffer"). Round 2 catches these by searching with the vocabulary learned from Round 1 results.

### Depth requirement

For each related work, do not stop at the abstract. Dig into:
- The actual **mechanism** (read method sections, source code if available).
- **What exactly** it does and does not do — enough to write a concrete differentiation paragraph, not just "it's different."
- Whether it covers any of the specific claims you intend to make.

### Storage: research directory

All prior art findings are saved to a `research/` subdirectory in the work repo:

```
<work_repo>/
├── research/
│   ├── prior_art.md           # Summary + comparison table + conclusion
│   ├── 01_<short_name>.md     # Raw notes for related work 1
│   ├── 02_<short_name>.md     # Raw notes for related work 2
│   └── ...
```

**`prior_art.md`** is the index file. It must contain:
- A table linking to each raw document (`01_xxx.md`, `02_xxx.md`, ...)
- A per-work summary: mechanism, differentiation from this invention, citation
- A comparison table (this invention vs. each related work)
- A conclusion stating the novelty gap

**Each `NN_<short_name>.md`** is a raw research note for one related work. It must contain:
- Full bibliographic reference (title, authors, venue, URL)
- Fetch date
- Detailed technical notes (mechanism, algorithm, code excerpts if applicable)
- A differentiation section specific to this invention

The `research/` directory is gitignored (add to `.gitignore` if not already present) so it survives `git reset` like `results.tsv` and `brainstorm.md`.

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
- Modify the seed `idea.md` during the iteration loop. (Title refinement is allowed during the brainstorming phase only — see Setup §7.)

## Writing rules

These rules apply to every disclosure document you produce:

1. **Strictly follow `TEMPLATE.md`** — every required section must be present in the right order, with the right heading depth.
2. **Clarify before writing** — if the seed idea is ambiguous about scope, target platform, or core mechanism, ask the user before drafting. Do not invent facts.
3. **Two-level bullets in §3.2.x** — under each technical-solution sub-section (3.2.1, 3.2.2, ...), provide two levels of bullet points. The deepest level uses prose to expand technical detail, gives multiple concrete examples, and ends each example list with "等" to preserve scope.
4. **Abstract dependent claims** — §4.2 dependent claims must stay abstract. Do not bake in specific numerical values, brand names, or implementation choices that would narrow the protection scope.
5. **No emojis in mermaid** — mermaid code blocks must contain no emoji characters. Use plain ASCII / CJK only.
6. **Professional register** — no colloquialisms, no metaphors, no marketing language. Patent prose only.
7. **Illustrative diagrams in examples** — each implementation example in §3.3 should include at least one explanatory diagram. Prefer ASCII art (memory layouts, data-flow diagrams, state transitions, timing diagrams) inside a fenced code block (` ```text ` or plain ` ``` `). Mermaid diagrams are also acceptable. The goal is to make each example visually concrete, not just prose.

## Evaluation harness

After each edit, run:

```
uv run <autopatent_root>/prepare.py evaluate <tag>_交底书.md > eval.log 2>&1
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
5. Run: `uv run <autopatent_root>/prepare.py evaluate <tag>_交底书.md > eval.log 2>&1`
6. Read out the score: `grep "^quality_score:\|^issues:" eval.log`
7. If `eval.log` is empty or no `quality_score:` line, the run crashed — read the tail of `eval.log` for the stack trace and attempt a fix.
8. Append the result to `results.tsv`.
9. If `quality_score` improved, keep the commit and continue from it.
10. If `quality_score` is equal or worse, `git reset --hard HEAD~1` to revert.

The idea: you are an autonomous patent-drafting agent. Try things, keep what works, discard what doesn't.

**NEVER STOP** before reaching the threshold. Do not pause to ask "should I keep going?". The user expects you to iterate until quality_score >= 0.90 or until you exhaust ideas after many attempts. If you feel stuck, re-read `TEMPLATE.md`, re-read the issues list more carefully, try restructuring rather than tweaking.

**Progress updates**: When drafting the initial disclosure (which can be very long), give the user a brief progress update every few sections (e.g. "基本信息 + §1-2 done, moving to §3"). This keeps the user informed during long generation phases. During the iteration loop, report the score after each evaluation.

**Crash handling**: If a run crashes (e.g., malformed mermaid that breaks the parser), use your judgment. If it's a typo, fix and retry. If the structural change is fundamentally broken, log `crash` and revert.

## Final stage

Once `quality_score >= 0.90`:

1. **Subagent code review** (qualitative gate beyond the numeric score): dispatch a `general-purpose` subagent with a self-contained prompt that includes the absolute paths to `<tag>_交底书.md` and `brainstorm.md`. Ask it to evaluate the disclosure from a patent-quality perspective the harness cannot check, including:
   - Whether the independent claims actually cover the core innovation described in §3.2 and `brainstorm.md` (no scope gaps, no over-narrow language).
   - Whether the prior art differentiation in §2.3 matches the comparison work recorded in `brainstorm.md`.
   - Whether dependent claims, embodiments, and stated beneficial effects are consistent with each other.
   - Technical depth and concreteness of §3.2.x and §3.3 — flagging vague or hand-wavy passages.
   - Any internal contradictions, missing variants discussed in `brainstorm.md`, or claim/embodiment mismatches.
   Tell the subagent to report findings in under 400 words, organized by severity.
2. Show the review to the user. If there are substantive findings, return to the iteration loop to address them (these edits do not need to improve the numeric score). If the user accepts the disclosure as-is, proceed.
3. Run: `uv run <autopatent_root>/prepare.py to_docx <tag>_交底书.md`
4. The script prints the output `.docx` path.
5. Report the path to the user. Stop. Do **not** attempt any submission step — that is out of scope for this framework.
