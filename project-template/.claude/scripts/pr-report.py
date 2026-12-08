#!/usr/bin/env python3
"""Visual report for one change: the design brief and the pull request report.

Reads the change's design file (changes/<NNN-name>/design.json, written by the Lead), git
(files changed against the base branch, commits and their Agent: trailers) and test results
(JUnit XML from Vitest, Playwright or pytest), and writes:

  --md   Markdown with Mermaid diagrams. GitHub renders it in a pull request body or comment,
         on the web and in the mobile app. This is what the admin reviews.
  --html The same report as one page you open in a browser (Mermaid from a CDN).

Two modes:
  --mode brief   design brief for the architecture approval stop (no tests yet)
  --mode full    full report: architecture, where it changed, tests, security, timeline, to-do

Examples:
  python3 .claude/scripts/pr-report.py --mode brief --md /tmp/brief.md
  python3 .claude/scripts/pr-report.py --junit 'reports/junit/*.xml' --check lint=success \
      --check tests=failure --md /tmp/report.md --html /tmp/report.html

Only Python 3 and git. Never reads or prints .env* files.
"""
import argparse, datetime, glob, hashlib, html, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET

MARKER = "<!-- agent-pr-report -->"
MERMAID_CDN = "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"
LAYERS = [  # (label, regex on path) used when the design file does not place a file
    ("Tests", r"(^|/)(tests?|__tests__|e2e|spec)/|\.(test|spec)\.[jt]sx?$|(^|/)test_[^/]+\.py$"),
    ("Pages and UI", r"(^|/)app/.*(page|layout|loading|error)\.[jt]sx?$|(^|/)components?/|\.css$"),
    ("Server", r"(^|/)app/.*(route|actions?)\.[jt]sx?$|(^|/)(server|api|actions)/|\.py$"),
    ("Database", r"(^|/)(db|drizzle|prisma|migrations|alembic)/|schema\.[jt]s$"),
    ("Email", r"(^|/)emails?/"),
    ("CI and config", r"^\.github/|^\.claude/|(^|/)[^/]*\.config\.[cm]?[jt]s$|package\.json$|pyproject\.toml$"),
    ("Library", r"(^|/)lib/|(^|/)utils?/"),
]
STATUS_WORD = {"success": "passed", "failure": "failed", "cancelled": "cancelled", "skipped": "skipped", "": "not run"}


# ------------------------------------------------------------------ helpers -------------
def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else ""


def is_env(path):
    return path.rstrip("/").split("/")[-1].startswith(".env")


RID = re.compile(r"(?<![A-Za-z0-9])[Rr]-?(\d+)(?!\d)")  # R3, R-3, test_r3_x


def rnum(s):
    """'R-3', 'R3', 'r3' -> '3'."""
    m = re.match(r"\s*[Rr]-?(\d+)", str(s))
    return m.group(1) if m else None


EARS_START = ("when ", "while ", "if ", "where ", "the ", "a ", "an ", "each ", "every ")


def ears_problem(text):
    """Why a requirement is not an EARS sentence, or None when it is one.
    Patterns: The <system> shall ... | When <trigger>, the <system> shall ... |
    While <state>, ... | If <condition>, then ... | Where <feature>, ... (combinations allowed)."""
    t = " ".join(str(text or "").split())
    low = t.lower()
    if not t:
        return "empty"
    n = len(re.findall(r"\bshall\b", low))
    if n == 0:
        return "no 'shall': write 'the system shall ...'"
    if n > 1:
        return "more than one 'shall': split it into one requirement per behaviour"
    if not low.startswith(EARS_START):
        return "must start with When, While, If, Where, or the subject ('The system shall ...')"
    pre = low[:re.search(r"\bshall\b", low).start()]
    if low.startswith(("when ", "while ", "if ", "where ")) and "," not in pre:
        return "put a comma between the condition and the response ('When ..., the system shall ...')"
    if low.startswith("if ") and not re.search(r",\s*then\b", pre):
        return "an 'If' requirement needs ', then the system shall ...'"
    return None


def ears_issues(d):
    """[(label, reason)] for every requirement that is not EARS."""
    return [(label(r, "text"), why) for r in d.get("requirements", [])
            if (why := ears_problem(r.get("text")))]


def label(item, key="title"):
    """Never a bare id: 'R1 · text'."""
    i, t = item.get("id", ""), item.get(key) or item.get("text") or ""
    return f"{i} · {t}" if i else t


