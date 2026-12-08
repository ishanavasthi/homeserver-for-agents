# Module 5 — Public deploys through a Cloudflare Tunnel

Lets the owner publish apps running on the server (in Docker, on localhost) at `https://<app>.<their-domain>`
with **no open inbound ports**. `cloudflared` makes an outbound connection to Cloudflare, and Cloudflare forwards
only the hostnames the owner lists. The home IP stays hidden.

Needs: a free Cloudflare account and a domain whose DNS is on Cloudflare. Ask the owner which domain/zone.

**Rule for the server context file:** public exposure happens **only** through this tunnel, for apps deliberately
published. Never router port forwarding, never binding to `0.0.0.0`, never Tailscale Funnel or ad-hoc tunnels for
anything permanent. SSH and admin UIs stay on the tailnet.

## One-time setup

1. Install `cloudflared` from Cloudflare's official package repo (Linux) or `brew install cloudflared` (macOS), so
   it updates with the system. Run the service with `--no-autoupdate`.
2. `cloudflared tunnel login`. The owner opens the URL and picks the zone. It writes `~/.cloudflared/cert.pem`
   (it can create tunnels and DNS routes in that zone; treat it as a secret).
3. `cloudflared tunnel create <server-name>` writes a credentials JSON. Move or copy it to `/etc/cloudflared/<id>.json`
   (root, 600).
4. `/etc/cloudflared/config.yml`:
   ```yaml
   tunnel: <tunnel-id>
   credentials-file: /etc/cloudflared/<tunnel-id>.json
   ingress:
     # app rules go here, above the catch-all
     - service: http_status:404
   ```
5. `sudo cloudflared service install` (systemd `cloudflared.service`; launchd on macOS), enable at boot.
6. Smoke test: add `- hostname: hello.<domain>` / `service: hello_world`, validate, route DNS, restart, check
   `curl -I https://hello.<domain>` → 200, then remove the rule. `cloudflared` can't delete DNS records, so the
   owner deletes the `hello` CNAME in the dashboard (or leave it; with no rule it returns 404).

## Publishing an app (the recipe to put in the context file and cheatsheet)

1. Run it in Docker compose with `restart: unless-stopped`, the port published on `127.0.0.1` (core's daemon.json
   default), and secrets through `env_file: ${HOME}/.secrets/<app>.env`.
2. Pick a free local port. Back up `config.yml`, then add **above** the 404 rule:
   `- hostname: <app>.<domain>` / `service: http://localhost:<port>`.
3. `sudo cloudflared tunnel --config /etc/cloudflared/config.yml ingress validate`.
4. `cloudflared tunnel route dns <tunnel-name> <app>.<domain>`, then `sudo systemctl restart cloudflared`.
5. Check `curl -I https://<app>.<domain>`, and log the hostname, port and undo lines.

## Private apps: Cloudflare Access

For anything that's not meant for the public (admin panels, staging, personal tools, the CLIProxyAPI panel from
module 6), put Cloudflare Access (Zero Trust, free tier) in front:
- **Create the Access application and its policy before the DNS route**, so the hostname is never reachable without
  login, even for a minute.
- Policy: allow the owner's email (one-time PIN identity provider is the simplest). For machine clients, add a
  **service token** policy. Clients then send `CF-Access-Client-Id` / `CF-Access-Client-Secret` headers. Use one
  token per client device so each can be revoked alone.
- Check that logged-out requests redirect to the `<team>.cloudflareaccess.com` login page, and that requests with
  the service token reach the app.
- Belt and braces: the app itself should still require its own auth where it has one.

## Limits and gotchas

- Free Universal SSL covers **one** subdomain level: `app.example.com` works, `a.b.example.com` doesn't.
- Free plan: ~100 MB request body, ~100 s response timeout. Long uploads or streams need another approach.
- Cloudflare's "Email Address Obfuscation" rewrites HTML. Send `Cache-Control: no-transform` if that breaks pages,
  and `X-Robots-Tag: noindex` for unlisted previews.
- Removing an app: delete its ingress rule (ask first), restart, delete the CNAME and any Access app/policy in the
  dashboard, then `docker compose down`.

Verify: `systemctl status cloudflared` active; `cloudflared tunnel info <name>` shows connections; each published
hostname answers; private ones redirect to Access.
Undo: `sudo cloudflared service uninstall`; `cloudflared tunnel delete <name>`; remove `/etc/cloudflared`; delete the DNS
records in the dashboard.
