# Module 2 — Agent apps: T3 Code, bb, Claude Remote Control

These let the owner start, watch and steer agents on the server from a laptop browser, a desktop app or a phone,
without keeping an SSH session open. Each runs as a background service that starts at boot and is reached
through the app's own relay or the tailnet. **None of them listens on a public interface.**

Ask which of the three the owner wants. They're independent. Fetch each product's **current** install docs before
installing, because CLIs and flags change often. The commands below show the shape, not a frozen recipe.

## T3 Code

T3 Code is a web/desktop GUI for coding agents (Claude Code, Codex, OpenCode and others) with threads, worktrees and
delegation. On a server it runs as a user service, and the owner opens it from the T3 desktop app, a browser or a phone.

1. **Install** with the official installer from T3 Code's site/docs. It puts a `t3` launcher in `~/.local/bin`
   and keeps versions under `~/.t3/runtime/versions/`.
2. **Service + remote access in one step:** `t3 up`. It installs the background service (systemd user unit
   `t3code.service` on Linux, launchd on macOS) and asks how other devices reach it:
   - `--connect` = **T3 Connect** (relay through the owner's T3 account; nothing listens publicly). This is the
     recommended default.
   - `--lan` = listen on LAN + tailnet (port 3773 by default). **Only on Linux with module 1's ufw in place**, which
     limits it to the tailnet. The pairing code is the only lock, so never use `--lan` on a Mac or any machine without
     a firewall that blocks the LAN.
   - `--headless` = sign in with a URL + code shown on another device (automatic over SSH). Give the owner the URL
     and code and wait.
3. `t3 service status` → healthy. `t3 service protect` (Linux, asks for sudo) gives the T3 server priority under
   memory pressure so the OOM killer picks agents first. Recommended on machines with 16 GB or less.
4. **Updates:** `t3 update`. Gotchas seen in practice:
   - After an update the unit can still point at the old version's launcher ("requires a newer service launcher").
     Fix: `t3 service install` (rewrites the unit) or run `t3 update` again from the new binary.
   - A desktop app connecting over SSH may start its own `t3 serve` while the service is restarting. Then the
     service fails with "server already running". Fix: stop the stray process, `systemctl --user reset-failed
     t3code`, restart the service. Tell the owner to connect to the **service** (T3 Connect or the tailnet URL),
     not to "launch over SSH".
5. **Providers:** in T3 Settings → Providers, enable the agent CLIs installed in core. If a provider instance sets
   a custom Claude home path (`CLAUDE_CONFIG_DIR`), Claude reads MCP servers from `$CLAUDE_CONFIG_DIR/.claude.json`,
   **not** `~/.claude.json`, so MCPs added with plain `claude mcp add` "vanish" in T3. Keep the home path empty
   (default) unless the owner needs a second account, and add MCPs in both places if they do.
6. Optional privacy: T3 sends product telemetry unless `T3CODE_TELEMETRY_ENABLED=false` is in the service
   environment. Ask the owner.

Verify: `t3 service status`; the owner opens T3 on the laptop/phone and sees this machine; a test thread runs `echo ok`.
Undo: `t3 service uninstall`; remove `~/.t3` (threads/settings; ask first).

## bb

bb (getbb.app) is an agent workspace app with a server + host daemon. On a server it runs as a user service bound to
localhost, and the owner reaches it through **bb connect** (bb's outbound tunnel, gated by their bb account).

1. Install: `npm i -g bb-app@latest` (lands in `~/.local/bin` thanks to core's npm prefix). Check bb's docs for the
   minimum Node version.
2. Service (Linux): copy `files/services/bb.service` to `~/.config/systemd/user/`, then `systemctl --user
   daemon-reload && systemctl --user enable --now bb`. It runs `bb-app start --server-bind-host 127.0.0.1`.
   **Never** use `--server-bind-host 0.0.0.0`. On macOS write the matching LaunchAgent.
3. Remote access: pair with bb connect using the owner's code from their bb account (see bb's docs for the current
   `bb connect` command). The tunnel is outbound, so no firewall change is needed, and unauthenticated requests get
   401. Don't also expose bb through Tailscale Serve or Cloudflare. One path is enough, and bb connect is
   account-gated.
4. bb CLI for agents: `npx --package bb-app bb <command>` or install it from bb Settings → General → bb CLI.
5. Data `~/.bb/`, logs `~/.bb/logs/`. Update: `npm i -g bb-app@latest && systemctl --user restart bb` (or bb's
   in-app updater).

Verify: `systemctl --user status bb`; `ss -ltnp | grep 38886` shows 127.0.0.1 only; the owner opens their bb connect
URL and sees the server; `systemctl --user restart bb` keeps the connection.
Undo: `systemctl --user disable --now bb`, remove the unit, `npm rm -g bb-app` (data stays in `~/.bb`). Unpair
with bb's connect-off command.

## Claude Code Remote Control

`claude remote-control` lets the owner start and drive Claude Code sessions on this machine from the Claude app or
claude.ai/code. On a server, run it in a loop inside a dedicated tmux server so it survives exits and reboots.

1. **Needs a real claude.ai login** (Pro/Max/Team), not an API key or a proxy. If module 6 points the default
   `~/.claude` at a proxy, give Remote Control its own config dir (for example `~/.claude-rc`), sign in there once
   with `CLAUDE_CONFIG_DIR=~/.claude-rc claude` → `/login`, and have the loop export that variable. You can symlink
   `CLAUDE.md` and `skills/` from `~/.claude` so both see the same instructions.
2. Loop script `~/.local/bin/claude-rc-loop`:
   - `cd ~/projects`; export PATH with `~/.local/bin` (systemd's boot PATH lacks it); source `~/projects/.env` if
     present (tool API keys).
   - **Wait for DNS** (up to ~2 minutes): `getent hosts api.anthropic.com`. User units can start before Wi-Fi is up.
   - `while true; do claude remote-control --spawn same-dir [--permission-mode MODE]; sleep 10; done`.
   - Permission mode: **ask the owner**. `bypassPermissions` lets remote sessions run anything unattended, which is
     only reasonable on a dedicated server whose owner accepts that. Otherwise leave the default or use
     `acceptEdits`.
3. Service: `files/services/claude-rc.service` runs the loop in `tmux -L rc new-session -d -s rc`, a separate tmux
   socket so it never mixes with the owner's tmux. Enable it as a user unit.
4. **First run is interactive:** attach (`tmux -L rc attach -t rc`) and answer the one-time prompts (trust the
   folder, "Enable Remote Control?"). Detach with Ctrl-b d. Later restarts won't ask again.
5. The environment then shows up in the Claude app under Code. Put `tmux -L rc attach -t rc` in the cheatsheet.

Verify: `systemctl --user status claude-rc`; the tmux pane shows it connected; the owner starts a session from the
app and it runs in `~/projects`; after `systemctl --user restart claude-rc` it reconnects.
Undo: `systemctl --user disable --now claude-rc`; remove the unit and loop script.

## Also worth telling the owner

- Editors can work on the server directly over SSH with no extra service: Zed (`zed ssh://<name>/~/projects`),
  VS Code Remote-SSH, Cursor and JetBrains Gateway. Zed's remote server installs itself on first connect.
- Several of these apps can run the same agent CLIs. They share the CLI's login and config (`~/.claude`,
  `~/.codex`), so a settings change in one affects the others.