def mm(text):
    """Make text safe inside a quoted Mermaid label."""
    return str(text).replace('"', "'").replace("\n", " ")


def find_base(arg):
    for ref in ([arg] if arg else []) + ["origin/main", "main", "origin/master", "master"]:
        if ref and git("rev-parse", "--verify", "--quiet", ref + "^{commit}").strip():
            return ref
    return None


def find_design(path, base):
    if path:
        return path
    changed = git("diff", "--name-only", f"{base}...HEAD") if base else ""
    changed += git("diff", "--name-only") + git("ls-files", "--others", "--exclude-standard")
    hits = sorted({p for p in changed.split("\n") if re.match(r"^changes/[^/]+/design\.json$", p)})
    # Only a design that belongs to this branch; an older merged one would describe another change.
    return hits[-1] if hits else None


# ------------------------------------------------------------------ data ----------------
def changed_files(base):
    out = []
    if not base:
        return out
    for line in git("diff", "--numstat", "-M", f"{base}...HEAD").splitlines():
        a, d, p = (line.split("\t") + ["", "", ""])[:3]
        if "=>" in p:  # rename: keep the new path
            p = re.sub(r"\{[^}]*=> ([^}]*)\}", r"\1", p).split(" => ")[-1]
        if not p or is_env(p):
            continue
        out.append({"path": p, "add": a, "del": d})
    status = {}
    for line in git("diff", "--name-status", "-M", f"{base}...HEAD").splitlines():
        parts = line.split("\t")
        status[parts[-1]] = {"A": "new", "D": "deleted", "R": "moved"}.get(parts[0][0], "changed")
    for f in out:
        f["kind"] = status.get(f["path"], "changed")
    return out


def commits(base):
    if not base:
        return []
    fmt = "%H%x1f%cI%x1f%s%x1f%(trailers:key=Agent,valueonly,separator=%x2c)%x1e"
    res = []
    for rec in git("log", "--reverse", f"--format={fmt}", f"{base}..HEAD").split("\x1e"):
        parts = rec.strip().split("\x1f")
        if len(parts) >= 3:
            res.append({"sha": parts[0][:7], "at": parts[1], "msg": parts[2],
                        "agent": (parts[3].strip() if len(parts) > 3 else "") or "unknown"})
    return res


def tier_of(path, name):
    s = f"{path} {name}".lower()
    if re.search(r"(^|/)e2e/|\.spec\.[jt]sx?|playwright|browser", s):
        return "Browser"
    if re.search(r"\.int\.|/integration/|\.live\.|live|integration", s):
        return "Integration"
    return "Unit"


def junit(patterns):
    tests = []
    for pat in patterns:
        for fn in sorted(glob.glob(pat, recursive=True)):
            try:
                root = ET.parse(fn).getroot()
            except Exception as e:
                print(f"pr-report: skipped {fn}: {e}", file=sys.stderr)
                continue
            for tc in root.iter("testcase"):
                name, cls = tc.get("name", ""), tc.get("classname", "")
                path = tc.get("file", "") or cls
                if tc.find("failure") is not None or tc.find("error") is not None:
                    res = "failed"
                elif tc.find("skipped") is not None:
                    res = "skipped"
                else:
                    res = "passed"
                tests.append({"name": name, "file": path, "cls": cls, "tier": tier_of(path + " " + fn, cls), "result": res})
    return tests


def scope_tests(tests, files):
    """Keep only tests from test files added or changed on this branch, so an R1 test from an
    earlier change cannot prove this change's R1. Tests whose file is unknown are dropped."""
    changed = [f["path"] for f in files if f.get("kind") != "deleted"]
    def hit(t):
        cands = {c for c in (t["file"], t.get("cls", ""), t.get("cls", "").replace(".", "/") + ".py") if c}
        return any(p == c or p.endswith("/" + c) or c.endswith("/" + p) or c.endswith(p) for p in changed for c in cands)
    return [t for t in tests if hit(t)]


def layer_for(path, comps):
    for c in comps:
        cp = c.get("path", "")
        if cp and (path == cp or path.startswith(cp.rstrip("/") + "/")):
            return c.get("layer") or c.get("name")
    for lab, rx in LAYERS:
        if re.search(rx, path):
            return lab
    return "Other"


def diff_link(repo, pr, path):
    if not (repo and pr):
        return None
    return f"https://github.com/{repo}/pull/{pr}/files#diff-{hashlib.sha256(path.encode()).hexdigest()}"


