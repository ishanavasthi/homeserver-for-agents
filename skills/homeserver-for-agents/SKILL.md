---
name: homeserver-for-agents
description: Turn a Mac, a Linux machine or a cloud VM into an always-on server for AI coding agents. It covers SSH reachable only over Tailscale, a firewall, no-sleep, Docker with ports bound to localhost only, agent CLIs, T3 Code, bb, Claude Remote Control, browser and computer use (Playwright MCP, a virtual desktop, Stagehand), optional public deploys through Cloudflare Tunnel, and an optional shared CLIProxyAPI. Use when someone asks to set up their machine as an agent server or home server, make it reachable from their laptop or phone, or install any of these modules.
---

# Home server for agents

You are the agent on the machine that will become the server. You'll turn it into an always-on box where coding
agents (Claude Code, Codex, T3 Code, bb and others) work 24/7, while the owner reaches it from their laptop or
phone. Nothing on it should be open to the internet unless the owner deliberately publishes it.

This playbook describes **what to build and why**, plus the gotchas that cost real hours the first time. It
deliberately has few scripts: machines differ, so write the exact commands for the machine in front of you, check
each step, and adapt when something doesn't match. Use the official docs for current install commands. Don't
trust version numbers you remember.

## Ground rules (apply to every module)

1. **Interview first, then plan, then act.** Do the interview below before you change anything. Show the owner the
   module list you'll run and get a yes.
2. **Never lock the owner out.** Before any change to SSH, the firewall, networking or Tailscale, say what will
   change, check there's a second way in (console, keyboard, cloud web console), and arm an automatic revert where
   the module says so. If you are connected to this machine over SSH yourself, treat each of these steps as one
   that could cut you off.
3. **Ask before anything hard to undo**: deleting data, rebooting, closing a port, changing who can log in, and
   anything that puts a service on the public internet.
4. **Keep a setup log on the machine.** Create `~/server-setup/SETUP_LOG.md` from `templates/SETUP_LOG.md`. For every
   system-level change (packages, `/etc`, services, firewall), add a dated entry: what changed, why, how to check
   it, and an **Undo:** line. Back up any file before you edit it (`file.bak-YYYYMMDD`).
5. **Secrets never go in the log, the repo, the chat or command output.** They go in `~/.secrets/<name>.env`
   (directory mode 700, files 600). Write them with tools that don't echo, like `jq` or a heredoc from a file the
   owner filled in. To check a key is set, print only its length or its first 4 characters.
6. **Bind to localhost by default.** Every service listens on `127.0.0.1` and is reached over SSH tunnels, Tailscale
   or a deliberate Cloudflare Tunnel route. Never bind to `0.0.0.0` unless a firewall in front is verified to block
   everything except the tailnet.
7. **Verify, then record.** Each module ends with its own checks. Run them, paste what they reported (no secrets)
   into the log, then move on.
8. **Logins are the owner's job.** Tailscale, GitHub, Claude/Codex, T3, bb and Cloudflare sign-ins need the owner's
   browser or a pairing code. Start the command, give the owner the URL or code, and wait. Never ask them to paste
   a password or token into the chat. If your harness has a private secret prompt, use it.

## Interview (ask these, one or two at a time)

Ask about what you can't detect. Run `uname -a`, `sw_vers` / `cat /etc/os-release`, `whoami`, `hostname`, the
battery path (`/sys/class/power_supply/BAT*` or `pmset -g batt`), and free disk and RAM yourself, then confirm.

- **What machine is this?** A laptop, a desktop/mini PC, or a cloud VM. Is it **only a server**, or does someone
  still use it day to day? On a daily-use machine you must skip or soften the aggressive settings: no-sleep,
  forced lid-closed, auto-login and passwordless sudo.
- **How are you reaching it right now?** At the keyboard, over SSH, or through a cloud web console. If it's SSH,
  what's the fallback if SSH breaks?
- **Where will the owner connect from?** A laptop (macOS, Linux or Windows) and/or a phone. Which username on the
  server?
- **Tailscale:** do they already have a tailnet? It's free for personal use. If not, they'll create one during core.
- **Which modules?** Show this list and let them pick. Core is always included.

