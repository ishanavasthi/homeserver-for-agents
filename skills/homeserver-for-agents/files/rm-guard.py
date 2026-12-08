#!/usr/bin/env python3
"""PreToolUse hook: deny `rm`/`rmdir` on unguarded shell-variable targets.

Claude Code's own dangerous-rm check asks for approval on targets like
`rm -rf $OUT/$n` even in bypass mode, which stalls unattended runs (T3 Code
threads, subagents, scheduled tasks) until someone clicks. Denying here, before
that check, sends the agent a rewrite hint instead, so it retries with
`"${OUT:?}"/"${n:?}"` and keeps going.

Fails open: any parse problem or unexpected input allows the command.
"""
import json
import os
import re
import shlex
import sys

RM_WORDS = {"rm", "rmdir"}
PREFIX_WORDS = {"do", "then", "else", "sudo", "command", "nohup", "time", "{", "!", "exec"}
SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", ";;", "|&"}
KNOWN_ENV = ("HOME", "PWD", "TMPDIR", "USER")

ASSIGN_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", re.S)
GUARDED_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*):\?[^}]*\}")
VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)[^}]*\}|\$([A-Za-z_][A-Za-z0-9_]*)")
HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def strip_heredocs(cmd):
    lines = cmd.split("\n")
    out, end = [], None
    for line in lines:
        if end is not None:
            if line.strip() == end:
                end = None
            continue
        out.append(line)
        m = HEREDOC_RE.search(line)
        if m:
            end = m.group(2)
    return "\n".join(out)


def segments(cmd):
    lex = shlex.shlex(strip_heredocs(cmd).replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    seg = []
    for tok in lex:
        if tok in SEPARATORS:
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def remaining_path(target, known):
    """Return (path with unguarded vars emptied, unguarded var names), or None if clean."""
    t = GUARDED_RE.sub("G", target)
    unguarded = []

    def sub(m):
        name = m.group(1) or m.group(2)
        if name in known:
            return known[name]
        unguarded.append(name)
        return ""

    t = VAR_RE.sub(sub, t)
    return (t, unguarded) if unguarded else None


def risky(path):
    p = re.sub(r"/+", "/", path)
    home = os.environ.get("HOME", "")
    if p in ("", "*"):
        return False
    if p in (".", "./", "..", "../", "~", "~/", "./*", "~/*"):
        return True
    if home and p.rstrip("/") == home.rstrip("/"):
        return True
    if p.startswith("/"):
        parts = [x for x in p.split("/") if x]
        if not parts:
            return True
        # `$X/usr` becomes `/usr` when $X is empty; `$X/out.sql` becomes a harmless missing file.
        return len(parts) == 1 and (any(ch in parts[0] for ch in "*?[") or os.path.isdir("/" + parts[0]))
    return False


def guard_rewrite(target, known):
    def sub(m):
        name = m.group(1) or m.group(2)
        if name in known:
            return m.group(0)
        return '"${%s:?}"' % name

    return VAR_RE.sub(lambda m: m.group(0) if GUARDED_RE.fullmatch(m.group(0)) else sub(m), target)


SUBST_RE = re.compile(r"(?:^|[;&|(\n]|\b(?:do|then|else|sudo)\b)\s*(?:rm|rmdir)\s+(?:-\S+\s+)*[^;&|\n'\"]*?[\"']?(?:\$\(|`)")


def check(cmd):
    env = {k: os.environ[k] for k in KNOWN_ENV if os.environ.get(k)}
    known = dict(env)
    problems = []
    if SUBST_RE.search(strip_heredocs(cmd)):
        problems.append(("rm $(...)", "takes its target from a command substitution, which cannot be checked before it runs", None))
    loop_depth = 0
    for seg in segments(cmd):
        if seg[0] in ("for", "while", "until", "select"):
            loop_depth += 1
        elif seg[0] == "done":
            loop_depth = max(0, loop_depth - 1)
        # Claude Code does not carry literal assignments into a loop body, so neither do we.
        scope = env if loop_depth else known
        i = 0
        while i < len(seg):
            tok = seg[i]
            m = ASSIGN_RE.match(tok)
            if m:
                name, value = m.groups()
                if "$" not in value and "`" not in value:
                    known[name] = value
                else:
                    known.pop(name, None)
                i += 1
                continue
            if tok in PREFIX_WORDS or tok == "export":
                i += 1
                continue
            break
        if i >= len(seg) or os.path.basename(seg[i]) not in RM_WORDS:
            continue
        options_done = False
        for arg in seg[i + 1:]:
            if not options_done and arg == "--":
                options_done = True
                continue
            if not options_done and arg.startswith("-"):
                continue
            if "$(" in arg or "`" in arg or arg == "$":
                continue  # handled by SUBST_RE on the raw command
            res = remaining_path(arg, scope)
            if res and risky(res[0]):
                empty = re.sub(r"/+", "/", res[0]) or "(nothing)"
                problems.append((arg, "becomes `%s` if %s is unset or empty" % (empty, " or ".join("$" + n for n in res[1])), guard_rewrite(arg, scope)))
    return problems


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") != "Bash":
            return
        cmd = (data.get("tool_input") or {}).get("command") or ""
        if "rm" not in cmd:
            return
        problems = check(cmd)
    except Exception:
        return
    if not problems:
        return
    lines = ["Blocked by the rm-guard hook so this session does not stall on an approval prompt."]
    for arg, why, fix in problems:
        line = "- `%s` %s." % (arg, why)
        if fix:
            line += " Rewrite it as `%s`." % fix
        else:
            line += " Run the substitution first, then remove the literal path it prints."
        lines.append(line)
    lines.append('Guard every variable in a delete target with `${VAR:?}` (the shell then stops instead of deleting when it is empty), or use a literal absolute path. Then run the command again.')
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "\n".join(lines),
        }
    }))


if __name__ == "__main__":
    main()
