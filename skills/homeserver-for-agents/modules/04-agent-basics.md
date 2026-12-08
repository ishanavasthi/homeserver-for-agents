# Module 4 — Agent basics: rm-guard, worktree per task, server context file

Small things that make unattended agents on a shared server safe and stop them tripping over each other.

## rm-guard hook (Claude Code)

**Problem:** Claude Code's built-in dangerous-delete check asks for approval on commands like `rm -rf $OUT/$n`,
**even in bypass-permissions mode**. In an unattended run (T3 thread, Remote Control, subagent, scheduled task)
that prompt stalls the agent until a human clicks.

**Fix:** a PreToolUse hook that denies such commands **before** that check and tells the agent how to rewrite
them (`rm -rf "${OUT:?}"/"${n:?}"`, so the shell stops when the variable is empty). The agent retries with the guarded
form and keeps going. It also protects against the real danger: an empty variable turning `rm -rf $X/` into
`rm -rf /`. The hook fails open on anything it can't parse.

Install:
1. Copy `files/rm-guard.py` to `~/.claude/hooks/rm-guard.py` (`chmod +x`; needs `python3`).
2. Back up `~/.claude/settings.json`, then merge in (with `jq`, keeping existing hooks):
   ```json
   {"hooks": {"PreToolUse": [{"matcher": "Bash",
     "hooks": [{"type": "command", "command": "python3 \"$HOME/.claude/hooks/rm-guard.py\""}]}]}}
   ```
3. Repeat for every Claude config dir in use (for example a separate Remote Control dir from module 2).
4. Add the matching rule to the server context file: "Guard every variable in a delete target as
   `"${VAR:?}"`, or use a literal absolute path."

Verify: pipe a fake event in and check it denies and allows:
`echo '{"tool_name":"Bash","tool_input":{"command":"rm -rf $X/"}}' | python3 ~/.claude/hooks/rm-guard.py`
prints a `deny` JSON, and the guarded form
`echo '{"tool_name":"Bash","tool_input":{"command":"rm -rf \\"${X:?}\\"/"}}' | python3 ~/.claude/hooks/rm-guard.py`
prints nothing. (Invalid JSON also prints nothing because the hook fails open, so make sure the first check denies.)
Undo: remove the hook entry from settings.json (or restore the backup) and delete the script.

Other agents (Codex, OpenCode) have their own hook/rules systems. Put the same rule in their AGENTS.md at least.

## One worktree per task

Many agents on one machine must never share a checkout or a branch. The convention:

- `~/projects/<repo>`: **main checkouts**. Agents never edit, commit or run dev servers here. They only `git fetch`
  and create worktrees from it.
- `~/projects/wt/<task>/<repo>`: one fresh `git worktree` per task/ticket/idea, cut from `origin/main`
  (`git -C ~/projects/<repo> fetch && git -C ~/projects/<repo> worktree add ~/projects/wt/<task>/<repo> -b
  <prefix>/<task> origin/main`). A task that spans two repos gets both under the same `<task>` folder.
- Branch names `<owner-initials-or-name>/<task>-<slug>`. Each task gets its own tmux session or agent thread.
- Env files and local-only agent docs are copied **into** each new worktree from one source of truth (for example
  `~/projects/<repo>-setup/env/`), never from another worktree. If the owner's repos need that, offer to write a tiny
  `task-up.sh` / `task-down.sh` per repo, but don't build it unless asked.
- When the PR is merged and pushed, the worktree is removed (`git worktree remove`, delete the branch). Module 7's
  janitor can do this nightly.
- **Check the machine before heavy work.** RAM is shared by every agent. Before starting a dev server, build, test
  suite, containers or a batch of subagents, look at `free -h`, load and what's already running (`docker ps`,
  `tmux ls`). Stop your own stacks when done. Ask before stopping anyone else's.

## Server context file (CLAUDE.md / AGENTS.md)

Every agent on the machine should know what this machine is and its rules. Fill in `templates/SERVER-CONTEXT.md`
and install it:
- Claude Code reads `~/.claude/CLAUDE.md` (global) and `CLAUDE.md` files from the cwd upwards. Put the machine
  rules in `~/CLAUDE.md` or `~/.claude/CLAUDE.md`.
- Codex and many others read `AGENTS.md` (global: `~/.codex/AGENTS.md`). Symlink one file to the other names so
  there's a single source.
- `~/projects/CLAUDE.md` (+ `AGENTS.md` link): the worktree rules above.

Keep it short (under ~150 lines), concrete and about **this** machine: access model, never-do list, service table,
deploy recipe, where secrets live, where the log is. Leave out general coding advice.
