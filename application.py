"""
application.py — Generate CNIPA-style patent application package from a
disclosure document (交底书.md).

Companion to prepare.py. Like prepare.py, this script does NOT call any LLM:
it provides extraction, scaffolding, lint, and conversion. Creative rewriting
(formalizing claims into "其特征在于" two-part style, compressing the abstract
to ≤300 words, etc.) is done by the agent during an iteration loop, guided by
the TODO markers this script emits.

CLI:
  uv run application.py to_claims     <交底书.md> -o <out.md>
  uv run application.py to_spec       <交底书.md> -o <out.md>
  uv run application.py to_abstract   <交底书.md> -o <out.md>
  uv run application.py to_figures    <交底书.md> -o <dir>
  uv run application.py to_application <交底书.md> -o <dir>
  uv run application.py lint           <application_dir>
  uv run application.py evaluate       <application_dir> [--brainstorm <md>]
  uv run application.py to_docx        <application_dir> [--mode merged|split|both]

Output package layout (under -o <dir>):
  application/
  ├── 00_request.md
  ├── 01_abstract.md
  ├── 02_abstract_figure.md
  ├── 03_claims.md
  ├── 04_spec.md
  └── 05_figures/
      ├── README.md
      ├── fig01.mmd        (mermaid source preserved)
      ├── fig02.txt        (ASCII figures)
      └── ...
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent
TEMPLATES_DIR = REPO_ROOT / "templates" / "application"

# ---------------------------------------------------------------------------
# Disclosure parser — splits 交底书.md into addressable sections
# ---------------------------------------------------------------------------

@dataclass
class Disclosure:
    """In-memory model of a parsed 交底书.md."""
    raw: str
    title: str = ""
    summary: str = ""
    sections: dict[str, str] = field(default_factory=dict)  # heading text -> body
    mermaid_blocks: list[str] = field(default_factory=list)
    ascii_blocks: list[tuple[str, str]] = field(default_factory=list)  # (containing_section, code)

    def get(self, heading: str) -> str:
        return self.sections.get(heading, "")


_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


def parse_disclosure(md_path: Path) -> Disclosure:
    text = md_path.read_text(encoding="utf-8")
    d = Disclosure(raw=text)

    # Title
    m = re.search(r"发明创造的名称\s*[:：]\s*(.+)", text)
    if m:
        d.title = m.group(1).strip()

    # Summary
    m = re.search(r"发明创造的概要\s*[:：]\s*\n([\s\S]+?)(?=\n\s*检索关键词|\n## )", text)
    if m:
        d.summary = m.group(1).strip()

    # Walk headings, slice bodies
    matches = list(_HEADING_RE.finditer(text))
    for i, m in enumerate(matches):
        title = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        d.sections[title] = text[start:end].strip()

    # Mermaid blocks
    d.mermaid_blocks = re.findall(r"```mermaid\s*\n(.*?)\n```", text, re.DOTALL)

    # ASCII / text-fenced code blocks (figures)
    # Track which section they belong to.
    current_section = ""
    in_block = False
    block_lang = ""
    block_buf: list[str] = []
    for line in text.splitlines():
        hm = _HEADING_RE.match(line)
        if hm and not in_block:
            current_section = hm.group(2).strip()
            continue
        fm = re.match(r"^```(\w*)\s*$", line)
        if fm:
            if not in_block:
                in_block = True
                block_lang = fm.group(1)
                block_buf = []
            else:
                in_block = False
                if block_lang in ("text", ""):
                    code = "\n".join(block_buf)
                    if code.strip():
                        d.ascii_blocks.append((current_section, code))
                block_lang = ""
                block_buf = []
            continue
        if in_block:
            block_buf.append(line)

    return d


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read_template(name: str) -> str:
    return (TEMPLATES_DIR / name).read_text(encoding="utf-8")


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _wc_chinese(s: str) -> int:
    """Approximate character count as CNIPA understands it: every CJK char = 1,
    every run of ASCII letters/digits = 1, punctuation = 1."""
    s = re.sub(r"\s+", "", s)
    # Compress consecutive ASCII alphanumerics to a single token
    s = re.sub(r"[A-Za-z0-9]+", "X", s)
    return len(s)


def _strip_html_comments(s: str) -> str:
    return re.sub(r"<!--.*?-->", "", s, flags=re.DOTALL)


def _has_todo(s: str) -> bool:
    return "TODO(agent)" in s


# ---------------------------------------------------------------------------
# Extraction commands
# ---------------------------------------------------------------------------

def cmd_to_claims(disclosure: Path, out: Path) -> int:
    d = parse_disclosure(disclosure)
    tmpl = _read_template("03_claims.md")

    indep = d.get("4.1 独立权利要求")
    dep = d.get("4.2 从属权利要求")
    core = d.get("4.3 核心技术特征")

    # Append source material as commented reference for the agent.
    src_block = []
    src_block.append("\n\n<!-- ====== SOURCE: 交底书 §4.1 独立权利要求 ====== -->\n")
    src_block.append("<!--\n" + indep + "\n-->\n")
    src_block.append("<!-- ====== SOURCE: 交底书 §4.2 从属权利要求 ====== -->\n")
    src_block.append("<!--\n" + dep + "\n-->\n")
    src_block.append("<!-- ====== SOURCE: 交底书 §4.3 核心技术特征 ====== -->\n")
    src_block.append("<!--\n" + core + "\n-->\n")

    out_text = tmpl + "".join(src_block)
    _write_atomic(out, out_text)
    print(f"wrote {out}")
    return 0


def cmd_to_spec(disclosure: Path, out: Path) -> int:
    d = parse_disclosure(disclosure)
    tmpl = _read_template("04_spec.md")

    blocks = [
        ("§1 技术领域", "1. 技术领域"),
        ("§2.1 技术问题的描述", "2.1 技术问题的描述"),
        ("§2.2 现有的解决方案", "2.2 现有的解决方案"),
        ("§2.3 该现有解决方案的缺点", "2.3 该现有解决方案的缺点"),
        ("§2.4 已知的现有方案对比文件列表", "2.4 已知的现有方案对比文件列表"),
        ("§3.1 发明要解决的技术问题", "3.1 发明要解决的技术问题"),
        ("§3.2 技术方案", "3.2 技术方案"),
        ("§3.3 具体实施例", "3.3 具体实施例"),
        ("§3.4 替代实施例及有益效果", "3.4 替代实施例及有益效果"),
        ("§3.5 有益效果", "3.5 有益效果"),
    ]
    src_lines = []
    for label, key in blocks:
        body = d.get(key)
        src_lines.append(f"\n<!-- ====== SOURCE: 交底书 {label} ====== -->\n")
        src_lines.append("<!--\n" + body + "\n-->\n")

    out_text = tmpl + "".join(src_lines)
    _write_atomic(out, out_text)
    print(f"wrote {out}")
    return 0


def cmd_to_abstract(disclosure: Path, out: Path) -> int:
    d = parse_disclosure(disclosure)
    tmpl = _read_template("01_abstract.md")
    src = (
        f"\n<!-- ====== SOURCE: 交底书 发明创造的概要 ====== -->\n"
        f"<!--\n{d.summary}\n-->\n"
        f"<!-- 字符数（近似 CNIPA 计数）: {_wc_chinese(d.summary)} -->\n"
    )
    _write_atomic(out, tmpl + src)
    print(f"wrote {out}")
    return 0


def cmd_to_figures(disclosure: Path, out_dir: Path) -> int:
    d = parse_disclosure(disclosure)
    out_dir.mkdir(parents=True, exist_ok=True)

    figures: list[tuple[str, str, str]] = []  # (kind, caption_src, body)
    for i, mmd in enumerate(d.mermaid_blocks, 1):
        figures.append(("mermaid", f"来自交底书 mermaid 块 #{i}", mmd))
    for i, (sec, ascii_code) in enumerate(d.ascii_blocks, 1):
        figures.append(("ascii", f"来自交底书章节 {sec or '(未知)'}", ascii_code))

    # Write each figure
    readme = ["# 说明书附图集", ""]
    readme.append("<!-- 附图编号、说明与来源由本目录维护，正文应统一引用 \"如图 N 所示\"。 -->")
    readme.append("")
    readme.append("| 图号 | 类型 | 来源 | 文件 |")
    readme.append("| --- | --- | --- | --- |")

    for idx, (kind, src, body) in enumerate(figures, 1):
        fname = f"fig{idx:02d}.{'mmd' if kind == 'mermaid' else 'txt'}"
        (out_dir / fname).write_text(body, encoding="utf-8")
        readme.append(f"| 图 {idx} | {kind} | {src} | `{fname}` |")

    readme.append("")
    readme.append("## 附图说明（待 agent 填写图注）")
    readme.append("")
    for idx, (kind, src, _body) in enumerate(figures, 1):
        readme.append(f"图 {idx} 示出 <TODO(agent): 简要说明本图内容>；")

    _write_atomic(out_dir / "README.md", "\n".join(readme) + "\n")
    print(f"wrote {len(figures)} figure(s) into {out_dir}")
    return 0


def cmd_to_application(disclosure: Path, out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd_to_abstract(disclosure, out_dir / "01_abstract.md")
    cmd_to_claims(disclosure, out_dir / "03_claims.md")
    cmd_to_spec(disclosure, out_dir / "04_spec.md")
    cmd_to_figures(disclosure, out_dir / "05_figures")

    # Request form: copy template + try meta.yaml
    request_tmpl = _read_template("00_request.md")
    meta = _load_meta(disclosure.parent)
    meta_block = ""
    if meta:
        meta_block = "\n<!-- ====== meta.yaml ====== -->\n<!--\n"
        meta_block += json.dumps(meta, ensure_ascii=False, indent=2)
        meta_block += "\n-->\n"
    _write_atomic(out_dir / "00_request.md", request_tmpl + meta_block)

    # Abstract figure pointer (default: figure 1)
    abs_fig = (
        "# 摘要附图\n\n"
        "<!-- TODO(agent): CNIPA 要求摘要附图为说明书附图中的一张。\n"
        "默认选择图 1（通常为总体流程图）。如需更换请改 figure_index。 -->\n\n"
        "figure_index: 1\n"
    )
    _write_atomic(out_dir / "02_abstract_figure.md", abs_fig)

    print(f"\napplication package generated at {out_dir}")
    print("next steps:")
    print("  1. agent fills in TODO blocks across 01_abstract / 03_claims / 04_spec / 05_figures")
    print(f"  2. uv run application.py lint     {out_dir}")
    print(f"  3. uv run application.py evaluate {out_dir}")
    print(f"  4. uv run application.py to_docx  {out_dir}")
    return 0


def _load_meta(work_repo: Path) -> dict:
    """Load project-level meta.yaml from work repo root."""
    try:
        import yaml  # type: ignore
    except ImportError:
        return {}
    project_path = work_repo / "meta.yaml"
    if project_path.exists():
        return yaml.safe_load(project_path.read_text(encoding="utf-8")) or {}
    return {}


# ---------------------------------------------------------------------------
# Lint suite — CNIPA formal rules + AI/algorithm domain rules
# ---------------------------------------------------------------------------

@dataclass
class LintIssue:
    severity: str  # "error" | "warning"
    file: str
    rule: str
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.file}: {self.rule} — {self.message}"


def _lint_abstract(path: Path) -> list[LintIssue]:
    """Lint 01_abstract.md against CNIPA abstract rules."""
    issues: list[LintIssue] = []
    fname = path.name
    if not path.exists():
        issues.append(LintIssue("error", fname, "missing-file", "01_abstract.md not found"))
        return issues
    text = _strip_html_comments(path.read_text(encoding="utf-8"))

    if _has_todo(path.read_text(encoding="utf-8")):
        issues.append(LintIssue("error", fname, "unfilled-todo", "contains TODO(agent) markers"))

    char_count = _wc_chinese(text)
    if char_count > 300:
        issues.append(LintIssue("error", fname, "abstract-length",
                                f"abstract ~{char_count} chars, CNIPA limit is 300"))
    if char_count < 50:
        issues.append(LintIssue("warning", fname, "abstract-short",
                                f"abstract ~{char_count} chars, suspiciously short"))

    promo_words = re.findall(r"(显著|革命性|巨大|颠覆|突破性|最佳|最优|领先)", text)
    if promo_words:
        issues.append(LintIssue("warning", fname, "abstract-promo",
                                f"promotional words: {', '.join(set(promo_words))}"))

    if re.search(r"权利要求\s*\d+", text):
        issues.append(LintIssue("error", fname, "abstract-claim-ref",
                                "abstract must not reference claim numbers"))
    return issues


def _lint_claims(path: Path) -> list[LintIssue]:
    """Lint 03_claims.md against CNIPA claim rules."""
    issues: list[LintIssue] = []
    fname = path.name
    if not path.exists():
        issues.append(LintIssue("error", fname, "missing-file", "03_claims.md not found"))
        return issues
    raw = path.read_text(encoding="utf-8")
    text = _strip_html_comments(raw)

    if _has_todo(raw):
        issues.append(LintIssue("error", fname, "unfilled-todo", "contains TODO(agent) markers"))

    # Two-part form check for independent claims
    indep_section = ""
    m = re.search(r"##\s*独立权利要求\s*\n(.*?)(?=\n##\s|\Z)", text, re.DOTALL)
    if m:
        indep_section = m.group(1)
    if indep_section and "其特征在于" not in indep_section:
        issues.append(LintIssue("error", fname, "claim-two-part",
                                "independent claims must use two-part form (其特征在于)"))

    # Dependent claims must start with "根据权利要求 N"
    dep_section = ""
    m = re.search(r"##\s*从属权利要求\s*\n(.*?)(?=\n##\s|\Z)", text, re.DOTALL)
    if m:
        dep_section = m.group(1)
    dep_claims = re.findall(r"^\d+\.\s*(.*?)$", dep_section, re.MULTILINE)
    for i, claim_text in enumerate(dep_claims):
        if claim_text.strip() and not re.match(r"根据权利要求\s*\d+", claim_text):
            issues.append(LintIssue("warning", fname, "dep-claim-form",
                                    f"dependent claim {i+1} doesn't start with '根据权利要求 N'"))

    # Reference closure: all referenced claim numbers must exist
    defined = set(int(x) for x in re.findall(r"^(\d+)\.", text, re.MULTILINE))
    referenced = set(int(x) for x in re.findall(r"权利要求\s*(\d+)", text))
    dangling = referenced - defined
    if dangling:
        issues.append(LintIssue("error", fname, "claim-ref-dangling",
                                f"referenced but undefined claim(s): {sorted(dangling)}"))

    # Fuzzy words
    fuzzy = re.findall(r"(最佳|优选|可能|大约|大致|约(?=\d))", text)
    if fuzzy:
        issues.append(LintIssue("warning", fname, "claim-fuzzy",
                                f"fuzzy/imprecise words: {', '.join(set(fuzzy))}"))

    # Mapping table check
    if "创新点" not in text or "覆盖权利要求" not in text:
        issues.append(LintIssue("warning", fname, "claim-mapping",
                                "missing innovation-to-claim mapping table"))

    return issues


def _lint_spec(path: Path) -> list[LintIssue]:
    """Lint 04_spec.md against CNIPA specification rules."""
    issues: list[LintIssue] = []
    fname = path.name
    if not path.exists():
        issues.append(LintIssue("error", fname, "missing-file", "04_spec.md not found"))
        return issues
    raw = path.read_text(encoding="utf-8")
    text = _strip_html_comments(raw)

    if _has_todo(raw):
        issues.append(LintIssue("error", fname, "unfilled-todo", "contains TODO(agent) markers"))

    # Five-section structure
    required_sections = ["技术领域", "背景技术", "发明内容", "附图说明", "具体实施方式"]
    for sec in required_sections:
        if sec not in text:
            issues.append(LintIssue("error", fname, "spec-section-missing",
                                    f"required section '{sec}' not found"))

    # Derogatory language about prior art
    derog = re.findall(r"(丧失|毫无|完全不|根本不|低劣|拙劣|落后)", text)
    if derog:
        issues.append(LintIssue("warning", fname, "spec-derog-prior-art",
                                f"potentially derogatory prior art language: {', '.join(set(derog))}"))

    # Mermaid/ASCII code blocks in spec body (should be replaced by "如图 X 所示")
    if "```mermaid" in text or "```text" in text:
        issues.append(LintIssue("warning", fname, "spec-raw-figure",
                                "spec contains raw code blocks — replace with '如图 X 所示' references"))

    return issues


def _lint_figures(fig_dir: Path) -> list[LintIssue]:
    """Lint 05_figures/ directory."""
    issues: list[LintIssue] = []
    fname = "05_figures/"
    if not fig_dir.exists():
        issues.append(LintIssue("error", fname, "missing-dir", "05_figures/ not found"))
        return issues
    readme = fig_dir / "README.md"
    if not readme.exists():
        issues.append(LintIssue("error", fname, "missing-readme", "05_figures/README.md not found"))
    else:
        raw = readme.read_text(encoding="utf-8")
        if _has_todo(raw):
            issues.append(LintIssue("error", fname, "unfilled-todo",
                                    "figure README contains TODO(agent) markers"))
    fig_files = list(fig_dir.glob("fig*"))
    if not fig_files:
        issues.append(LintIssue("warning", fname, "no-figures", "no figure files found"))
    return issues


def _lint_request(path: Path) -> list[LintIssue]:
    """Lint 00_request.md."""
    issues: list[LintIssue] = []
    fname = path.name
    if not path.exists():
        issues.append(LintIssue("error", fname, "missing-file", "00_request.md not found"))
        return issues
    raw = path.read_text(encoding="utf-8")
    if _has_todo(raw):
        issues.append(LintIssue("error", fname, "unfilled-todo", "contains TODO(agent) markers"))
    return issues


def _lint_ai_domain(app_dir: Path) -> list[LintIssue]:
    """AI/algorithm domain-specific lint rules."""
    issues: list[LintIssue] = []

    # Check claims for algorithm-patent pitfalls
    claims_path = app_dir / "03_claims.md"
    if claims_path.exists():
        text = _strip_html_comments(claims_path.read_text(encoding="utf-8"))
        # Pure algorithm / math formula claims (CNIPA rejects)
        if re.search(r"(纯数学|纯算法|数学公式本身)", text):
            issues.append(LintIssue("warning", "03_claims.md", "ai-pure-algo",
                                    "claims may describe pure algorithm without technical effect"))

        # Check for hardware/system grounding in independent claims
        indep_m = re.search(r"##\s*独立权利要求\s*\n(.*?)(?=\n##\s|\Z)", text, re.DOTALL)
        if indep_m:
            indep = indep_m.group(1)
            grounding_terms = ["处理器", "存储器", "计算设备", "服务器", "终端",
                               "装置", "系统", "模块", "电子设备", "内存"]
            has_grounding = any(t in indep for t in grounding_terms)
            if not has_grounding:
                issues.append(LintIssue("warning", "03_claims.md", "ai-no-grounding",
                                        "independent claims lack hardware/system grounding "
                                        "(CNIPA may reject pure method claims for AI inventions)"))

    # Check spec for reproducibility markers
    spec_path = app_dir / "04_spec.md"
    if spec_path.exists():
        text = _strip_html_comments(spec_path.read_text(encoding="utf-8"))
        # Implementation examples should mention concrete parameters
        impl_m = re.search(r"##\s*具体实施方式\s*\n(.*)", text, re.DOTALL)
        if impl_m:
            impl = impl_m.group(1)
            if len(impl.strip()) < 200:
                issues.append(LintIssue("warning", "04_spec.md", "ai-thin-impl",
                                        "具体实施方式 section is very short — "
                                        "AI patents need detailed, reproducible examples"))

    return issues


def cmd_lint(app_dir: Path) -> int:
    """Run full lint suite on an application package directory."""
    all_issues: list[LintIssue] = []

    all_issues.extend(_lint_request(app_dir / "00_request.md"))
    all_issues.extend(_lint_abstract(app_dir / "01_abstract.md"))
    all_issues.extend(_lint_claims(app_dir / "03_claims.md"))
    all_issues.extend(_lint_spec(app_dir / "04_spec.md"))
    all_issues.extend(_lint_figures(app_dir / "05_figures"))
    all_issues.extend(_lint_ai_domain(app_dir))

    errors = [i for i in all_issues if i.severity == "error"]
    warnings = [i for i in all_issues if i.severity == "warning"]

    print(f"lint: {len(errors)} error(s), {len(warnings)} warning(s)")
    print("---")
    for issue in all_issues:
        print(issue)
    print("---")
    return 1 if errors else 0


# ---------------------------------------------------------------------------
# Evaluate — score application package quality
# ---------------------------------------------------------------------------

def _score_completeness(app_dir: Path) -> tuple[float, list[str]]:
    """Check that all required files exist and contain no TODO markers."""
    issues: list[str] = []
    required = [
        "00_request.md", "01_abstract.md", "02_abstract_figure.md",
        "03_claims.md", "04_spec.md",
    ]
    present = 0
    for f in required:
        p = app_dir / f
        if p.exists():
            raw = p.read_text(encoding="utf-8")
            if _has_todo(raw):
                issues.append(f"{f}: still has TODO(agent) markers")
            else:
                present += 1
        else:
            issues.append(f"{f}: missing")

    fig_dir = app_dir / "05_figures"
    if fig_dir.exists() and list(fig_dir.glob("fig*")):
        readme = fig_dir / "README.md"
        if readme.exists() and not _has_todo(readme.read_text(encoding="utf-8")):
            present += 1
        else:
            issues.append("05_figures/README.md: missing or has TODO")
    else:
        issues.append("05_figures/: no figure files")

    total = len(required) + 1  # +1 for figures
    return present / total, issues


def _score_claim_formal(app_dir: Path) -> tuple[float, list[str]]:
    """Score claims on CNIPA formal compliance."""
    issues: list[str] = []
    claims_path = app_dir / "03_claims.md"
    if not claims_path.exists():
        return 0.0, ["03_claims.md not found"]

    text = _strip_html_comments(claims_path.read_text(encoding="utf-8"))
    score_parts = []

    # Two-part form
    if "其特征在于" in text:
        score_parts.append(1.0)
    else:
        score_parts.append(0.0)
        issues.append("independent claims missing two-part form (其特征在于)")

    # At least one independent + dependent
    indep_count = len(re.findall(r"##\s*独立权利要求", text))
    dep_claims = re.findall(r"根据权利要求\s*\d+", text)
    if indep_count >= 1:
        score_parts.append(1.0)
    else:
        score_parts.append(0.0)
        issues.append("no independent claims section")

    if len(dep_claims) >= 3:
        score_parts.append(1.0)
    else:
        score_parts.append(len(dep_claims) / 3.0)
        issues.append(f"only {len(dep_claims)} dependent claim(s), want >= 3")

    # Mapping table
    if "覆盖权利要求" in text:
        score_parts.append(1.0)
    else:
        score_parts.append(0.0)
        issues.append("missing innovation-to-claim mapping table")

    return sum(score_parts) / len(score_parts) if score_parts else 0.0, issues


def _score_spec_structure(app_dir: Path) -> tuple[float, list[str]]:
    """Score spec on CNIPA five-section structure."""
    issues: list[str] = []
    spec_path = app_dir / "04_spec.md"
    if not spec_path.exists():
        return 0.0, ["04_spec.md not found"]

    text = _strip_html_comments(spec_path.read_text(encoding="utf-8"))
    required = ["技术领域", "背景技术", "发明内容", "附图说明", "具体实施方式"]
    present = sum(1 for s in required if s in text)

    for s in required:
        if s not in text:
            issues.append(f"missing section: {s}")

    return present / len(required), issues


def _score_abstract(app_dir: Path) -> tuple[float, list[str]]:
    """Score abstract on CNIPA compliance."""
    issues: list[str] = []
    path = app_dir / "01_abstract.md"
    if not path.exists():
        return 0.0, ["01_abstract.md not found"]

    raw = path.read_text(encoding="utf-8")
    if _has_todo(raw):
        return 0.0, ["abstract still has TODO(agent)"]

    text = _strip_html_comments(raw)
    char_count = _wc_chinese(text)

    length_score = 1.0
    if char_count > 300:
        length_score = max(0.0, 1.0 - (char_count - 300) / 200)
        issues.append(f"abstract too long: ~{char_count} chars")
    elif char_count < 30:
        length_score = 0.3
        issues.append(f"abstract too short: ~{char_count} chars")

    return length_score, issues


def cmd_evaluate(app_dir: Path, brainstorm: Optional[Path] = None) -> int:
    """Evaluate application package quality."""
    s_comp, i_comp = _score_completeness(app_dir)
    s_claim, i_claim = _score_claim_formal(app_dir)
    s_spec, i_spec = _score_spec_structure(app_dir)
    s_abs, i_abs = _score_abstract(app_dir)

    all_issues = i_comp + i_claim + i_spec + i_abs
    quality = (s_comp + s_claim + s_spec + s_abs) / 4.0

    print("---")
    print(f"quality_score:        {quality:.6f}")
    print(f"completeness:         {s_comp:.2f}")
    print(f"claim_formal:         {s_claim:.2f}")
    print(f"spec_structure:       {s_spec:.2f}")
    print(f"abstract_quality:     {s_abs:.2f}")
    print(f"issues:               {len(all_issues)}")
    print("---")
    for issue in all_issues:
        print(f"issue: {issue}")

    if brainstorm and brainstorm.exists():
        print(f"\nnote: brainstorm file provided ({brainstorm}). "
              "Semantic consistency checks require agent review.")

    return 0


# ---------------------------------------------------------------------------
# DOCX export — merged and/or split mode
# ---------------------------------------------------------------------------

def _md_to_docx(src: Path, dst: Path) -> bool:
    """Convert a single markdown file to docx via pypandoc."""
    try:
        import pypandoc
    except ImportError:
        print("error: pypandoc not installed. run `uv sync`.", file=sys.stderr)
        return False

    try:
        extra_args = ["--standalone"]
        # Use mermaid filter from prepare.py if available
        filter_path = REPO_ROOT / "prepare.py"
        if filter_path.exists():
            extra_args.extend(["--filter", str(filter_path)])

        pypandoc.convert_file(
            str(src),
            "docx",
            format="gfm+tex_math_dollars",
            outputfile=str(dst),
            extra_args=extra_args,
        )
        return True
    except Exception as e:
        print(f"warning: conversion failed for {src}: {e}", file=sys.stderr)
        return False


def _build_merged_md(app_dir: Path) -> str:
    """Concatenate application files into one merged markdown."""
    parts: list[str] = []

    file_order = [
        ("00_request.md", "请求书"),
        ("01_abstract.md", "说明书摘要"),
        ("03_claims.md", "权利要求书"),
        ("04_spec.md", "说明书"),
    ]

    for fname, title in file_order:
        fpath = app_dir / fname
        if fpath.exists():
            content = _strip_html_comments(fpath.read_text(encoding="utf-8"))
            parts.append(f"# {title}\n\n{content.strip()}\n")

    # Append figure descriptions from README
    fig_readme = app_dir / "05_figures" / "README.md"
    if fig_readme.exists():
        content = _strip_html_comments(fig_readme.read_text(encoding="utf-8"))
        parts.append(f"# 说明书附图\n\n{content.strip()}\n")

    return "\n\n---\n\n".join(parts)


def cmd_to_docx(app_dir: Path, mode: str = "both") -> int:
    """Export application package to DOCX.

    Modes:
      merged — single combined docx
      split  — one docx per file
      both   — both merged and split
    """
    out_dir = app_dir / "docx"
    out_dir.mkdir(parents=True, exist_ok=True)

    success_count = 0
    total_count = 0

    if mode in ("merged", "both"):
        total_count += 1
        merged_md = _build_merged_md(app_dir)
        merged_path = out_dir / "merged.md"
        _write_atomic(merged_path, merged_md)
        merged_docx = out_dir / "application_merged.docx"
        if _md_to_docx(merged_path, merged_docx):
            print(f"wrote {merged_docx}")
            success_count += 1
        merged_path.unlink(missing_ok=True)

    if mode in ("split", "both"):
        split_files = [
            "00_request.md", "01_abstract.md",
            "03_claims.md", "04_spec.md",
        ]
        for fname in split_files:
            src = app_dir / fname
            if not src.exists():
                continue
            total_count += 1
            dst = out_dir / src.with_suffix(".docx").name
            if _md_to_docx(src, dst):
                print(f"wrote {dst}")
                success_count += 1

    print(f"\ndocx export: {success_count}/{total_count} files converted")
    return 0 if success_count == total_count else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        prog="application.py",
        description="Generate CNIPA-style patent application package from a disclosure document.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # to_claims
    p = sub.add_parser("to_claims", help="Extract claims scaffold from disclosure")
    p.add_argument("disclosure", type=Path, help="path to 交底书.md")
    p.add_argument("-o", "--output", type=Path, default=None, help="output path")

    # to_spec
    p = sub.add_parser("to_spec", help="Extract spec scaffold from disclosure")
    p.add_argument("disclosure", type=Path, help="path to 交底书.md")
    p.add_argument("-o", "--output", type=Path, default=None, help="output path")

    # to_abstract
    p = sub.add_parser("to_abstract", help="Extract abstract scaffold from disclosure")
    p.add_argument("disclosure", type=Path, help="path to 交底书.md")
    p.add_argument("-o", "--output", type=Path, default=None, help="output path")

    # to_figures
    p = sub.add_parser("to_figures", help="Extract figures from disclosure")
    p.add_argument("disclosure", type=Path, help="path to 交底书.md")
    p.add_argument("-o", "--output", type=Path, default=None, help="output directory")

    # to_application
    p = sub.add_parser("to_application", help="Generate full application package")
    p.add_argument("disclosure", type=Path, help="path to 交底书.md")
    p.add_argument("-o", "--output", type=Path, default=None, help="output directory")

    # lint
    p = sub.add_parser("lint", help="Lint application package")
    p.add_argument("app_dir", type=Path, help="path to application/ directory")

    # evaluate
    p = sub.add_parser("evaluate", help="Evaluate application package quality")
    p.add_argument("app_dir", type=Path, help="path to application/ directory")
    p.add_argument("--brainstorm", type=Path, default=None,
                   help="path to brainstorm.md for consistency hints")

    # to_docx
    p = sub.add_parser("to_docx", help="Export application package to DOCX")
    p.add_argument("app_dir", type=Path, help="path to application/ directory")
    p.add_argument("--mode", choices=["merged", "split", "both"], default="both",
                   help="export mode (default: both)")

    args = parser.parse_args()

    if args.cmd == "to_claims":
        out = args.output or Path("03_claims.md")
        return cmd_to_claims(args.disclosure, out)

    if args.cmd == "to_spec":
        out = args.output or Path("04_spec.md")
        return cmd_to_spec(args.disclosure, out)

    if args.cmd == "to_abstract":
        out = args.output or Path("01_abstract.md")
        return cmd_to_abstract(args.disclosure, out)

    if args.cmd == "to_figures":
        out = args.output or Path("05_figures")
        return cmd_to_figures(args.disclosure, out)

    if args.cmd == "to_application":
        out = args.output or Path("application")
        return cmd_to_application(args.disclosure, out)

    if args.cmd == "lint":
        return cmd_lint(args.app_dir)

    if args.cmd == "evaluate":
        return cmd_evaluate(args.app_dir, brainstorm=args.brainstorm)

    if args.cmd == "to_docx":
        return cmd_to_docx(args.app_dir, mode=args.mode)

    return 2


if __name__ == "__main__":
    sys.exit(main())
