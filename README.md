# homeserver-for-agents

A playbook that any coding agent (Claude Code, Codex, OpenCode…) can follow to turn **your** machine (a Mac, a
Linux box or a cloud VM) into an always-on server where AI coding agents work 24/7, while you drive them from your
laptop or phone.

It's written from a real setup (an old laptop running Ubuntu, lid closed, serving agents around the clock) and
keeps the gotchas that cost hours the first time. It's mostly instructions, not scripts. Machines differ, so the
agent on your machine writes and checks the exact commands, asks you before anything risky, and keeps a setup log
with an undo line for every change.

## What you get

| Module | |
|---|---|
| **Core** (always) | SSH with keys only, reachable **only over your Tailscale tailnet**; firewall; never sleeps; security updates without surprise reboots; tmux + mosh; git + gh; Docker that publishes ports on localhost only; Node; Claude Code / Codex CLIs; a `~/.secrets` folder |
| Agent apps | [T3 Code](https://t3.codes) as a background service, [bb](https://getbb.app) with bb connect, Claude Code Remote Control looping in tmux |
| Browser & computer use | Playwright MCP (headless Chrome), **vdesk**: a virtual desktop in Docker you can watch live, Stagehand MCP driving a visible Chrome on it |
| Agent basics | rm-guard hook (unattended Claude runs stop stalling on delete prompts), one git worktree per task, a server `CLAUDE.md`/`AGENTS.md` |
| Public deploys | Publish Docker apps on your own domain through a Cloudflare Tunnel (no open ports), optionally behind Cloudflare Access |
| CLIProxyAPI | One proxy for your model logins; point the server's agents **and** your laptop's agents at it, over the tailnet or Cloudflare |
| Ops extras | Health alerts, a nightly disk janitor, snapshots, laptop-as-server settings (battery cap, lid closed, Wi-Fi watchdog) |

You choose the modules at the start. Core is always included.

## How to use it

On the machine that will become the server, open your coding agent and paste:

```text
Clone https://github.com/ishanavasthi/homeserver-for-agents and follow
skills/homeserver-for-agents/SKILL.md to turn this machine into an agent server.
Interview me first, and ask before any step that could lock me out.
```

Or install it as a skill so you can call it by name later:

```bash
git clone https://github.com/ishanavasthi/homeserver-for-agents
cp -r homeserver-for-agents/skills/homeserver-for-agents ~/.claude/skills/   # Claude Code
cp -r homeserver-for-agents/skills/homeserver-for-agents ~/.agents/skills/   # Codex and other agents
```

**Run it from where you can recover.** The riskiest step closes public SSH once Tailscale works. Run the agent at
the machine's keyboard, or on a cloud VM make sure you can open the provider's web console. If the agent is
reaching the machine over SSH, it arms an automatic 10-minute revert before each risky change.

You'll need: a Tailscale account (free for personal use), a GitHub account, and your agent's login. For the
optional modules you'll also need accounts for T3 Code, bb and Cloudflare (plus a domain).

## Status

- **Linux (Ubuntu/Debian), physical or cloud:** derived from a working Ubuntu server. The playbook text has not
  been re-run end to end on a fresh machine.
- **macOS:** written from the Linux setup plus macOS docs. **Not yet tested on a real Mac.** Expect the agent to
  adapt steps and report differences.
- **Windows:** not covered.

Issues and PRs with fixes from real runs are welcome.

## Layout

```
skills/homeserver-for-agents/
  SKILL.md                 entry point: ground rules, interview, module order
  modules/                 one file per module (core Linux, core macOS, 02–07)
  templates/               setup log, cheat sheet, server context file
  files/rm-guard.py        Claude Code PreToolUse hook
  files/vdesk/             virtual desktop container + `vdesk` CLI
  files/services/          example systemd user units (bb, Remote Control)
```

## License

MIT
