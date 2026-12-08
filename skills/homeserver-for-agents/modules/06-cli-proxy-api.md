# Module 6 — CLIProxyAPI: one model proxy for the server and your laptop

[CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) is an open-source proxy that signs in to Claude,
Codex/OpenAI, Gemini and others with OAuth, and exposes OpenAI-, Claude- and Gemini-compatible APIs. It comes with
a web Management Center. Run it once on the server, then point **every** agent at it: agents on the server via
`http://127.0.0.1:8317`, and agents on the owner's laptop via a private URL. All of them then share one set of
logins, with routing, retries and usage stats in one place.

> **Terms:** pooling subscription logins and using them through a proxy may conflict with a provider's terms of
> service. Tell the owner this plainly. It's their call and their accounts. Never use it to share accounts with
> other people.

## 1. Run it (Docker, localhost only)

1. `~/server-setup/cli-proxy-api/` with a `docker-compose.yml` using the official image (pin a current tag in a
   `CPA_VERSION` variable) and `restart: unless-stopped`. Mount `./config.yaml`, `./auths` (OAuth tokens, so
   treat it as secret, mode 700), `./logs`.
2. Publish **every** port on `127.0.0.1` explicitly: `8317` (API + `/management.html`) and the OAuth callback ports
   listed in the upstream compose file/README (each provider's login flow redirects to one of them).
3. Start `config.yaml` from **upstream's example config**, not from a blog post. Settings that matter:
   - `management.secret-key`: the panel login (generate a long random value; upstream hashes it on first start).
     `allow-remote: true` is needed **only** because requests reach the container from the Docker bridge, not from
     localhost. The key is still required.
   - `access.api-keys`: one key **per client** (for example `server`, `laptop`) so each can be revoked alone.
   - `routing.session-affinity: true` with a TTL (for example `1h`): keeps each agent session on one account, so
     the provider's prompt cache is reused (much cheaper and faster). Turn on request retries.
4. Secrets: `~/.secrets/cli-proxy-api.env` holds `CPA_MANAGEMENT_KEY`, `CPA_API_KEY` (server client) and
   `CPA_BASE_URL`. Generate them with `openssl rand -hex 32` straight into the file. Never print them.
5. `docker compose up -d`, then check `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8317/management.html` → 200.

## 2. Sign in the accounts (owner)

The OAuth flows redirect to `localhost:<callback-port>` in the **owner's** browser, so tunnel the ports from the
laptop: `ssh -L 8317:localhost:8317 -L <each callback port>:localhost:<port> <server>`. Then open
`http://localhost:8317/management.html`, log in with the management key (show it to the owner through a private
secret prompt, or have them `cat` it themselves; don't put it in chat), and add accounts. Put the exact
`ssh -L …` line in the cheatsheet.

## 3. Point the server's agents at it

- **Claude Code**: merge into `~/.claude/settings.json` → `env`: `ANTHROPIC_BASE_URL=http://127.0.0.1:8317`,
  `ANTHROPIC_AUTH_TOKEN=<server key>`. Write values with `jq` reading from the secrets file, never echo. Back up
  first.
  - Consequence: that config dir no longer uses a claude.ai login, so **claude.ai connectors and Remote Control
    don't work through it**. If the owner wants those, keep a second config dir signed in to claude.ai (module 2
    covers Remote Control), and symlink `CLAUDE.md` and `skills/` into it.
  - Agent apps that launch `claude` with the default config (T3 Code, bb) automatically go through the proxy.
- **Codex / OpenAI-compatible tools**: base URL `http://127.0.0.1:8317/v1` with the server key (in Codex, a custom
  `model_provider` in `~/.codex/config.toml` with `base_url` and `env_key`). **Gemini-compatible**: `/v1beta`.
- Check with a one-shot run (`claude -p "say OK" --model <small model>`), and confirm the request in the proxy log
  or panel.

## 4. Point the laptop's (or another machine's) agents at it

Give each extra machine its **own** API key (add it to `access.api-keys` with a comment and restart the proxy).
If the laptop was running its own copy of the proxy, stop it: one hub, one set of logins.

**Option A — tailnet only (simplest, recommended).** Keep Docker bound to localhost and let Tailscale serve it to
the tailnet with HTTPS (turn on MagicDNS + HTTPS certificates in the Tailscale admin console first): `tailscale serve --bg --https=8317 http://127.0.0.1:8317` (check the current syntax with
`tailscale serve --help`). The URL is `https://<server>.<tailnet>.ts.net:8317`, reachable only from the owner's
tailnet devices. This is **Serve**, not Funnel, so it's not public. On the laptop:
```json
{"env": {"ANTHROPIC_BASE_URL": "https://<server>.<tailnet>.ts.net:8317",
         "ANTHROPIC_AUTH_TOKEN": "<laptop key>"}}
```
merged into the laptop's `~/.claude/settings.json` (values written by `jq` from a local secrets file).

**Option B — from anywhere, through Cloudflare (needs module 5).** For clients that aren't on the tailnet:
1. Create a Cloudflare Access app for `cliproxy.<domain>` **before** routing DNS, with two policies: owner email
   (for the panel in a browser) and a **service token per client machine**.
2. Add the ingress rule `cliproxy.<domain> → http://localhost:8317`, validate, route DNS, restart cloudflared.
3. On each client machine, add a third variable for the Access headers:
   `ANTHROPIC_CUSTOM_HEADERS` = `CF-Access-Client-Id: <id>` and `CF-Access-Client-Secret: <secret>` on separate
   lines, plus the base URL `https://cliproxy.<domain>` and that machine's proxy key.
4. Check: no headers → redirect to the Access login; token but no proxy key → 401 from the proxy; both → 200 on `/v1/models`.

Either way, the laptop's agents now use the same accounts as the server's, with session affinity keeping each
session's cache warm.

## 5. Upkeep

- Upgrade: bump `CPA_VERSION` → `docker compose pull && docker compose up -d`. Back up `config.yaml` first.
- Revoke a client: remove its key line (and its Cloudflare service token, if any), then restart.
- OAuth tokens in `./auths` are the crown jewels. They're backed up only if the owner wants that, and never committed.

Verify: panel loads through the SSH tunnel; server `claude -p` works through the proxy; laptop `claude -p` works
through option A or B; a wrong key gets 401.
Undo: `docker compose down`; remove the `env` entries from each client's settings.json (restore the backups);
`tailscale serve reset` (option A) or remove the ingress rule, DNS record, Access app and tokens (option B); delete
`~/server-setup/cli-proxy-api` and its secrets file (this deletes the logins, so ask first).