# ------------------------------------------------------------------ sections ------------
# A section is (title, open?, [blocks]); a block is ("p", text) | ("mermaid", src) |
# ("table", headers, rows) | ("list", items). Rendered to Markdown and HTML.

def architecture_mermaid(d):
    arch = d.get("architecture", {})
    comps, edges = arch.get("components", []), arch.get("edges", [])
    if not comps:
        return None
    lines = ["flowchart LR"]
    for c in comps:
        sub = f"<br/>{mm(c['path'])}" if c.get("path") else ""
        lines.append(f'  {c["id"]}["{mm(c.get("name", c["id"]))}{sub}"]:::{c.get("status", "existing")}')
    for e in edges:
        lab = f'|"{mm(e["label"])}"|' if e.get("label") else ""
        lines.append(f'  {e["from"]} -->{lab} {e["to"]}')
    lines += ["  classDef new fill:#fde2e4,stroke:#c1121f,stroke-width:2px,color:#10131a",
              "  classDef changed fill:#dbeafe,stroke:#0b4f8a,stroke-width:2px,color:#10131a",
              "  classDef existing fill:#eef0f3,stroke:#8a8f99,color:#10131a",
              "  classDef removed fill:#f3f3f3,stroke:#8a8f99,stroke-dasharray:4 3,color:#6b7280"]
    return "\n".join(lines)


def sec_architecture(d, files):
    blocks = []
    src = architecture_mermaid(d)
    if src:
        blocks += [("mermaid", src), ("p", "Red: new. Blue: changed. Grey: already there. Dashed: removed.")]
    else:
        blocks.append(("p", "No architecture in the design file yet."))
    comps = d.get("architecture", {}).get("components", [])
    if files:
        changed = {f["path"] for f in files}
        missing = [c for c in comps if c.get("status") in ("new", "changed") and c.get("path")
                   and not any(p == c["path"] or p.startswith(c["path"].rstrip("/") + "/") for p in changed)]
        # Only the approved architecture counts as the plan. An implementation entry counts only
        # when it names an approved component it belongs to (a helper inside that component).
        ids = {c["id"] for c in comps if c.get("status") != "removed"}
        planned = {c.get("path") for c in comps if c.get("path")}
        planned |= {i.get("path") for i in d.get("implementation", []) if i.get("component") in ids}
        extra = [f["path"] for f in files if layer_for(f["path"], []) not in ("Tests", "CI and config")
                 and not f["path"].startswith("changes/")
                 and not any(f["path"] == p or f["path"].startswith(str(p).rstrip("/") + "/") for p in planned if p)]
        if missing or extra:
            items = [f"Planned but not changed: {c['name']} ({c['path']})" for c in missing]
            items += [f"Changed but not in the plan: {p}" for p in extra]
            blocks += [("p", "**Plan vs build.** Differences to check:"), ("list", items)]
        else:
            blocks.append(("p", "**Plan vs build.** Every planned part was built, and nothing outside the plan changed."))
    for key, title in (("externals", "Outside services"), ("data_changes", "Data changes"),
                       ("guardrails", "Guardrails"), ("risks", "Risks")):
        items = d.get(key) or []
        if items:
            blocks.append(("p", f"**{title}**"))
            blocks.append(("list", [x if isinstance(x, str) else
                                    " · ".join(str(v) for v in x.values() if v) for x in items]))
    after = d.get("changes_after_approval") or []
    if after:
        blocks += [("p", "**Changed after your approval**"),
                   ("table", ["What", "Why", "Approved"], [[a.get("what", ""), a.get("why", ""),
                     f"{a.get('approved_by', 'not yet')} {a.get('at', '')}".strip()] for a in after])]
    return ("1. Architecture", True, blocks)


def sec_requirements(d, tests):
    rows = []
    for r in d.get("requirements", []):
        n = rnum(r.get("id", ""))
        mine = [t for t in tests if n and n in RID.findall(t["name"])]
        if tests or d.get("_full"):
            if not mine:
                res = "missing"
            elif any(t["result"] == "failed" for t in mine):
                res = "failed"
            elif all(t["result"] == "skipped" for t in mine):
                res = "skipped"
            else:
                res = "proven"
            tiers = ", ".join(sorted({t["tier"] for t in mine})) or "none"
            rows.append([label(r, "text"), r.get("risk", ""), f"{len(mine)} ({tiers})", res])
        else:
            rows.append([label(r, "text"), r.get("risk", ""), r.get("tests", "")])
    return rows


