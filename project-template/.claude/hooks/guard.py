#!/usr/bin/env python3
"""PreToolUse guardrail for Claude Code (agents and main session).

Reads the tool call as JSON on stdin and answers with a decision:
  deny  -> the call is blocked, Claude sees the reason
  ask   -> you get an approval prompt
  (no output, exit 0) -> normal permission rules apply

Rules (edit the lists below to change them; see docs/HOOKS.md):
  1. .env files: only .env.test may be read. Every other .env* is denied for reading,
     editing, printing, copying, deleting and uploading. A command may name .env.test only to
     check it exists (test -f, ls, git check-ignore); git clean -x is denied.
  2. Commands that dump the environment (env, printenv, set, export -p) are denied.
  3. Risky commands ask for your OK: force pushes, rm -rf, adding dependencies, DB migrations.
  4. Only the admin ships: pushing to main/master/production and merging pull requests are
     denied. Pushing a feature branch is allowed, so CI can check every push.
"""
import json, re, sys

ALLOWED_ENV = ".env.test"

# --- 3. commands that need the admin's OK (regex, reason) ---------------------------
ASK_RULES = [
    (r"\bgit\s+push\b.*(\s--force(-with-lease)?\b|\s-[a-zA-Z]*f\b|\s--delete\b|\s:[\w./-]+)", "force push or branch delete needs your OK"),
    (r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r|-r\s+-f|-f\s+-r|--recursive\s+--force|--force\s+--recursive)\b", "rm -rf needs your OK"),
    (r"\b(pnpm|yarn|bun)\s+add\b", "adding a dependency needs your OK"),
    (r"\bnpm\s+(install|i|add)\s+(?!-)[^\s]", "adding a dependency needs your OK"),
    (r"\b(uv\s+add|poetry\s+add|pip3?\s+install)\b", "adding a dependency needs your OK"),
    (r"\bdrizzle-kit\s+(migrate|push|drop)\b", "DB migration: confirm the target is NOT production"),
    (r"\b(pnpm|npm\s+run|yarn)\s+db:(migrate|push|deploy|reset)\b", "DB migration: confirm the target is NOT production"),
    (r"\bprisma\s+(migrate\s+(deploy|reset)|db\s+push)\b", "DB migration: confirm the target is NOT production"),
    (r"\balembic\s+(upgrade|downgrade)\b", "DB migration: confirm the target is NOT production"),
    (r"\bmanage\.py\s+(migrate|flush)\b", "DB migration: confirm the target is NOT production"),
    (r"\bneon\s+.*\b(delete|reset)\b", "Neon destructive command needs your OK"),
    (r"\b(gh\s+(secret|variable)\s+set|vercel\s+env\s+(add|rm|pull)|gh\s+gist\s+create)\b", "uploading or pulling secrets needs your OK"),
]

# --- 4. only the admin ships ----------------------------------------------------------
PROTECTED = ("main", "master", "production", "prod", "release")
MERGE = re.compile(r"\bgh\s+(pr\s+merge|api\s+.*pulls/\d+/merge)\b")


GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
PUSH_WITH_VALUE = {"--repo", "-o", "--push-option", "--receive-pack", "--exec", "--signed"}
BULK = {"--all", "--mirror", "--branches"}


def push_target_protected(cmd):
    """Reason string when a git push in cmd could update a protected branch, else None.

    Parses shell words (quotes, `git -C dir push`, `git -c k=v push`), every refspec form
    (`main`, `HEAD:main`, `+x:refs/heads/main`), and treats bulk pushes (--all, --mirror)
    and a bare push from a protected branch as protected.
    """
    import shlex
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
        lex.whitespace_split = True
        words = list(lex)
    except ValueError:
        return "could not parse the command" if re.search(r"\bpush\b", cmd) else None
    seps = {";", "&&", "||", "|", "&", "(", ")"}
    i = 0
    while i < len(words):
        if words[i].split("/")[-1] != "git":
            i += 1
            continue
        j = i + 1
        while j < len(words) and words[j].startswith("-") and words[j] not in seps:
            j += 2 if words[j] in GIT_GLOBAL_WITH_VALUE else 1
        if j >= len(words) or words[j] != "push":
            i = j
            continue
        args, k = [], j + 1
        while k < len(words) and words[k] not in seps:
            w = words[k]
            if w in BULK or w.split("=")[0] in BULK:
                return "bulk push (--all / --mirror) also pushes main"
            if w in PUSH_WITH_VALUE:
                k += 2
                continue
            if not w.startswith("-"):
                args.append(w)
            k += 1
        refs = args[1:]  # args[0] is the remote
        for r in refs:
            dest = r.lstrip("+").split(":")[-1].replace("refs/heads/", "")
            if dest in PROTECTED:
                return f"push to {dest}"
            if ":" not in r and r.lstrip("+") in ("HEAD", "@") and current_branch() in PROTECTED:
                return f"push of {current_branch()}"
        if not refs and current_branch() in PROTECTED:
            return f"push from {current_branch()}"
        i = k
    return None


