# Module 3 — Browser & computer use for agents

Agents on a headless server still need to open web pages, test web UIs, fill forms, and sometimes click through a
GUI app. This module gives them three tools, from cheapest to heaviest. Ask which the owner wants. Playwright alone
covers most needs.

| Tool | What it is | When agents use it |
|------|-----------|--------------------|
| **Playwright MCP** | Headless Chrome, isolated per session, driven through MCP | Default for browsing, scraping, testing web UIs, screenshots |
| **vdesk** | A virtual desktop in Docker (Xvfb + XFCE + noVNC) the owner can **watch** live | Pixel-level computer use, GUI apps, or when the owner wants to see what the agent does |
| **Stagehand MCP** | Browserbase's Stagehand, launching a **visible** Chrome on vdesk, with optional AI actions | Watchable browser automation, natural-language `act`/`extract` steps |

Put a short "Browser & computer use" section in the server context file (templates/SERVER-CONTEXT.md) telling
agents which to pick. Without it, they guess.

## Prerequisite: a real Chrome (Linux)

- Install Google Chrome stable from Google's official repo (it adds its own apt source). Both Playwright MCP
  (`--browser chrome`) and Stagehand drive this Chrome.
- **Keep it patched:** unattended-upgrades ignores third-party repos by default. Add Google's origin to the core
  module's unattended-upgrades drop-in (`origin=Google LLC,archive=stable,label=Google`). An unpatched browser that
  agents point at arbitrary web pages is the biggest attack surface on the box.
- Keep Chrome's sandbox **on**. Don't run browsers as root and don't pass `--no-sandbox` "to make it work". Fix the
  real cause instead (usually missing user namespaces or running as root).
- macOS: the normal Chrome app is fine. It updates itself.

## Playwright MCP (headless)

1. `npm i -g @playwright/mcp@<current version>`. Pin the version you installed and record it in the log.
2. Register it once at **user scope** so every project and every agent app sees it, for example for Claude Code:
   `claude mcp add -s user playwright -- playwright-mcp --headless --isolated --browser chrome
   --output-dir ~/.cache/playwright-mcp --viewport-size 1280,800`. For Codex, add the same command to
   `~/.codex/config.toml` under `[mcp_servers.playwright]`. Other agents use their own MCP config.
3. `--isolated` = fresh profile per session, so no cookies leak between tasks. Remove it only if the owner wants a
   persistent logged-in profile, and then put that profile under `~/.secrets`-style protection.
4. Watch out for **duplicates**: the Claude Code "playwright" plugin ships its own unpinned, headed Playwright MCP.
   If it's installed, disable it so agents get one consistent tool.
5. Config-dir gotcha (also in module 2): MCPs added with plain `claude mcp add` go to `~/.claude.json`. A
   session with `CLAUDE_CONFIG_DIR` set reads `$CLAUDE_CONFIG_DIR/.claude.json` instead.

Verify: `claude mcp list` shows `playwright` connected; a quick agent prompt "open https://example.com with
Playwright and tell me the title" returns "Example Domain".
Undo: `claude mcp remove -s user playwright && npm rm -g @playwright/mcp`.

## vdesk — virtual desktop (Linux; Docker required)

Files: `files/vdesk/` (Dockerfile, compose.yaml, entrypoint.sh, the `vdesk` CLI).

1. Copy `files/vdesk/` to `~/server-setup/vdesk/`, and copy the `vdesk` script to `~/.local/bin/vdesk`
   (`chmod +x`). Set `TZ` in the environment or edit compose.yaml. The image's `agent` user is uid/gid 1000;
   if `id -u` / `id -g` differ for the owner, change both numbers in the Dockerfile, or the bind-mounted
   `~/.vdesk/home` and `shots` aren't writable and XFCE / `vdesk shot` fail.
2. `vdesk up` builds and starts it. Container `vdesk`, display `:99`, 1280×800, `restart: unless-stopped`,
   4 GB memory cap. Data in `~/.vdesk/{home,shots,chrome-profile}`.
