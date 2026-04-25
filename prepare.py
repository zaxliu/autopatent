"""
prepare.py — Fixed infrastructure for the autopatent iteration loop.

DO NOT MODIFY. This file is the ground-truth evaluation harness.

CLI:
  uv run prepare.py evaluate <md_path>     # Score the disclosure file
  uv run prepare.py to_docx  <md_path>     # Convert .md -> .docx
  uv run prepare.py mermaid_filter         # Internal: pandoc filter mode

Evaluation produces a single quality_score in [0, 1] that aggregates four
dimensions: structure completeness, mermaid validity, technical depth, and
claim abstractness. Threshold for "done" is defined in program.md.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
TEMPLATE_PATH = REPO_ROOT / "TEMPLATE.md"

# ---------------------------------------------------------------------------
# Template loading
# ---------------------------------------------------------------------------

def load_template() -> list[tuple[int, str]]:
    """Parse template.md and return the ordered list of required headings.

    Returns a list of (level, heading_text) for every '#'/'##'/'###'/'####'
    heading found in the template. The disclosure file must contain every
    one of these (in any order is fine — we only check presence).
    """
    text = TEMPLATE_PATH.read_text(encoding="utf-8")
    headings = []
    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.+?)\s*$", line)
        if not m:
            continue
        level = len(m.group(1))
        title = m.group(2).strip()
        # Skip the template meta-title (the file's own H1, not a required section)
        if level == 1 and title.startswith("交底书章节结构"):
            continue
        # Skip placeholder/example headings (those containing < > or example markers)
        if "<" in title or "示例" in title or title.startswith("实施例"):
            continue
        if title.startswith("替代实施例"):
            continue
        if title.startswith("3.2.") and not re.match(r"^3\.2\.\d+\s+", title):
            # Skip 3.2.x example placeholders that weren't real numbered ones
            pass
        headings.append((level, title))
    return headings


# ---------------------------------------------------------------------------
# Validators (each returns (score in [0,1], list of issue strings))
# ---------------------------------------------------------------------------

def validate_structure(md: str) -> tuple[float, list[str]]:
    required = load_template()
    md_headings = set()
    for line in md.splitlines():
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m:
            md_headings.add(m.group(2).strip())

    missing = []
    for _level, title in required:
        if title not in md_headings:
            missing.append(title)

    total = len(required)
    present = total - len(missing)
    score = present / total if total else 1.0
    issues = [f"missing required section: {t}" for t in missing]
    return score, issues


def validate_mermaid(md: str) -> tuple[float, list[str]]:
    """Static checks for mermaid blocks: no emoji, basic block closure."""
    issues: list[str] = []
    blocks = re.findall(r"```mermaid\s*\n(.*?)\n```", md, re.DOTALL)
    if not blocks:
        # No mermaid block is OK — full credit but flag as informational
        return 1.0, []

    # Emoji detection: anything in the supplementary multilingual plane
    # plus the common BMP emoji ranges.
    emoji_re = re.compile(
        r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]"
    )

    bad_blocks = 0
    for i, block in enumerate(blocks, 1):
        block_issues = []
        if emoji_re.search(block):
            block_issues.append("contains emoji")
        # Very loose syntax sanity: must declare a diagram type on first non-blank line
        first_line = next((l.strip() for l in block.splitlines() if l.strip()), "")
        valid_starts = (
            "graph", "flowchart", "sequenceDiagram", "classDiagram",
            "stateDiagram", "erDiagram", "journey", "gantt", "pie",
            "gitGraph", "mindmap", "timeline",
        )
        if not any(first_line.startswith(s) for s in valid_starts):
            block_issues.append(f"unrecognized diagram type: {first_line!r}")
        if block_issues:
            bad_blocks += 1
            for bi in block_issues:
                issues.append(f"mermaid block #{i}: {bi}")

    score = 1.0 - (bad_blocks / len(blocks))
    return score, issues


def score_technical_depth(md: str) -> tuple[float, list[str]]:
    """Each §3.2.x sub-section must contain two-level bullet points,
    and the second-level bullets should end with '等' as a scope marker."""
    issues: list[str] = []
    # Find all #### 3.2.x sections
    pattern = re.compile(
        r"^####\s+(3\.2\.\d+)[^\n]*\n(.*?)(?=^####\s|^###\s|^##\s|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    sections = pattern.findall(md)
    if not sections:
        return 0.0, ["no §3.2.x sub-sections found"]

    if len(sections) < 3:
        issues.append(
            f"expected at least 3 §3.2.x sub-sections, found {len(sections)}"
        )

    fully_compliant = 0
    for sec_id, body in sections:
        lines = body.splitlines()
        has_l1 = any(re.match(r"^\s*-\s+\S", l) and not l.startswith("  ") for l in lines)
        has_l2 = any(re.match(r"^\s{2,}-\s+\S", l) for l in lines)
        deng_marker = "等" in body
        if has_l1 and has_l2 and deng_marker:
            fully_compliant += 1
        else:
            missing = []
            if not has_l1: missing.append("level-1 bullets")
            if not has_l2: missing.append("level-2 bullets")
            if not deng_marker: missing.append("'等' scope marker")
            issues.append(f"§{sec_id} missing: {', '.join(missing)}")

    target = max(3, len(sections))
    score = fully_compliant / target
    return min(score, 1.0), issues


def score_claim_quality(md: str) -> tuple[float, list[str]]:
    """§4.1 needs >=2 independent claims; §4.2 needs >=3 dependent claims
    that are abstract (no specific brand/numerical commitments)."""
    issues: list[str] = []

    def section_body(heading: str) -> str:
        m = re.search(
            rf"^###\s+{re.escape(heading)}[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)",
            md, re.MULTILINE | re.DOTALL,
        )
        return m.group(1) if m else ""

    indep = section_body("4.1 独立权利要求")
    dep = section_body("4.2 从属权利要求")

    indep_claims = re.findall(r"权利要求\s*\d+", indep)
    dep_claims = re.findall(r"权利要求\s*\d+", dep)

    score_parts = []

    # Independent claims: want >= 2
    if len(indep_claims) >= 2:
        score_parts.append(1.0)
    elif len(indep_claims) == 1:
        score_parts.append(0.5)
        issues.append("§4.1 only 1 independent claim, expected >= 2")
    else:
        score_parts.append(0.0)
        issues.append("§4.1 contains no recognizable independent claims")

    # Dependent claims: want >= 3
    if len(dep_claims) >= 3:
        score_parts.append(1.0)
    else:
        score_parts.append(len(dep_claims) / 3.0)
        issues.append(
            f"§4.2 has {len(dep_claims)} dependent claim(s), expected >= 3"
        )

    # Abstractness: penalize over-specific tokens in dependent claims.
    too_specific_patterns = [
        (r"\b(INT4|INT8|FP16|FP32|BF16)\b", "specific precision"),
        (r"\b\d+\s*(MB|GB|KB|ms|μs|us|GHz|MHz)\b", "specific magnitude"),
        (r"\b(NVIDIA|Intel|AMD|Qualcomm|Apple|Google|Microsoft)\b", "specific vendor"),
    ]
    abstract_penalty = 0
    for pat, label in too_specific_patterns:
        if re.search(pat, dep, re.IGNORECASE):
            abstract_penalty += 1
            issues.append(f"§4.2 too specific ({label}): {pat}")
    abstract_score = max(0.0, 1.0 - 0.25 * abstract_penalty)
    score_parts.append(abstract_score)

    return sum(score_parts) / len(score_parts), issues


# ---------------------------------------------------------------------------
# Aggregator + CLI
# ---------------------------------------------------------------------------

def evaluate(md_path: str) -> int:
    p = Path(md_path)
    if not p.exists():
        print(f"error: file not found: {md_path}", file=sys.stderr)
        return 2
    md = p.read_text(encoding="utf-8")

    s_struct, i_struct = validate_structure(md)
    s_mer, i_mer = validate_mermaid(md)
    s_tech, i_tech = score_technical_depth(md)
    s_claim, i_claim = score_claim_quality(md)

    issues = i_struct + i_mer + i_tech + i_claim
    quality = (s_struct + s_mer + s_tech + s_claim) / 4.0

    print("---")
    print(f"quality_score:        {quality:.6f}")
    print(f"structure_complete:   {s_struct:.2f}")
    print(f"mermaid_valid:        {s_mer:.2f}")
    print(f"technical_depth:      {s_tech:.2f}")
    print(f"claim_quality:        {s_claim:.2f}")
    print(f"issues:               {len(issues)}")
    print("---")
    for issue in issues:
        print(f"issue: {issue}")
    return 0


def to_docx(md_path: str) -> int:
    try:
        import pypandoc
    except ImportError:
        print("error: pypandoc not installed. run `uv sync`.", file=sys.stderr)
        return 2

    src = Path(md_path)
    if not src.exists():
        print(f"error: file not found: {md_path}", file=sys.stderr)
        return 2

    dst = src.with_suffix(".docx")
    print(f"converting {src} -> {dst} ...")
    try:
        pypandoc.convert_file(
            str(src),
            "docx",
            format="gfm+tex_math_dollars",
            outputfile=str(dst),
            extra_args=[
                "--standalone",
                "--filter", str(REPO_ROOT / "prepare.py"),
            ],
            # When pandoc invokes this script as a filter, we re-enter via
            # the mermaid_filter subcommand sentinel below.
        )
    except Exception as e:
        print(f"conversion failed: {e}", file=sys.stderr)
        return 1
    print(f"output: {dst}")
    return 0


def mermaid_filter() -> int:
    """Pandoc filter: convert ```mermaid``` code blocks to images via mmdc.

    Renders are cached in mermaid-images/ keyed by content hash.
    """
    try:
        from pandocfilters import (
            toJSONFilter, Para, Image, get_caption, get_extension,
        )
    except ImportError:
        # Pandoc invoked us but pandocfilters isn't installed — pass through.
        sys.stdin.read()
        sys.stdout.write("")
        return 0

    import hashlib

    cache_dir = REPO_ROOT / "mermaid-images"
    cache_dir.mkdir(exist_ok=True)
    mermaid_bin = os.environ.get("MERMAID_BIN", "mmdc")

    def filter_fn(key, value, fmt, _meta):
        if key != "CodeBlock":
            return None
        [[ident, classes, keyvals], code] = value
        if "mermaid" not in classes:
            return None
        caption, typef, kv = get_caption(keyvals)
        ext = get_extension(fmt, "png", html="svg", latex="png")
        digest = hashlib.sha1(code.encode("utf-8")).hexdigest()[:12]
        src = cache_dir / f"{digest}.mmd"
        dst = cache_dir / f"{digest}.{ext}"
        if not dst.exists():
            src.write_text(code, encoding="utf-8")
            try:
                subprocess.check_call(
                    [mermaid_bin, "-i", str(src), "-o", str(dst)],
                    stdout=sys.stderr,
                )
            except FileNotFoundError:
                sys.stderr.write(
                    f"warning: {mermaid_bin} not found; mermaid block left unrendered\n"
                )
                return None
            except Exception as e:
                sys.stderr.write(f"warning: mermaid render failed: {e}\n")
                return None
        return Para([Image([ident, [], kv], caption, [str(dst), typef])])

    toJSONFilter(filter_fn)
    return 0


def _is_pandoc_filter_invocation() -> bool:
    # Pandoc invokes filters with a single argv (the output format).
    # We disambiguate by checking if stdin is a pipe and argv looks like a format.
    return (
        not sys.stdin.isatty()
        and len(sys.argv) >= 2
        and sys.argv[1] not in {"evaluate", "to_docx", "mermaid_filter"}
    )


def main() -> int:
    if _is_pandoc_filter_invocation():
        return mermaid_filter()

    parser = argparse.ArgumentParser(prog="prepare.py")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_eval = sub.add_parser("evaluate", help="score a disclosure markdown file")
    p_eval.add_argument("md_path")

    p_doc = sub.add_parser("to_docx", help="convert disclosure markdown to .docx")
    p_doc.add_argument("md_path")

    sub.add_parser("mermaid_filter", help="run as a pandoc filter (internal)")

    args = parser.parse_args()
    if args.cmd == "evaluate":
        return evaluate(args.md_path)
    if args.cmd == "to_docx":
        return to_docx(args.md_path)
    if args.cmd == "mermaid_filter":
        return mermaid_filter()
    return 2


if __name__ == "__main__":
    sys.exit(main())
