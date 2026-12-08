#!/usr/bin/env python3
"""Make a visual review page for the current branch: reports/<branch>/review.html

It reads git (commits, changed files, diffs against the base branch, uncommitted changes) and
the change reports the agents wrote (reports/<branch>/review.md and the execution.md of every
spec touched on the branch, plus the to-do list reports/ACTIONS.md), and writes ONE
self-contained HTML file you open in a browser.
Needs only Python 3 and git. Works without any reports too (files, diffs and commits only).

  python3 .claude/scripts/change-report.py                 # base: origin/main, main, origin/master or master
  python3 .claude/scripts/change-report.py --base develop
  python3 .claude/scripts/change-report.py --out /tmp/review.html --open

Safety: diffs and contents of .env* files are never included. See docs/REPORTS.md.
"""
import argparse, datetime, html, json, os, re, subprocess, sys, webbrowser

MAX_DIFF_LINES = 1500
MAX_UNTRACKED_BYTES = 200_000
GENERATED = re.compile(r"^reports/[^/]+/review\.html$")  # this script's own output
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs"


# ---------------------------------------------------------------- git ----------------
def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace")
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def ref_exists(ref):
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref + "^{commit}"],
                          capture_output=True).returncode == 0


def is_env_file(path):
    """Any basename starting with .env (.env, .env.test, .envrc, .env-backup, ...)."""
    return bool(path) and path.rstrip("/").split("/")[-1].startswith(".env")


def zsplit(out):
    return [x for x in out.split("\0")]


def name_status(*rng):
    """{path: (kind, old_path)} from git diff -z --name-status over the given range."""
    out, toks, i = {}, zsplit(git("diff", "-z", "-M", "--name-status", *rng)), 0
    kinds = {"A": "added", "M": "modified", "D": "deleted", "R": "renamed", "C": "copied", "T": "type changed"}
    while i < len(toks) and toks[i]:
        code = toks[i]
        if code[0] in "RC":
            old, new = toks[i + 1], toks[i + 2]; i += 3
        else:
            old, new = None, toks[i + 1]; i += 2
        out[new] = (kinds.get(code[0], code), old)
    return out


def numstat(*rng):
    """{path: (add, del) or None for binary} from git diff -z --numstat."""
    out, toks, i = {}, zsplit(git("diff", "-z", "-M", "--numstat", *rng)), 0
    while i < len(toks) and toks[i]:
        a, d, path = toks[i].split("\t", 2)
        if path == "":  # rename: path fields follow as old\0new
            path = toks[i + 2]; i += 3
        else:
            i += 1
        out[path] = None if a == "-" else (int(a), int(d))
    return out


def collect_git(base_arg):
    root = git("rev-parse", "--show-toplevel").strip()
    os.chdir(root)
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    base = base_arg
    if not base:
        base = next((b for b in ("origin/main", "main", "origin/master", "master") if ref_exists(b)), None)
        if not base:
            sys.exit("Could not find a base branch (main/master). Pass --base <branch>.")
    elif not ref_exists(base):
        sys.exit(f"Base '{base}' not found. Pass --base <branch>.")
    mb = git("merge-base", base, "HEAD").strip()
    head = git("rev-parse", "--short", "HEAD").strip()

    commits = []
    for line in git("log", "--format=%h%x09%an%x09%ad%x09%s", "--date=short", f"{mb}..HEAD").splitlines():
        sha, author, date, subject = (line.split("\t", 3) + ["", "", ""])[:4]
        commits.append({"sha": sha, "author": author, "date": date, "subject": subject})

    # Two snapshots, kept apart: what is committed (merge-base..HEAD, this is what gets pushed)
    # and what is not committed yet (HEAD vs index + working tree, plus untracked files).
    committed = name_status(mb, "HEAD")
    working = name_status("HEAD")
    untracked = [p for p in zsplit(git("ls-files", "-z", "--others", "--exclude-standard")) if p]
    total = name_status(mb)           # merge-base vs working tree: the diff shown
    stats_total, stats_committed = numstat(mb), numstat(mb, "HEAD")

    files = {}
    for path in set(committed) | set(working) | set(total):
        kind, old = total.get(path) or committed.get(path) or working.get(path)
        st = stats_total.get(path, stats_committed.get(path, (0, 0)))
        files[path] = {"path": path, "change": kind, "old": old, "binary": st is None,
                       "add": st[0] if st else 0, "del": st[1] if st else 0,
                       "committed": path in committed, "uncommitted": path in working,
                       "reverted": path in committed and path not in total}
    for path in untracked:
        f = {"path": path, "change": "added", "old": None, "add": 0, "del": 0, "binary": False,
             "untracked": True, "committed": False, "uncommitted": True}
        if os.path.islink(path):
            f["symlink"] = True
        elif not is_env_file(path):
            try:
                with open(path, "rb") as fh:
                    data = fh.read(MAX_UNTRACKED_BYTES + 1)
                if b"\0" in data:
                    f["binary"] = True
                else:
                    f["add"] = data.decode("utf-8", "replace").count("\n")
            except OSError:
                pass
        files[path] = f

    files = {p: f for p, f in files.items() if not GENERATED.match(p)}
    for path, f in files.items():
        f["diff"] = None
        if is_env_file(path) or is_env_file(f.get("old")):
            f["note"] = "Env file (or renamed from/to one): contents never shown."
        elif f.get("symlink") or (f.get("untracked") and os.path.islink(path)):
            f["note"] = "Symlink: target contents not shown."
        elif f["binary"]:
            f["note"] = "Binary file."
        elif f.get("untracked"):
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read(MAX_UNTRACKED_BYTES)
                f["diff"] = "@@ new file (not committed yet) @@\n" + "".join("+" + l for l in text.splitlines(True))
            except OSError:
                pass
        else:
            paths = [f["old"], path] if f["old"] else [path]
            rng = [mb, "HEAD"] if f.get("reverted") else [mb]
            f["diff"] = git("diff", "--no-ext-diff", "--no-textconv", "-M", *rng, "--", *paths, check=False)
            if f.get("reverted"):
                f["note"] = ("Committed change shown. An uncommitted edit undoes it locally, "
                             "but the committed change IS in the push.")

    return {"root": root, "branch": branch, "base": base, "merge_base": mb[:7], "head": head,
            "commits": commits, "files": sorted(files.values(), key=lambda x: x["path"]),
            "dirty": any(f["uncommitted"] for f in files.values())}