def sec_where(d, files, repo, pr):
    if not files:
        return ("2. Where it changed", True, [("p", "No committed changes against the base yet.")])
    comps = d.get("architecture", {}).get("components", [])
    what = {i.get("path"): i.get("what", "") for i in d.get("implementation", [])}
    groups = {}
    for f in files:
        groups.setdefault(layer_for(f["path"], comps), []).append(f)
    blocks = [("p", f"{len(files)} files. Click a file to open its diff.")]
    for g in sorted(groups, key=lambda x: (x == "Tests", x == "Other", x)):
        rows = []
        for f in groups[g]:
            link = diff_link(repo, pr, f["path"])
            rows.append([f["kind"], ("link", f["path"], link) if link else ("code", f["path"]),
                         f"+{f['add']} −{f['del']}", what.get(f["path"], "")])
        blocks += [("p", f"**{g}**"), ("table", ["", "File", "Lines", "What it does"], rows)]
    return (f"2. Where it changed ({len(files)} files)", True, blocks)


def sec_tests(d, tests):
    blocks = []
    if tests:
        by = {}
        for t in tests:
            by.setdefault(t["tier"], {"passed": 0, "failed": 0, "skipped": 0})[t["result"]] += 1
        rows = [[tier, str(sum(v.values())), str(v["passed"]), str(v["failed"]), str(v["skipped"])]
                for tier, v in sorted(by.items(), key=lambda x: ["Unit", "Integration", "Browser"].index(x[0]))]
        budget = (d.get("test_plan") or {}).get("budget")
        note = f" Budget for this change: about {budget}." if budget else ""
        blocks += [("p", f"{len(tests)} tests in the test files this change added or changed.{note} "
                         "The whole suite's result is the tests check above."),
                   ("table", ["Level", "Tests", "Passed", "Failed", "Skipped"], rows)]
        failed = [t for t in tests if t["result"] == "failed"]
        if failed:
            blocks += [("p", "**Failing**"), ("list", [f"{t['name']} ({t['file']})" for t in failed[:30]])]
    else:
        blocks.append(("p", "No test results were given to this report."))
    req = sec_requirements(dict(d, _full=True), tests)
    if req:
        blocks += [("p", "**Every requirement and the tests that prove it**"),
                   ("table", ["Requirement", "Risk", "Tests", "Result"], req)]
    return ("3. Tests", True, blocks)


def sec_security(d):
    rv = d.get("review") or {}
    checks, findings = rv.get("security_checks") or [], rv.get("findings") or []
    blocks = []
    if checks:
        blocks.append(("table", ["Area", "What the reviewer checked", "Result"],
                       [[c.get("area", ""), c.get("checked", ""), c.get("result", "")] for c in checks]))
    if findings:
        blocks += [("p", "**Review findings**"),
                   ("table", ["Finding", "Area", "Severity", "Status", "Where"],
                    [[label(f), f.get("area", ""), f.get("severity", ""), f.get("status", ""), f.get("file", "")]
                     for f in findings])]
    if not blocks:
        blocks.append(("p", "The reviewer has not run yet."))
    return ("4. Security and review", bool(findings or checks), blocks)