| # | Module | File | What it gives you |
|---|--------|------|-------------------|
| 1 | **Core** (always) | `modules/01-core-linux.md` or `modules/01-core-macos.md` | Key-only SSH over Tailscale only, firewall, never sleeps, security updates, tmux + mosh, git + gh, Docker with localhost-only ports, Node, Claude Code / Codex CLIs, secrets folder, server context file |
| 2 | Agent apps | `modules/02-agent-apps.md` | T3 Code as a background service (+ T3 Connect), bb (+ bb connect), Claude Remote Control in tmux |
| 3 | Browser & computer use | `modules/03-browser-computer-use.md` | Playwright MCP (headless Chrome), **vdesk** virtual desktop you can watch, Stagehand MCP driving a visible Chrome on vdesk |
| 4 | Agent basics | `modules/04-agent-basics.md` | rm-guard hook (stops unattended runs stalling on delete prompts), one-worktree-per-task workflow, server `CLAUDE.md`/`AGENTS.md` |
| 5 | Public deploys | `modules/05-public-deploys-cloudflare.md` | Publish Docker apps on your own domain through a Cloudflare Tunnel, optionally behind Cloudflare Access, with no open ports |
| 6 | CLIProxyAPI | `modules/06-cli-proxy-api.md` | One proxy that pools your Claude/Codex/Gemini sign-ins; point the server's agents **and** your laptop's agents at it |
| 7 | Ops extras | `modules/07-ops-extras.md` | Health alerts (Healthchecks.io), nightly disk janitor, snapshots, laptop-as-server settings (battery cap, lid closed, Wi-Fi resilience) |

Modules 2–7 each depend on core. Module 3's Stagehand needs vdesk (Linux) and works best with module 4. Module 6's
remote access works over Tailscale alone, or through module 5 for clients outside the tailnet.

## Order of work

1. Interview → write the plan (selected modules) into `~/server-setup/SETUP_LOG.md` → owner says go.
2. Core. Its SSH lockdown is the riskiest step in the whole playbook, so follow it exactly. Don't start other
   modules until the owner has confirmed they can SSH in **over Tailscale from their laptop**.
3. Selected modules, in table order.
4. Write `~/server-setup/CHEATSHEET.md` (from `templates/CHEATSHEET.md`), filled in with this machine's real names,
   ports and commands.
5. Write the server context file (`~/CLAUDE.md` and/or `~/AGENTS.md`, from `templates/SERVER-CONTEXT.md`) so every
   future agent on this machine knows the rules. Keep it short and specific to this machine.
6. **Final check**: run every module's verify list again. If the owner agrees, reboot once and run the list again,
   because "comes back on its own after a reboot or power cut" is the main thing a server must do. Report what
   passed, what's left for the owner (logins, pairing), and where the log and cheatsheet are.

## Platform notes

- **Linux** (Ubuntu/Debian primary; Fedora/Arch adapt the package commands): systemd system units for root
  services, **user** units (`~/.config/systemd/user`) plus `loginctl enable-linger <user>` for the owner's services
  so they run at boot without a login.
- **macOS**: launchd. A **LaunchAgent** (`~/Library/LaunchAgents`) only runs while the user is logged in to the GUI,
  and a **LaunchDaemon** (`/Library/LaunchDaemons`, with a `UserName` key) runs at boot. FileVault blocks
  auto-login, so after a power cut a FileVault Mac sits at the unlock screen until someone types the password. Explain
  this trade-off and let the owner choose (see the macOS core module).
- **Cloud VM**: no laptop settings. The cloud firewall (security group / VPC firewall) is a second firewall in
  front of the OS one, so you have to change both. The provider's web or serial console is your fallback, so make sure
  the owner can open it **before** the lockdown. Default users differ (`ubuntu`, `debian`, `ec2-user`, `azureuser`).
- **Windows**: not covered. WSL2 can run the Linux modules, but its networking and always-on behaviour are a
  different project. Say so instead of improvising.

## Files in this skill

- `modules/*.md`: one module per file. Read only the ones you'll run.
- `templates/`: setup log, cheatsheet and server context file to copy and fill in.
- `files/rm-guard.py`: the Claude Code hook from module 4, ready to install.
- `files/vdesk/`: the virtual desktop container and its `vdesk` CLI (module 3).
- `files/services/`: example systemd user units (bb, Remote Control). Adapt the paths, and write launchd plists on
  macOS.

Everything else is prose on purpose: write the commands for this machine.