# ---------------------------------------------------------------- markdown -----------
def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def sections(text):
    """{'heading lower': body} for '## ' sections."""
    out, cur, buf = {}, "_top", []
    for line in strip_comments(text).splitlines():
        m = re.match(r"^##\s+(.*)", line)
        if m:
            out[cur] = "\n".join(buf)
            cur, buf = m.group(1).strip().lower(), []
        else:
            buf.append(line)
    out[cur] = "\n".join(buf)
    return out


def find_section(secs, *names):
    for key, body in secs.items():
        if any(key.startswith(n) for n in names):
            return body
    return ""


def split_row(line):
    line = line.strip().strip("|")
    cells, cur, in_code = [], "", False
    for ch in line:
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append(cur.strip()); cur = ""
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def parse_table(body):
    """First markdown table in body → list of dicts keyed by lower-case header."""
    lines = [l for l in body.splitlines()]
    for i in range(len(lines) - 1):
        if lines[i].strip().startswith("|") and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            head = [h.lower() for h in split_row(lines[i])]
            rows = []
            for l in lines[i + 2:]:
                if not l.strip().startswith("|"):
                    break
                cells = split_row(l)
                rows.append({h: (cells[j] if j < len(cells) else "") for j, h in enumerate(head)})
            return rows
    return []


def col(row, *names):
    for n in names:
        for k, v in row.items():
            if k.startswith(n):
                return v
    return ""


def inline(text, link_fix=None):
    parts = re.split(r"(`[^`]*`)", text)
    out = []
    for p in parts:
        if p.startswith("`") and p.endswith("`") and len(p) >= 2:
            out.append("<code>" + html.escape(p[1:-1]) + "</code>")
            continue
        s = html.escape(p, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
        s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)

        def lnk(m):
            label, url = m.group(1), html.unescape(m.group(2))
            if link_fix and not re.match(r"^[a-z]+:|^#|^/", url):
                url = link_fix(url)
            if url.lower().startswith("javascript:"):
                url = "#"
            return f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{label}</a>'
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lnk, s)
        out.append(s)
    return "".join(out)