3. **Security:** VNC and noVNC have **no password**. That's acceptable only because compose binds both ports to
   `127.0.0.1` (and core's Docker `daemon.json` makes that the default). Never change these to `0.0.0.0`, never
   route them through Cloudflare, and never add a Tailscale Serve route for them.
4. The owner watches from the laptop: `ssh -L 6080:localhost:6080 <server>`, then opens `http://localhost:6080`.
   Put that line in the cheatsheet.
5. How agents use it: `vdesk shot` (prints a PNG path, which the agent opens with its image tool), `vdesk click X Y`,
   `vdesk type "…"`, `vdesk key ctrl+l`, `vdesk browser URL` (visible Chrome with CDP on 127.0.0.1:9222),
   `vdesk run <host-gui-app>`. The loop is: screenshot → decide → act → screenshot.
6. Gotchas already handled in the files (don't "fix" them back):
   - Xvfb runs with `-extension MIT-SHM` and x11vnc with `-noshm`. Host apps live in a different IPC namespace
     and render **black** with shared memory.
   - XFCE compositor off: lighter, and avoids black windows in screenshots.
   - The X socket `/tmp/.X11-unix/X99` can be stale after the container dies. Check the container state
     (`docker inspect`), not the socket file.
   - Host apps must be forced to X11 (`--ozone-platform=x11`, unset `WAYLAND_DISPLAY`) when the host desktop is
     Wayland.
7. RAM: vdesk + a visible Chrome is about 1–2 GB. The owner may prefer it **on demand**: `docker stop vdesk` (it then
   stays stopped across reboots because of `unless-stopped`), and the `vdesk` CLI and Stagehand launcher start it
   when needed.

macOS: a Mac already has a real screen session, so vdesk isn't needed. For agent computer use on a Mac, use
Playwright, or grant a computer-use tool Accessibility + Screen Recording at the Mac once. The owner watches over
Screen Sharing (VNC) through the tailnet, never exposed to the LAN.

Verify: `vdesk status` is Up; `vdesk shot` produces a PNG showing the XFCE desktop; `vdesk browser
https://example.com` and then `vdesk shot` shows the page; the owner sees it at http://localhost:6080 through the tunnel.
Undo: `cd ~/server-setup/vdesk && docker compose down --rmi local`; `rm -rf ~/.vdesk ~/.local/bin/vdesk`.

## Stagehand MCP (visible browser on vdesk)

1. Install Stagehand's MCP server from Browserbase's current docs (the published package if there's one,
   otherwise clone + build the repo, pinning a commit). Record what you installed.
2. Write a wrapper `~/.local/bin/stagehand-mcp` that:
   - sources an **optional** `~/.secrets/stagehand.env` (model key + `STAGEHAND_MODEL_NAME` for AI actions);
   - first **unsets** ambient `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `GOOGLE_GENERATIVE_AI_API_KEY`. If a Google
     key is lying around, Stagehand auto-picks a Gemini model the installed SDK may reject, and every call fails.
     AI actions should be opt-in through stagehand.env only;
   - starts vdesk if it isn't running (`docker start vdesk`, then wait for the X socket);
   - exports `DISPLAY=:99`, `XDG_SESSION_TYPE=x11`, unsets `WAYLAND_DISPLAY`, and selects the local browser mode;
   - `exec`s the stdio MCP server.
3. Register it at user scope: `claude mcp add -s user stagehand -- ~/.local/bin/stagehand-mcp`.
4. Without a model key, navigation/snapshot/screenshot still work (the calling agent does the thinking). With a key,
   natural-language actions work too. If module 6 is installed, a Stagehand model can point at the proxy
   if its SDK accepts a custom base URL.

Verify: an agent asks Stagehand to open https://example.com, gets the title, and the owner sees Chrome on vdesk.
Already-running agent sessions keep the old MCP process, so reconnect MCPs after changing the wrapper.
Undo: `claude mcp remove -s user stagehand`; remove the wrapper and install folder.
