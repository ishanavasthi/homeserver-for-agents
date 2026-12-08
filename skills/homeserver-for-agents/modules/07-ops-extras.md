# Module 7 — Ops extras

Optional pieces that make the server look after itself. Offer them as a checklist. Each is independent.

## Health alerts (Healthchecks.io or similar)

A server nobody watches fails silently. Use a "dead man's switch":
1. The owner creates a free Healthchecks.io check (period ~10 min, grace ~10 min) and adds email/Telegram/etc.
   integrations there. The ping URL goes in `~/.secrets/healthchecks.env`.
2. A small script on a timer (systemd user timer / launchd, every 5–10 min) checks things and pings
   `<url>` when healthy or `<url>/fail` with a short message body when not. Useful checks:
   - disk use of `/` over ~85%;
   - failed systemd units (`systemctl --failed`, `systemctl --user --failed`);
   - key services down: tailscaled, ssh, docker, cloudflared, agent services from module 2;
   - available memory and swap use very high for a long time;
   - CPU temperature high (laptops in a closet), with thresholds generous enough not to cry wolf;
   - `/var/run/reboot-required` present for more than a few days.
3. If the machine dies, loses power or loses network, the pings stop and Healthchecks alerts the owner.

Verify: force a failure (for example a temporary threshold of 1%) and confirm the owner gets the alert. Then revert.

## Nightly disk janitor

Agent work fills disks fast: worktrees with `node_modules`, build caches, Docker build layers. Write a
`dev-janitor` script + nightly timer with a `--dry-run` flag, logging to `~/.local/state/dev-janitor/`:
- **Worktrees** under `~/projects/wt/<task>/`: tear down only when **every** repo in the folder has a merged PR
  for its branch (`gh pr list --head <branch> --state merged`), no uncommitted files, no unpushed commits (or HEAD
  equals the merged PR's head), and no process has its cwd inside. Then `git worktree remove` + delete the
  branch. Never delete non-repo files sitting beside the repos.
- **Caches**, only above a size threshold: language build caches (`go clean -cache`, `npm cache clean --force`,
  `pnpm store prune`, `uv cache prune`), `docker builder prune -f --filter until=72h`, `docker image prune -f`
  (dangling only). **Never** prune Docker volumes or tagged images automatically.
- Run `--dry-run` first and show the owner the output before enabling the timer.

## Snapshots and backups

- Linux: Timeshift (rsync mode) daily, keep ~5, excluding `/var/lib/docker`, `/var/lib/containerd`, caches, and the
  home folder except dotfiles. This gives quick rollback after a bad config change. Take one manually before risky
  changes (`sudo timeshift --create --comments "before X"`).
- **Same disk ≠ backup.** Snapshots on the same disk don't survive disk failure. Say so in the context file. Code
  lives on GitHub (push often), and secrets the owner backs up their own way.
- Cloud VM: use the provider's disk snapshots instead. macOS: Time Machine to an external or network disk.

## Laptop as a server

- **Battery charge cap** (a laptop plugged in 24/7 wears its battery): on Linux, many laptops expose
  `/sys/class/power_supply/BAT*/charge_control_end_threshold`. Write a oneshot systemd unit that waits for the
  attribute (it can appear late at boot) and writes the cap (60–80%). Check which values the firmware accepts
  by reading the value back. macOS: Optimized Battery Charging, or a charge-limit setting/tool if the owner wants a
  hard cap.
- **Clean shutdown on power loss**: if the battery is the UPS, set UPower's `CriticalPowerAction=PowerOff` and a
  sensible `PercentageAction` so it shuts down cleanly instead of dying mid-write. Combine with the firmware
  "power on after AC restore" setting.
- **Wi-Fi resilience** (if wired isn't possible): a timer-driven watchdog that checks the gateway, DNS and Tailscale,
  and cycles the connection or NetworkManager if they fail for a few checks in a row. Give saved home networks a
  higher `connection.autoconnect-priority` than phone hotspots. Log to the journal under its own tag.
- **Flaky DNS** (intermittent `EAI_AGAIN` / "could not resolve host" in agents): set systemd-resolved to use
  DNS-over-TLS with a reliable resolver, instead of the router's DNS.
- **Screen**: let the console/display blank after a minute. With the lid closed it doesn't matter, but on a
  desktop it saves power. The machine keeps running.

## Post-reboot check

A `post-reboot-check` script that runs every module's verify list in one go (services active, tunnels connected,
ports bound to localhost, Tailscale direct, gh auth OK) and prints PASS/FAIL per line. Run it after every reboot or
update, and reference it in the cheatsheet.
