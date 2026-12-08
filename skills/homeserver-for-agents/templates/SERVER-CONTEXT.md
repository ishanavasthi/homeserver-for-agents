# <server-name> — agent server context

<!-- Install as ~/CLAUDE.md (or ~/.claude/CLAUDE.md) and link ~/AGENTS.md / ~/.codex/AGENTS.md to it.
     Keep it short and about THIS machine. Delete sections for modules that were not installed. -->

Always-on server for AI coding agents. Owner: <name>. Change history with undo steps: `~/server-setup/SETUP_LOG.md`.
Daily commands: `~/server-setup/CHEATSHEET.md`.

## Machine
- <model>, <CPU>, <RAM>, <disk>, <OS>. <Laptop: lid closed, on AC, battery capped at N%.>
- Snapshots are on the same disk: they are NOT a backup. Push code to GitHub.

## Access (security model)
- Reachable only over Tailscale (`<name>` on the owner's tailnet). Firewall: default deny incoming, allow only the
  tailnet interface. SSH: keys only, no root login, no password login.
- Access is one-way: laptop → server. Never put this server's private keys on other machines.
- Public internet exposure ONLY through the Cloudflare Tunnel, for deliberately published apps. Never: router port
  forwarding, binding services to 0.0.0.0, Tailscale Funnel, ad-hoc public tunnels.
- Docker publishes ports on 127.0.0.1 by default (`/etc/docker/daemon.json`). Keep it that way: Docker ports bypass
  the firewall.

## Rules for agents
- ASK the owner before anything that could lock them out or lose data: sshd, firewall, Tailscale, network/Wi-Fi,
  tunnel route removal, disk operations, Docker volume prunes, deleting snapshots, rebooting.
- Log every system-level change (packages, /etc, services) in `~/server-setup/SETUP_LOG.md` with an undo line.
- Secrets live in `~/.secrets/<name>.env` (dir 700, files 600). Never commit, print or copy them into repos or logs.
- Guard every variable in a delete target as `rm -rf "${VAR:?}"/"${n:?}"`, or use a literal absolute path.
- Check RAM and running stacks (`free -h`, `docker ps`, `tmux ls`) before starting builds, dev servers, test suites
  or batches of subagents. Stop your own stacks when done. Ask before stopping anyone else's.

## Projects and worktrees
- Main checkouts: `~/projects/<repo>`. Never edit, commit or run dev servers there.
- Every task gets a fresh worktree from `origin/main` at `~/projects/wt/<task>/<repo>`, its own branch
  `<prefix>/<task>-<slug>`, and its own tmux session or agent thread. Never share a checkout or branch.
- Remove the worktree once its PR is merged and pushed.

## Browser & computer use
- Default: Playwright MCP (headless Chrome, isolated per session).
- Watchable browser: Stagehand MCP (visible Chrome on the vdesk virtual desktop, display :99).
- GUI apps / pixel control: `vdesk` CLI (`vdesk shot` → read the PNG → `vdesk click X Y`). Never use the host's real
  display.
- Owner watches: `ssh -L 6080:localhost:6080 <name>` → http://localhost:6080. Ports 6080/5900/9222 stay 127.0.0.1-only.

## Deploying an app
1. Docker compose, `restart: unless-stopped`, port on 127.0.0.1, secrets via `env_file: ${HOME}/.secrets/<app>.env`.
2. Add `- hostname: <app>.<domain>` / `service: http://localhost:<port>` ABOVE the 404 rule in
   `/etc/cloudflared/config.yml`, validate, `cloudflared tunnel route dns <tunnel> <app>.<domain>`, restart cloudflared.
3. Private apps: create the Cloudflare Access app BEFORE the DNS route.

## Services (all start at boot)
| What | Unit | Notes |
|---|---|---|
| SSH | `ssh` | tailnet only |
| Tailscale | `tailscaled` | key expiry disabled |
| Docker | `docker` | ports on 127.0.0.1 |
| <T3 Code> | `t3code` (user) | <T3 Connect> |
| <bb> | `bb` (user) | 127.0.0.1, bb connect |
| <Remote Control> | `claude-rc` (user) | `tmux -L rc attach -t rc` |
| <Cloudflare Tunnel> | `cloudflared` | `/etc/cloudflared/config.yml` |
| <CLIProxyAPI> | Docker `cli-proxy-api` | 127.0.0.1:8317 |
| <vdesk> | Docker `vdesk` | on demand |