def md_to_html(text, link_fix=None):
    lines = strip_comments(text).splitlines()
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        if st.startswith("```"):
            lang = st[3:].strip()
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                buf.append(lines[j]); j += 1
            code = html.escape("\n".join(buf))
            out.append(f'<pre class="mermaid">{code}</pre>' if lang == "mermaid" else f"<pre><code>{code}</code></pre>")
            i = j + 1
            continue
        if not st:
            i += 1; continue
        m = re.match(r"^(#{1,6})\s+(.*)", st)
        if m:
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2), link_fix)}</h{n}>")
            i += 1; continue
        if re.match(r"^(-{3,}|\*{3,})$", st):
            out.append("<hr>"); i += 1; continue
        if st.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            head = split_row(st)
            j = i + 2
            rows = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(split_row(lines[j])); j += 1
            t = ["<div class='tw'><table><thead><tr>"] + [f"<th>{inline(h, link_fix)}</th>" for h in head] + ["</tr></thead><tbody>"]
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{cell_html(c, h, link_fix)}</td>" for c, h in zip(r + [''] * len(head), head)) + "</tr>")
            out.append("".join(t) + "</tbody></table></div>")
            i = j; continue
        if re.match(r"^([-*]|\d+\.)\s+", st):
            ordered = bool(re.match(r"^\d+\.", st))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                it = re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i])
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                    it += " " + lines[i].strip(); i += 1
                cb = re.match(r"^\[( |x|X)\]\s+(.*)", it)
                if cb:
                    checked = "checked" if cb.group(1).lower() == "x" else ""
                    items.append(f"<li class='task'><label><input type='checkbox' {checked}> {inline(cb.group(2), link_fix)}</label></li>")
                else:
                    items.append(f"<li>{inline(it, link_fix)}</li>")
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue
        if st.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip()); i += 1
            out.append(f"<blockquote>{inline(' '.join(buf), link_fix)}</blockquote>")
            continue
        buf = [st]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|```|\||>|[-*]\s|\d+\.\s)", lines[i].strip()):
            buf.append(lines[i].strip()); i += 1
        out.append(f"<p>{inline(' '.join(buf), link_fix)}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------- status -------------
STATUSES = [
    ("unknown", "Unknown"), ("failed", "Failed"), ("partial", "Partial"), ("missing", "Missing"),
    ("deferred", "Deferred"), ("removed", "Removed"), ("inspected", "Implemented · source inspected"),
    ("verified", "Verified"),
]


ORDER = ["verified", "inspected", "partial", "failed", "missing", "deferred", "removed", "unknown"]


def status_key(text):
    t = text.lower()
    if "unknown" in t: return "unknown"
    if "fail" in t: return "failed"
    if "partial" in t: return "partial"
    if "missing" in t: return "missing"
    if "defer" in t: return "deferred"
    if "removed" in t or "~~" in t: return "removed"
    if "inspected" in t or "implemented" in t: return "inspected"
    if "verified" in t: return "verified"
    return "unknown"


def chip(key, label=None):
    label = label or dict(STATUSES).get(key, key)
    return f"<span class='chip s-{key}'>{html.escape(label)}</span>"


def risk_chip(text):
    t = text.lower()
    k = "high" if "high" in t else "medium" if "med" in t else "low" if "low" in t else ""
    return f"<span class='chip r-{k}'>{html.escape(k)}</span>" if k else html.escape(text)


def cell_html(c, header, link_fix=None):
    h = header.lower()
    if h == "status" and c:
        return chip(status_key(c), re.sub(r"[*_]", "", c))
    if h == "risk" and c:
        return risk_chip(c)
    if h == "result" and c:
        t = c.lower()
        k = "failed" if "fail" in t else "verified" if "pass" in t or "approve" in t else "unknown"
        return chip(k, re.sub(r"[*_]", "", c))
    return inline(c, link_fix)


# ---------------------------------------------------------------- reports ------------
def load_reports(g, out_dir):
    slug = g["branch"].replace("/", "-")
    review_path = os.path.join("reports", slug, "review.md")
    changed_dirs = {os.path.dirname(f["path"]) for f in g["files"]}
    exec_paths = set()
    if os.path.isdir("specs"):
        for d in sorted(os.listdir("specs")):
            p = os.path.join("specs", d, "execution.md")
            if os.path.isfile(p) and os.path.join("specs", d) in changed_dirs:
                exec_paths.add(p)
    p = os.path.join("reports", slug, "execution.md")
    if os.path.isfile(p):
        exec_paths.add(p)

    def fixer(md_path):
        md_dir = os.path.dirname(os.path.abspath(md_path))
        return lambda url: os.path.relpath(os.path.join(md_dir, url), out_dir)

    review = None
    if os.path.isfile(review_path):
        text = open(review_path, encoding="utf-8").read()
        review = {"path": review_path, "text": text, "secs": sections(text), "fix": fixer(review_path)}
    execs = []
    for p in sorted(exec_paths):
        text = open(p, encoding="utf-8").read()
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), p)
        execs.append({"path": p, "title": title, "text": text, "secs": sections(text), "fix": fixer(p)})
    actions = None
    ap = os.path.join("reports", "ACTIONS.md")
    if os.path.isfile(ap):
        text = open(ap, encoding="utf-8").read()
        actions = {"path": ap, "text": text, "secs": sections(text), "fix": fixer(ap)}
    return review, execs, actions


def action_rows(actions):
    """Open to-do items from the 'At a glance' table of reports/ACTIONS.md."""
    rows = []
    for row in parse_table(find_section(actions["secs"], "at a glance")) if actions else []:
        aid = col(row, "id")
        if not aid or aid.startswith("<"):
            continue
        st = col(row, "status").lower()
        kind = "you" if "needs you" in st else "others" if "waiting" in st else "done" if ("done" in st or "not needed" in st) else "agents"
        rows.append({"id": aid, "what": col(row, "what"), "status": col(row, "status"), "who": col(row, "who"),
                     "blocks": col(row, "blocks"), "kind": kind})
    return rows


def verdict_of(text):
    m = re.search(r"Ready to push:\s*\**\s*(YES WITH OPEN ITEMS|YES|NO)\b\**\s*·?\s*(.*)", text or "", re.I)
    if not m:
        return None, ""
    return m.group(1).upper(), m.group(2).strip()


# ---------------------------------------------------------------- page ---------------
CSS = """
:root{--bg:#f7f7f5;--card:#fff;--fg:#1d1d1b;--muted:#6b6b66;--line:#e3e2dc;--accent:#5b4bd6;
--ok:#1f7a3a;--okbg:#e3f4e8;--warn:#8a5a00;--warnbg:#fdf0d5;--bad:#b42318;--badbg:#fde4e1;
--info:#2554a5;--infobg:#e2ebfb;--gray:#55554f;--graybg:#ececE7;--add:#e6f6ea;--del:#fdecea;--hunk:#eef1fb}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#1f1f1d;--fg:#ececE8;--muted:#a3a39c;--line:#33332f;
--accent:#9d91ff;--ok:#7fd497;--okbg:#17321f;--warn:#f0c26b;--warnbg:#3a2c10;--bad:#ff9d92;--badbg:#3d1814;
--info:#9cbcf5;--infobg:#172741;--gray:#c4c4bd;--graybg:#2b2b28;--add:#163020;--del:#3a1a17;--hunk:#1d2336}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:28px 0 10px}h3{font-size:16px;margin:20px 0 8px}
.muted{color:var(--muted)}code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--graybg);padding:1px 5px;border-radius:4px}
pre{background:var(--graybg);padding:12px;border-radius:8px;overflow:auto}pre code{background:none;padding:0}
a{color:var(--accent)}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:12px 0}
.verdict{display:flex;gap:14px;align-items:center;flex-wrap:wrap;border-radius:12px;padding:14px 18px;margin:16px 0;font-weight:600}
.v-yes{background:var(--okbg);color:var(--ok)}.v-open{background:var(--warnbg);color:var(--warn)}.v-no{background:var(--badbg);color:var(--bad)}.v-none{background:var(--graybg);color:var(--gray)}
.verdict .big{font-size:18px}.verdict .why{font-weight:400}
.banner{background:var(--warnbg);color:var(--warn);border-radius:10px;padding:10px 14px;margin:10px 0}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
.stat b{display:block;font-size:22px}.stat span{color:var(--muted);font-size:13px}
.bar{display:flex;height:10px;border-radius:6px;overflow:hidden;background:var(--graybg);margin:8px 0}
.bar i{display:block;height:100%}
.chip{display:inline-block;font-size:12px;font-weight:600;padding:1px 8px;border-radius:999px;white-space:nowrap}
.s-verified{background:var(--okbg);color:var(--ok)}.s-inspected{background:var(--infobg);color:var(--info)}
.s-partial,.s-deferred{background:var(--warnbg);color:var(--warn)}.s-failed,.s-missing{background:var(--badbg);color:var(--bad)}
.s-unknown,.s-removed{background:var(--graybg);color:var(--gray)}
.r-high{background:var(--badbg);color:var(--bad)}.r-medium{background:var(--warnbg);color:var(--warn)}.r-low{background:var(--okbg);color:var(--ok)}
.c-added{color:var(--ok)}.c-deleted{color:var(--bad)}.c-modified,.c-renamed{color:var(--info)}
nav.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin-top:18px;overflow-x:auto}
nav.tabs button{background:none;border:0;border-bottom:2px solid transparent;color:var(--muted);padding:10px 12px;font:inherit;cursor:pointer;white-space:nowrap}
nav.tabs button.active{color:var(--fg);border-color:var(--accent);font-weight:600}
.tab{display:none}.tab.active{display:block}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0}
th,td{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top}th{color:var(--muted);font-weight:600;font-size:13px}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.filters input{flex:1;min-width:180px;padding:8px 10px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);font:inherit}
.filters button{border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:999px;padding:4px 12px;cursor:pointer;font:inherit;font-size:13px}
.filters button.on{background:var(--accent);color:#fff;border-color:var(--accent)}
details.file{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:8px 0}
details.file summary{cursor:pointer;padding:10px 14px;display:flex;gap:10px;flex-wrap:wrap;align-items:center;list-style:none}
details.file summary::-webkit-details-marker{display:none}
details.file summary .p{font:13px ui-monospace,Menlo,monospace;font-weight:600;word-break:break-all}
.meta{padding:0 14px 8px;color:var(--muted);font-size:13px}
.diff{font:12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace;overflow-x:auto;border-top:1px solid var(--line);margin:0;padding:6px 0;background:var(--card);border-radius:0 0 10px 10px}
.diff div{white-space:pre;padding:0 14px}.diff .a{background:var(--add)}.diff .d{background:var(--del)}.diff .h{background:var(--hunk);color:var(--info)}.diff .m{color:var(--muted)}
.tl{position:relative;margin:10px 0 10px 8px;padding-left:22px;border-left:2px solid var(--line)}
.tl .ev{position:relative;margin:0 0 14px}.tl .ev:before{content:"";position:absolute;left:-29px;top:6px;width:12px;height:12px;border-radius:50%;background:var(--accent)}
.tl .ev.gate:before{background:var(--warn)}.tl .who{font-weight:600}.tl .sub{color:var(--muted);font-size:13px}
li.task{list-style:none;margin-left:-20px}
.empty{color:var(--muted);font-style:italic}
@media print{nav.tabs,.filters{display:none}.tab{display:block!important}details.file{break-inside:avoid}}
"""

JS = """
const tabs=[...document.querySelectorAll('nav.tabs button')];
function show(id){tabs.forEach(b=>b.classList.toggle('active',b.dataset.t===id));
document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.id===id));
try{history.replaceState(null,'','#'+id)}catch(e){};if(window.renderMermaid)window.renderMermaid();}
tabs.forEach(b=>b.onclick=()=>show(b.dataset.t));
const fromHash=()=>{const h=(location.hash||'').slice(1);return h&&document.getElementById(h)&&tabs.some(b=>b.dataset.t===h)?h:null};
show(fromHash()||tabs[0].dataset.t);addEventListener('hashchange',()=>{const h=fromHash();if(h)show(h)});
document.querySelectorAll('[data-goto]').forEach(a=>a.onclick=e=>{e.preventDefault();show(a.dataset.goto);});
const fq=document.getElementById('fq');
if(fq){fq.oninput=()=>{const q=fq.value.toLowerCase();document.querySelectorAll('details.file').forEach(d=>d.style.display=d.dataset.s.includes(q)?'':'none');};}
document.getElementById('expand')?.addEventListener('click',e=>{const open=e.target.dataset.open!=='1';
document.querySelectorAll('details.file').forEach(d=>{if(d.style.display!=='none')d.open=open});e.target.dataset.open=open?'1':'0';e.target.textContent=open?'Collapse all':'Expand all';});
document.querySelectorAll('.filters [data-status]').forEach(b=>b.onclick=()=>{
const on=!b.classList.contains('on');document.querySelectorAll('.filters [data-status]').forEach(x=>x.classList.remove('on'));
if(on)b.classList.add('on');const s=on?b.dataset.status:'';
document.querySelectorAll('tr[data-status]').forEach(r=>r.style.display=!s||r.dataset.status===s?'':'none');});
"""

MERMAID_JS = """
import mermaid from '%s';
const dark=matchMedia('(prefers-color-scheme: dark)').matches;
mermaid.initialize({startOnLoad:false,theme:dark?'dark':'default',securityLevel:'strict'});
window.renderMermaid=()=>mermaid.run({querySelector:'.tab.active pre.mermaid:not([data-processed])'}).catch(()=>{});
window.renderMermaid();
""" % MERMAID


def render_diff(text):
    if not text:
        return ""
    lines = text.splitlines()
    cut = len(lines) > MAX_DIFF_LINES
    rows = []
    for l in lines[:MAX_DIFF_LINES]:
        if l.startswith(("diff --git", "index ", "--- ", "+++ ", "similarity", "rename ", "new file", "deleted file")):
            cls = "m"
        elif l.startswith("@@"):
            cls = "h"
        elif l.startswith("+"):
            cls = "a"
        elif l.startswith("-"):
            cls = "d"
        else:
            cls = ""
        rows.append(f"<div class='{cls}'>{html.escape(l) or ' '}</div>")
    if cut:
        rows.append(f"<div class='m'>… {len(lines) - MAX_DIFF_LINES} more lines (open the file in your editor)</div>")
    return "<div class='diff'>" + "".join(rows) + "</div>"


def build(g, review, execs, out_path, actions=None):
    e = html.escape
    out_dir = os.path.dirname(os.path.abspath(out_path))

    # --- file metadata from reports
    meta = {}
    for doc in ([review] if review else []) + execs:
        for row in parse_table(find_section(doc["secs"], "files changed")):
            p = re.sub(r"[`*]", "", col(row, "file")).strip()
            if p:
                meta.setdefault(p, {}).update({k: v for k, v in {
                    "delivers": col(row, "delivers"), "why": col(row, "why"), "risk": col(row, "risk"),
                    "by": col(row, "by"), "reviewed": col(row, "reviewed")}.items() if v})

    # --- requirements and agent log
    reqs, log = [], []
    for doc in execs:
        for row in parse_table(find_section(doc["secs"], "requirements")):
            rid = col(row, "r", "id")
            if not rid or rid.startswith("<"):
                continue
            reqs.append({"doc": doc, "r": rid, "text": col(row, "requirement", "outcome"),
                         "status": col(row, "status"), "impl": col(row, "implemented"),
                         "proof": col(row, "proved", "tests"), "evidence": col(row, "evidence")})
        for row in parse_table(find_section(doc["secs"], "agent log")):
            if not any(v and not v.startswith("<") for v in row.values()):
                continue
            log.append({"doc": doc, **row})

    counts = {k: 0 for k, _ in STATUSES}
    for r in reqs:
        counts[status_key(r["status"])] += 1
    active = sum(v for k, v in counts.items() if k != "removed")

    vtext = review["text"] if review else (execs[0]["text"] if len(execs) == 1 else "")
    verdict, why = verdict_of(vtext)
    adds = sum(f["add"] for f in g["files"]); dels = sum(f["del"] for f in g["files"])
    dirty = [f for f in g["files"] if f["uncommitted"]]

    H = []
    H.append(f"<h1>{e(g['branch'])} · Change review</h1>")
    H.append(f"<div class='muted'>base <code>{e(g['base'])}</code> @ <code>{e(g['merge_base'])}</code> → head <code>{e(g['head'])}</code> · "
             f"generated {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}</div>")
    vcls = {"YES": "v-yes", "YES WITH OPEN ITEMS": "v-open", "NO": "v-no"}.get(verdict, "v-none")
    vlabel = f"Ready to push: {verdict}" if verdict else "No verdict yet"
    vwhy = inline(why) if verdict else ("No review pack found at <code>reports/" + e(g['branch'].replace('/', '-')) +
                                       "/review.md</code>. Run <code>/change-report</code> to write one. Below: what git shows.")
    H.append(f"<div class='verdict {vcls}'><span class='big'>{e(vlabel)}</span><span class='why'>{vwhy}</span></div>")
    envs = [f for f in g["files"] if is_env_file(f["path"]) and not f["path"].endswith((".example", ".sample"))]
    if envs:
        H.append("<div class='verdict v-no'><span class='big'>Env file in the change set</span><span class='why'>"
                 + ", ".join(f"<code>{e(f['path'])}</code>" for f in envs)
                 + " is tracked or not ignored by git. Add it to <code>.gitignore</code> and never commit it.</span></div>")
    if dirty:
        H.append(f"<div class='banner'><b>{len(dirty)} file(s) have uncommitted changes</b>. Those changes are shown below but are <b>not</b> in the push until you commit them: "
                 + ", ".join(f"<code>{e(f['path'])}</code>" for f in dirty[:8]) + (" …" if len(dirty) > 8 else "") + "</div>")

    todo = action_rows(actions)
    need_you = [a for a in todo if a["kind"] == "you"]
    waiting = [a for a in todo if a["kind"] == "others"]
    if need_you:
        H.append("<div class='banner'><b>" + str(len(need_you)) + " item(s) need you</b>: "
                 + "; ".join(f"{inline(a['id'])} · {inline(a['what'])}" + (f" (blocks {inline(a['blocks'])})" if a['blocks'] else "") for a in need_you[:5])
                 + (" …" if len(need_you) > 5 else "") + ". See the <b>Your to-do</b> tab.</div>")

    H.append("<div class='stats'>")
    H.append(f"<div class='stat'><b>{len(g['files'])}</b><span>files changed</span></div>")
    H.append(f"<div class='stat'><b><span class='c-added'>+{adds}</span> <span class='c-deleted'>−{dels}</span></b><span>lines</span></div>")
    H.append(f"<div class='stat'><b>{len(g['commits'])}</b><span>commits</span></div>")
    H.append(f"<div class='stat'><b>{counts['verified']}/{active}</b><span>requirements verified</span></div>")
    H.append(f"<div class='stat'><b>{len(log)}</b><span>agent steps logged</span></div>")
    if actions:
        H.append(f"<div class='stat'><b>{len(need_you)}</b><span>need you · {len(waiting)} waiting on others</span></div>")
    H.append("</div>")
    if active:
        colors = {"verified": "var(--ok)", "inspected": "var(--info)", "partial": "var(--warn)", "deferred": "#c9a227",
                  "failed": "var(--bad)", "missing": "#e0645a", "unknown": "var(--muted)"}
        H.append("<div class='bar'>" + "".join(f"<i style='width:{100 * counts[k] / active:.2f}%;background:{c}' title='{k}: {counts[k]}'></i>"
                                             for k, c in colors.items() if counts[k]) + "</div>")
        H.append("<div class='muted' style='font-size:13px'>" + " · ".join(f"{chip(k)} {counts[k]}" for k in ORDER if counts[k]) + "</div>")

    tabs = [("overview", "Overview"), ("todo", f"Your to-do ({len(need_you)})"), ("reqs", f"Requirements ({len(reqs)})"), ("log", f"Agent timeline ({len(log)})"),
            ("files", f"Files ({len(g['files'])})"), ("reports", f"Reports ({len(execs)})"), ("commits", f"Commits ({len(g['commits'])})")]
    H.append("<nav class='tabs'>" + "".join(f"<button data-t='{t}'>{e(l)}</button>" for t, l in tabs) + "</nav>")

    # overview
    H.append("<section class='tab' id='overview'>")
    if review:
        H.append(f"<div class='muted' style='margin-top:10px'>From <code>{e(review['path'])}</code></div>")
        body = re.sub(r"^# .*\n", "", strip_comments(review["text"]), count=1)
        body = re.sub(r"(?m)^.*Ready to push:.*\n", "", body)  # already shown in the banner above
        body = re.sub(r"(?m)^## Verdict\s*$", "## Details", body)
        H.append("<div class='card'>" + md_to_html(body, review["fix"]) + "</div>")
    elif len(execs) == 1:
        H.append(f"<div class='muted' style='margin-top:10px'>No review pack; showing <code>{e(execs[0]['path'])}</code></div>")
        H.append("<div class='card'>" + md_to_html(execs[0]["text"], execs[0]["fix"]) + "</div>")
    else:
        H.append("<p class='empty'>No review pack for this branch yet. The Files and Commits tabs show what git knows. "
                 "Run <code>/change-report</code> in Claude Code to write <code>review.md</code> (what changed, why, risks, checks), then re-run this script.</p>")
    H.append("</section>")

    # to-do list
    H.append("<section class='tab' id='todo'>")
    if actions:
        H.append(f"<div class='muted' style='margin-top:10px'>From <code>{e(actions['path'])}</code> (whole project, not only this branch). "
                 "Tell the agents \"A1 done\" when you finish an item.</div>")
        body = re.sub(r"^# .*\n", "", strip_comments(actions["text"]), count=1)
        H.append("<div class='card'>" + md_to_html(body, actions["fix"]) + "</div>")
    else:
        H.append("<p class='empty'>No to-do list yet (<code>reports/ACTIONS.md</code>). Run <code>/status fix</code> in Claude Code "
                 "to build it from the reports, or <code>/change-report</code>.</p>")
    H.append("</section>")

    # requirements
    H.append("<section class='tab' id='reqs'>")
    if reqs:
        H.append("<div class='filters'>" + "".join(f"<button data-status='{k}'>{e(dict(STATUSES)[k])} ({counts[k]})</button>" for k in ORDER if counts[k]) + "</div>")
        H.append("<div class='tw'><table><thead><tr><th>R</th><th>Requirement</th><th>Status</th><th>Implemented in</th><th>Proved by</th><th>Evidence</th><th>Spec</th></tr></thead><tbody>")
        for r in reqs:
            k = status_key(r["status"])
            H.append(f"<tr data-status='{k}'><td><b>{inline(r['r'])}</b></td><td>{inline(r['text'])}</td><td>{chip(k, re.sub(r'[*_]', '', r['status']) or None)}</td>"
                     f"<td>{inline(r['impl'])}</td><td>{inline(r['proof'])}</td><td>{inline(r['evidence'])}</td><td class='muted'>{e(os.path.basename(os.path.dirname(r['doc']['path'])))}</td></tr>")
        H.append("</tbody></table></div>")
        H.append("<p class='muted' style='font-size:13px'><b>Verified</b> means a recorded check passed at the cited commit. "
                 "<b>Implemented · source inspected</b> means the code is there but nothing proves it yet.</p>")
    else:
        H.append("<p class='empty'>No requirement table found (no execution.md for a spec on this branch).</p>")
    H.append("</section>")

    # agent timeline
    H.append("<section class='tab' id='log'>")
    if log:
        last_doc = None
        H.append("<div class='tl'>")
        for ev in log:
            if ev["doc"] is not last_doc and len(execs) > 1:
                H.append(f"</div><h3>{e(ev['doc']['title'])}</h3><div class='tl'>")
                last_doc = ev["doc"]
            agent = col(ev, "agent")
            gate = "gate" if "human" in agent.lower() else ""
            sub = " · ".join(x for x in [inline(col(ev, "step")), inline(col(ev, "r / t", "r/t", "requirements"))] if x)
            rows = []
            for label, keys in (("Files", ("files",)), ("Checks", ("checks",)), ("Decisions", ("decisions",))):
                v = col(ev, *keys)
                if v and v.lower() not in ("none", "-", "—"):
                    rows.append(f"<div class='sub'><b>{label}:</b> {inline(v)}</div>")
            H.append(f"<div class='ev {gate}'><div><span class='who'>{e(col(ev, '#'))}. {inline(agent)}</span> "
                     f"<span class='sub'>{sub}</span></div><div>{inline(col(ev, 'what'))}</div>{''.join(rows)}</div>")
        H.append("</div>")
    else:
        H.append("<p class='empty'>No agent log found. Agent contributions are <b>Unknown</b> for this branch "
                 "(see Commits for authorship).</p>")
    H.append("</section>")

    # files
    H.append("<section class='tab' id='files'>")
    H.append("<div class='filters'><input id='fq' placeholder='Filter by path, requirement, agent or risk…'>"
             "<button id='expand'>Expand all</button></div>")
    for f in g["files"]:
        m = meta.get(f["path"], {})
        tags = []
        if m.get("risk"): tags.append(risk_chip(m["risk"]))
        if m.get("delivers"): tags.append(f"<span class='chip s-inspected'>{e(m['delivers'])}</span>")
        if f["uncommitted"]: tags.append("<span class='chip s-partial'>uncommitted</span>")
        stats = "" if f["binary"] else f"<span class='c-added'>+{f['add']}</span> <span class='c-deleted'>−{f['del']}</span>"
        search = " ".join([f["path"], f["change"], *m.values(), "uncommitted" if f["uncommitted"] else ""]).lower()
        info = []
        if m.get("why"): info.append(f"<b>Why:</b> {inline(m['why'])}")
        if m.get("by"): info.append(f"<b>By:</b> {inline(m['by'])}")
        if m.get("reviewed"): info.append(f"<b>Reviewed:</b> {inline(m['reviewed'])}")
        if f.get("old"): info.append(f"<b>Renamed from:</b> <code>{e(f['old'])}</code>")
        if f.get("note"): info.append(e(f["note"]))
        H.append(f"<details class='file' data-s='{e(search)}'><summary><span class='p'>{e(f['path'])}</span>"
                 f"<span class='c-{f['change'].split()[0]}'>{e(f['change'])}</span>{stats}{''.join(tags)}</summary>"
                 + (f"<div class='meta'>{' · '.join(info)}</div>" if info else "")
                 + render_diff(f.get("diff")) + "</details>")
    if not g["files"]:
        H.append("<p class='empty'>No changes against the base.</p>")
    H.append("</section>")

    # reports
    H.append("<section class='tab' id='reports'>")
    if execs:
        for doc in execs:
            H.append(f"<details class='file' {'open' if len(execs) == 1 else ''}><summary><span class='p'>{e(doc['path'])}</span>"
                     f"<span>{e(doc['title'])}</span></summary><div class='card' style='margin:0;border:0'>{md_to_html(doc['text'], doc['fix'])}</div></details>")
    else:
        H.append("<p class='empty'>No execution reports on this branch.</p>")
    H.append("</section>")

    # commits
    H.append("<section class='tab' id='commits'>")
    if g["commits"]:
        H.append("<div class='tw'><table><thead><tr><th>Commit</th><th>Date</th><th>Author</th><th>Message</th></tr></thead><tbody>")
        for c in g["commits"]:
            H.append(f"<tr><td><code>{e(c['sha'])}</code></td><td>{e(c['date'])}</td><td>{e(c['author'])}</td><td>{e(c['subject'])}</td></tr>")
        H.append("</tbody></table></div>")
    else:
        H.append("<p class='empty'>No commits yet on this branch (only uncommitted changes).</p>")
    H.append("</section>")

    title = f"{g['branch']} review"
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>{''.join(H)}</main>"
            f"<script>{JS}</script><script type='module'>{MERMAID_JS}</script></body></html>")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="base branch to compare with (default: origin/main, main, origin/master, master)")
    ap.add_argument("--out", help="output file (default: reports/<branch>/review.html)")
    ap.add_argument("--open", action="store_true", help="open the page in your browser")
    ap.add_argument("--json", action="store_true", help="print a short JSON summary too")
    a = ap.parse_args()

    g = collect_git(a.base)
    out = a.out or os.path.join("reports", g["branch"].replace("/", "-"), "review.html")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    review, execs, actions = load_reports(g, os.path.dirname(os.path.abspath(out)))
    page = build(g, review, execs, out, actions)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print(f"Wrote {out}  ({len(g['files'])} files, {len(g['commits'])} commits, "
          f"review pack: {'yes' if review else 'no'}, execution reports: {len(execs)})")
    if a.json:
        print(json.dumps({"out": out, "branch": g["branch"], "base": g["base"], "head": g["head"],
                          "files": len(g["files"]), "uncommitted": sum(f["uncommitted"] for f in g["files"]),
                          "review": bool(review), "execution_reports": [x["path"] for x in execs],
                          "actions": {k: sum(a["kind"] == k for a in action_rows(actions)) for k in ("you", "others", "agents")}}))
    if a.open:
        webbrowser.open("file://" + os.path.abspath(out))


if __name__ == "__main__":
    main()