def current_branch():
    import subprocess, os
    r = subprocess.run(["git", "-C", os.environ.get("CLAUDE_PROJECT_DIR", "."), "branch", "--show-current"],
                       capture_output=True, text=True)
    return r.stdout.strip()


# --- 2. commands that print the environment ----------------------------------------
DUMP_ENV = re.compile(r"(^|[;&|(]\s*)(env|printenv|set|export\s+-p)(\s*($|[;&|)])|\s+\w+\s*($|[;&|)]))")

# The only ways a command may name .env.test: existence checks. Everything else is denied.
_P = r"""(?:"|')?(?:[\w./-]*/)?\.env\.test(?:"|')?"""
SAFE_ENV_TEST_USE = re.compile(
    r"(\btest\s+-[efrs]\s+" + _P + r"|\[\[?\s+-[efrs]\s+" + _P + r"\s+\]\]?"
    r"|\bls(\s+-[a-zA-Z]+)*\s+" + _P + r"(?=\s*($|[;&|)]))"
    r"|\bgit\s+check-ignore(\s+-[a-zA-Z]+)*\s+" + _P + r")")

ENV_TOKEN = re.compile(r"(?<![\w.-])((?:[\w./-]*/)?\.env(?:\.[\w.-]+)?)(?![\w-])")


def decide(kind, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": kind,
        "permissionDecisionReason": reason}}))
    sys.exit(0)


def is_env_file(path):
    name = path.rstrip("/").split("/")[-1]
    return name == ".env" or name.startswith(".env.")


def basename(path):
    return path.rstrip("/").split("/")[-1]


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    tool = data.get("tool_name", "")
    inp = data.get("tool_input", {}) or {}

    # ---- file tools -------------------------------------------------------------------
    if tool in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = inp.get("file_path") or inp.get("notebook_path") or ""
        if is_env_file(path):
            if tool != "Read":
                decide("deny", f"Agents never edit env files ({basename(path)}). Tell the admin which variable is needed (name, purpose, example format, .env.test and/or production).")
            if basename(path) != ALLOWED_ENV:
                decide("deny", f"{basename(path)} is off limits. Only .env.test may be read.")
        sys.exit(0)

    if tool in ("Grep", "Glob"):
        target = " ".join(str(inp.get(k, "")) for k in ("path", "pattern", "glob"))
        for tok in ENV_TOKEN.findall(target):
            if basename(tok) != ALLOWED_ENV:
                decide("deny", f"{basename(tok)} is off limits. Only .env.test may be read.")
        sys.exit(0)

    if tool != "Bash":
        sys.exit(0)

    cmd = inp.get("command", "")

    # 1. env files in commands
    for tok in ENV_TOKEN.findall(cmd):
        name = basename(tok)
        if name == ALLOWED_ENV:
            # Allow-list: a command may only CHECK that .env.test exists or is ignored. Anything
            # else that names it (print, copy, move, delete, upload, source, redirect) is denied.
            rest = SAFE_ENV_TEST_USE.sub(" ", cmd)
            if ENV_TOKEN.search(rest) and any(basename(t) == ALLOWED_ENV for t in ENV_TOKEN.findall(rest)):
                decide("deny", ".env.test may be used but never printed, copied, moved, deleted or uploaded by a command. Use .claude/scripts/with-test-env.sh to run commands with it; only existence checks (test -f, ls, git check-ignore) may name it.")
            continue
        decide("deny", f"{name} is off limits. Only .env.test may be used, through .claude/scripts/with-test-env.sh.")

    # 1b. never commit .env.test
    if re.search(r"\bgit\s+(add|commit|stash)\b", cmd):
        if ALLOWED_ENV in cmd:
            decide("deny", ".env.test must never be committed.")
        import subprocess, os
        root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
        if os.path.exists(os.path.join(root, ALLOWED_ENV)):
            r = subprocess.run(["git", "-C", root, "check-ignore", "-q", ALLOWED_ENV])
            if r.returncode != 0:
                decide("deny", ".env.test is not in .gitignore, so this git command could commit it. Ask the admin to add it to .gitignore first.")

    # 1c. git clean -x / -X deletes ignored files, which include every .env file
    if re.search(r"\bgit\s+clean\b[^;&|]*\s-[a-zA-Z]*[xX]", cmd):
        decide("deny", "git clean -x/-X would delete ignored files, including .env files. Clean specific paths instead.")

    # 2. environment dumps
    if DUMP_ENV.search(cmd.strip()):
        decide("deny", "Printing the environment is not allowed (it can expose secrets).")

    # 4. only the admin ships
    if MERGE.search(cmd):
        decide("deny", "Only the admin merges pull requests. Hand the pull request over instead.")
    why = push_target_protected(cmd)
    if why:
        decide("deny", f"Agents never push to main/master/production ({why}). Push the feature branch and open a pull request.")

    # 3. risky commands
    for pattern, reason in ASK_RULES:
        if re.search(pattern, cmd):
            decide("ask", reason)

    sys.exit(0)


if __name__ == "__main__":
    main()