def sec_timeline(d, cmts):
    rows = []
    for t in d.get("timeline", []):
        if t.get("start") and t.get("end"):
            rows.append((t.get("agent", "lead"), t.get("step", ""), t["start"], t["end"]))
    by = {}
    for c in cmts:
        by.setdefault(c["agent"], []).append(c)
    for agent, cs in by.items():
        rows.append((agent, f"{len(cs)} commit{'s' if len(cs) != 1 else ''}", cs[0]["at"], cs[-1]["at"]))
    blocks = []
    if rows:
        def fmt(s):
            try:
                return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
            except ValueError:
                return s
        g = ["gantt", "  dateFormat YYYY-MM-DD HH:mm", "  axisFormat %d %b %H:%M", "  todayMarker off"]
        for agent in dict.fromkeys(r[0] for r in rows):
            g.append(f"  section {re.sub(r'[:#;]', ' ', agent)}")
            for a, step, s, e in rows:
                if a == agent:
                    s2, e2 = fmt(s), fmt(e)
                    if e2 <= s2:  # a single moment: show 10 minutes
                        e2 = (datetime.datetime.strptime(s2, "%Y-%m-%d %H:%M") + datetime.timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M")
                    g.append(f"  {re.sub(r'[:#;]', ' ', step) or agent} : {s2}, {e2}")
        blocks.append(("mermaid", "\n".join(g)))
    if cmts:
        blocks.append(("table", ["Commit", "Agent", "When", "Message"],
                       [[("code", c["sha"]), c["agent"], c["at"][:16].replace("T", " "), c["msg"]] for c in cmts[-40:]]))
    if not blocks:
        blocks.append(("p", "No agent activity recorded yet."))
    return ("5. Agent timeline", False, blocks)


def sec_todo(d):
    acts = [a for a in d.get("actions", []) if a.get("status") != "done"]
    done = [a for a in d.get("actions", []) if a.get("status") == "done"]
    env = [e for e in d.get("env_vars", []) if e.get("status") != "added"]
    blocks = []
    if acts:
        rows = [[label(a), a.get("why", ""), a.get("blocks", ""),
                 " ".join(f"{i + 1}. {s}" for i, s in enumerate(a.get("steps", [])))] for a in acts]
        blocks.append(("table", ["Item", "Why", "Blocks", "Steps"], rows))
    if env:
        blocks += [("p", "**Env variables you must add by hand** (names only, never values)"),
                   ("table", ["Name", "What for", "Where"],
                    [[("code", e.get("name", "")), e.get("purpose", ""), e.get("where", "")] for e in env])]
    if done:
        blocks += [("p", "**Done**"), ("list", [label(a) for a in done])]
    if not blocks:
        blocks.append(("p", "Nothing needs you except the merge."))
    return ("6. Your to-do", True, blocks)


def verdict(d, checks, tests, files):
    why = []
    ap = (d.get("approval") or {}).get("status")
    if ap != "approved" and d.get("route") not in ("trivial", "review") and d:
        why.append("architecture not approved yet")
    pend = [a for a in d.get("changes_after_approval", []) if not a.get("approved_by")]
    if pend:
        why.append(f"{len(pend)} change(s) after approval need your OK")
    bad = [k for k, v in checks.items() if v not in ("success", "skipped")]
    if bad:
        why.append("checks not passing: " + ", ".join(f"{k} ({STATUS_WORD.get(checks[k], checks[k])})" for k in bad))
    bad_ears = ears_issues(d)
    if bad_ears:
        why.append(f"{len(bad_ears)} requirement(s) not written in EARS")
    req = sec_requirements(dict(d, _full=True), tests)
    unproven = [r[0] for r in req if r[-1] != "proven"]
    if unproven:
        why.append(f"{len(unproven)} requirement(s) not proven by a passing test")
    open_f = [f for f in (d.get("review") or {}).get("findings", [])
              if f.get("status") == "open" and f.get("severity") in ("blocker", "major")]
    if open_f:
        why.append(f"{len(open_f)} open blocking review finding(s)")
    if not (d.get("review") or {}).get("findings") and not (d.get("review") or {}).get("security_checks"):
        why.append("review not run yet")
    return ("Ready for your review" if not why else "Not ready", why)


# ------------------------------------------------------------------ brief ---------------
def build_brief(d):
    secs = [("Summary", True, [("p", d.get("summary", ""))])]
    arch = sec_architecture(d, [])
    secs.append(("Architecture", True, arch[2]))
    req = sec_requirements(d, [])
    if req:
        secs.append(("Requirements and how each will be tested", True,
                     [("table", ["Requirement", "Risk", "Planned tests"], req)]))
    bad_ears = ears_issues(d)
    if bad_ears:
        secs.append(("Requirements not written in EARS yet", True,
                     [("table", ["Requirement", "What to fix"], [list(x) for x in bad_ears])]))
    tasks = d.get("tasks") or []
    if tasks:
        secs.append(("Tasks", False, [("table", ["Task", "Delivers"],
                     [[label(t), ", ".join(t.get("delivers", []))] for t in tasks])]))
    tp = d.get("test_plan") or {}
    if tp:
        secs.append(("Test plan", False, [("p", f"About {tp.get('budget', '?')} tests. {tp.get('notes', '')}")]))
    secs.append(("Needs you", True, sec_todo(d)[2]))
    ap = d.get("approval") or {}
    if ap.get("status") == "approved":
        head = f"Architecture approved by {ap.get('by', '?')} on {ap.get('at', '?')}."
    else:
        head = ("**Waiting for your approval.** Reply `approved`, or say what to change: "
                "a missing piece, a guardrail to add, an API to remove.")
    return head, secs


# ------------------------------------------------------------------ render --------------
def cell_md(c):
    if isinstance(c, tuple):
        if c[0] == "link":
            return f"[`{c[1]}`]({c[2]})"
        return f"`{c[1]}`"
    return str(c).replace("|", "\\|").replace("\n", " ")


def to_md(title, head, secs, summary_rows=None):
    out = [MARKER, f"## {title}", "", head, ""]
    if summary_rows:
        out += ["| " + " | ".join(h for h, _ in summary_rows) + " |",
                "|" + "---|" * len(summary_rows),
                "| " + " | ".join(v for _, v in summary_rows) + " |", ""]
    for name, is_open, blocks in secs:
        out.append(f"<details{' open' if is_open else ''}><summary><b>{name}</b></summary>\n")
        for b in blocks:
            if b[0] == "p":
                out += [b[1], ""]
            elif b[0] == "mermaid":
                out += ["```mermaid", b[1], "```", ""]
            elif b[0] == "list":
                out += [f"- {cell_md(i)}" for i in b[1]] + [""]
            elif b[0] == "table":
                out += ["| " + " | ".join(b[1]) + " |", "|" + "---|" * len(b[1])]
                out += ["| " + " | ".join(cell_md(c) for c in r) + " |" for r in b[2]] + [""]
        out.append("</details>\n")
    out.append(f"<sub>Generated by pr-report.py at {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M} UTC. "
               "Source: the change's design.json, git and CI test results.</sub>")
    return "\n".join(out)


def inline_html(text):
    t = html.escape(str(text))
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\[(.+?)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", t)


def cell_html(c):
    if isinstance(c, tuple):
        if c[0] == "link":
            return f'<a href="{html.escape(c[2])}"><code>{html.escape(c[1])}</code></a>'
        return f"<code>{html.escape(c[1])}</code>"
    return inline_html(c)


def to_html(title, head, secs, summary_rows=None):
    tabs, panes = [], []
    for i, (name, _, blocks) in enumerate(secs):
        tabs.append(f'<button role="tab" data-i="{i}" aria-selected="{str(i == 0).lower()}">{html.escape(name)}</button>')
        body = []
        for b in blocks:
            if b[0] == "p":
                body.append(f"<p>{inline_html(b[1])}</p>")
            elif b[0] == "mermaid":
                body.append(f'<pre class="mermaid">{html.escape(b[1])}</pre>')
            elif b[0] == "list":
                body.append("<ul>" + "".join(f"<li>{cell_html(x)}</li>" for x in b[1]) + "</ul>")
            elif b[0] == "table":
                body.append('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{html.escape(h)}</th>" for h in b[1])
                            + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{cell_html(c)}</td>" for c in r)
                                                               + "</tr>" for r in b[2]) + "</tbody></table></div>")
        panes.append(f'<section class="pane{" on" if i == 0 else ""}" id="p{i}">{"".join(body)}</section>')
    kpis = "".join(f'<div class="kpi"><span>{html.escape(h)}</span><b>{inline_html(v)}</b></div>' for h, v in (summary_rows or []))
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title><style>
:root{{color-scheme:light dark;--bg:light-dark(#fff,#0f1217);--ink:light-dark(#10131a,#e8eaef);--mute:light-dark(#5a6070,#a3a9b6);--rule:light-dark(#dfe2e8,#2a2f3a);--panel:light-dark(#f4f6f9,#171b23)}}
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:24px max(4vw,16px)}}h1{{font-size:30px;line-height:1.15;margin:0 0 8px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(10em,1fr));gap:12px;margin:16px 0}}.kpi{{border-top:2px solid var(--ink);padding-top:6px}}.kpi span{{display:block;color:var(--mute);font-size:14px}}
[role=tablist]{{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 0}}button{{font:inherit;font-size:14px;min-height:40px;padding:6px 12px;border:1px solid var(--rule);background:var(--bg);color:var(--ink);border-radius:6px;cursor:pointer}}
button[aria-selected=true]{{background:var(--ink);color:var(--bg)}}.pane{{display:none;padding:16px 0}}.pane.on{{display:block}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{text-align:left;padding:7px 9px;border-bottom:1px solid var(--rule);vertical-align:top}}
code{{font-size:13px;overflow-wrap:anywhere}}a{{color:inherit}}pre.mermaid{{background:var(--panel);padding:12px;border-radius:8px;overflow-x:auto}}
</style></head><body><main><h1>{html.escape(title)}</h1><p>{inline_html(head)}</p><div class="kpis">{kpis}</div>
<div role="tablist">{"".join(tabs)}</div>{"".join(panes)}</main>
<script src="{MERMAID_CDN}"></script><script>
{{const t=[...document.querySelectorAll('[role=tab]')];t.forEach(b=>b.addEventListener('click',()=>{{t.forEach(x=>{{const on=x===b;x.setAttribute('aria-selected',on);document.getElementById('p'+x.dataset.i).classList.toggle('on',on)}});if(window.mermaid)mermaid.run()}}));
if(window.mermaid){{mermaid.initialize({{startOnLoad:false,theme:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'default'}});mermaid.run({{querySelector:'.pane.on .mermaid'}})}}}}
</script></body></html>"""


# ------------------------------------------------------------------ main ----------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--design", help="path to design.json (default: the one changed on this branch)")
    ap.add_argument("--base", help="base branch (default origin/main, main, origin/master, master)")
    ap.add_argument("--mode", choices=["brief", "full"], default="full")
    ap.add_argument("--junit", action="append", default=[], help="glob of JUnit XML files (repeatable)")
    ap.add_argument("--check", action="append", default=[], help="name=result from CI, e.g. lint=success (repeatable)")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), help="owner/name, for diff links")
    ap.add_argument("--pr", default="", help="pull request number, for diff links")
    ap.add_argument("--preview-url", default="", help="preview deployment link to show")
    ap.add_argument("--md", help="write Markdown here")
    ap.add_argument("--html", help="write an HTML page here")
    a = ap.parse_args()

    base = find_base(a.base)
    dpath = find_design(a.design, base)
    d = json.load(open(dpath)) if dpath and os.path.exists(dpath) else {}
    title = d.get("title") or "Change report"

    if a.mode == "brief":
        head, secs = build_brief(d)
        summary = None
        title = f"Design brief · {title}"
        for lbl, why in ears_issues(d):
            print(f"pr-report: not EARS: {lbl}: {why}", file=sys.stderr)
    else:
        files = changed_files(base)
        all_tests = junit(a.junit)
        tests = scope_tests(all_tests, files)
        if all_tests and len(tests) < len(all_tests):
            print(f"pr-report: {len(all_tests) - len(tests)} tests from files not changed on this branch left out", file=sys.stderr)
        checks = dict(c.split("=", 1) for c in a.check if "=" in c)
        word, why = verdict(d, checks, tests, files)
        head = f"**{word}.**" + ("" if not why else " " + "; ".join(why) + ".")
        if word.startswith("Ready"):
            head += " Open the preview, read the sections below, then approve and merge. Nothing reaches production until you do."
        req = sec_requirements(dict(d, _full=True), tests)
        sec_rv = (d.get("review") or {})
        summary = [
            ("Checks", f"{sum(v == 'success' for v in checks.values())} of {len(checks)} passed" if checks else "not run"),
            ("Requirements proven", f"{sum(r[-1] == 'proven' for r in req)} of {len(req)}"),
            ("Tests", f"{sum(t['result'] == 'passed' for t in tests)} of {len(tests)} passed" if tests else "none reported"),
            ("Review", f"{sum(f.get('status') == 'open' for f in sec_rv.get('findings', []))} open findings"
             if sec_rv else "not run"),
            ("Architecture", "approved" if (d.get("approval") or {}).get("status") == "approved"
             else "not needed" if (not d or d.get("route") in ("trivial", "review")) else "waiting for you"),
        ]
        if a.preview_url:
            summary.append(("Preview", f"[open]({a.preview_url})"))
        secs = [sec_architecture(d, files), sec_where(d, files, a.repo, a.pr), sec_tests(d, tests),
                sec_security(d), sec_timeline(d, commits(base)), sec_todo(d)]
    if not (a.md or a.html):
        print(to_md(title, head, secs, summary))
    if a.md:
        open(a.md, "w").write(to_md(title, head, secs, summary))
        print(f"wrote {a.md}", file=sys.stderr)
    if a.html:
        open(a.html, "w").write(to_html(title, head, secs, summary))
        print(f"wrote {a.html}", file=sys.stderr)


if __name__ == "__main__":
    main()
