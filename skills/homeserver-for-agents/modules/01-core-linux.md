# Module 1 — Core (Linux: physical machine or cloud VM)

Goal: a machine that is reachable **only** over the owner's tailnet with SSH keys, never sleeps, patches itself,
runs Docker without exposing ports, and has the agent CLIs ready. Steps are in a safe order: open the new way
in first, prove it works, then close the old one.

Log every step in `~/server-setup/SETUP_LOG.md` with an **Undo:** line.

## 1. Baseline

- Note the OS, kernel, hostname, user, RAM, disk and whether there's a battery. Ask if the owner wants a new
  hostname (it becomes the Tailscale/MagicDNS name, so keep it short and lowercase). `hostnamectl set-hostname NAME`,
  and update `127.0.1.1` in `/etc/hosts`.
- Packages (Debian/Ubuntu names): `ca-certificates curl gnupg ufw openssh-server git tmux mosh jq unzip rsync
  build-essential python3 python3-venv unattended-upgrades`.
- Low RAM (≤16 GB) with many agents: make sure there's a swap file (8 GB is a sane default on a 16 GB box).
  Agents, browsers and test suites spike memory together.

## 2. The owner's user and SSH key

- Work as a normal user with sudo, never as root. On a cloud VM, either use the default user or create the owner's
  user (`adduser --disabled-password`, add to `sudo`).
- Get the **public** key of each machine the owner will connect from (laptop: `cat ~/.ssh/id_ed25519.pub`, or
  `ssh-keygen -t ed25519` first). Put it in `~/.ssh/authorized_keys` (dir 700, file 600). On a VM, keep the provider's
  existing key there too, so you don't lose the current way in.
- **Passwordless sudo** (`/etc/sudoers.d/90-<user>`, check with `visudo -cf`) lets unattended agents install things.
  It's convenient on a dedicated server, but **ask**: anything the agent runs becomes root-capable. Skip it on a
  shared or daily-use machine.
- The access is one-way: the laptop's key goes on the server. **Never** put the server's private keys on the laptop,
  and don't add the server's key to the laptop's `authorized_keys`.

## 3. Tailscale

- Install from the official instructions (`curl -fsSL https://tailscale.com/install.sh | sh` on most distros), then
  `sudo systemctl enable --now tailscaled`.
- `sudo tailscale up --hostname=<name> --operator=<user>` prints a login URL for the owner to open. `--operator` lets
  the user run `tailscale serve` without sudo. An auth key (`--auth-key=file:/path`) works too. Never put the key on
  the command line, and delete the file afterwards.
- Ask the owner to **disable key expiry** for this machine in the Tailscale admin console, or the server silently
  falls off the tailnet in ~6 months.
- MagicDNS gives the machine a name like `name.tailXXXX.ts.net`, or just `name` on tailnet devices. The owner's
  laptop must also be on the same tailnet.
- Check with `tailscale status` and `tailscale ip -4`. From the laptop, `tailscale ping <name>` should say
  "via <ip>:<port>" (direct), not "via DERP" (relayed). Relayed still works but is slower.

## 4. SSH: keys only

- `sudo systemctl enable --now ssh`. Create `/etc/ssh/sshd_config.d/00-key-only.conf`:
  `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin no`.
- **Before you reload**: confirm `authorized_keys` has the owner's key and that the owner has **already logged in
  with it** at least once. Run `sudo sshd -t` (if it fails, remove the file), then `sudo systemctl reload ssh`, and confirm with
  `sudo sshd -T | grep -E 'passwordauth|permitroot|pubkeyauth'`.
- Optional extra layer: `AllowUsers <user>@100.64.0.0/10 <user>@fd7a:115c:a1e0::/48 <user>@127.0.0.1` (only
  Tailscale and local addresses can even try to log in). Add it **after** the tailnet login is proven.
- Ubuntu 22.10+ uses socket-activated SSH (`ssh.socket`). If you change the port, change it in the socket unit too.
- Ask the owner to add a block to the laptop's `~/.ssh/config` (`Host <name>` / `HostName <name>` / `User <user>`;
  optionally `ControlMaster auto`, `ControlPath ~/.ssh/cm-%r@%h:%p`, `ControlPersist 10m` for instant reconnects).
  If they use the Ghostty terminal, push its terminfo once: `infocmp -x xterm-ghostty | ssh <name> -- tic -x -`.

## 5. Firewall, then lockdown (the risky part — follow exactly)

**Stage A: firewall with SSH still open.**
1. `sudo ufw default deny incoming`, `sudo ufw default allow outgoing`, `sudo ufw allow OpenSSH` (temporary),
   `sudo ufw allow in on tailscale0`.
2. Arm a failsafe **before** enabling: `sudo systemd-run --unit=ufw-failsafe --on-active=10min ufw disable`.
3. `sudo ufw --force enable`. Have the owner open a **new** SSH session, both over the LAN/public IP and over the
   tailnet. If both work, `sudo systemctl stop ufw-failsafe.timer`. If anything fails, let the timer fire.

**Stage B: close public SSH (tailnet-only).** Do this only after the owner confirms
`ssh <user>@<tailscale-name>` works **from their laptop**, in a separate terminal that stays open.
1. Arm the revert: `sudo systemd-run --unit=lockdown-failsafe --on-active=10min /bin/sh -c 'ufw allow OpenSSH'`.
2. `sudo ufw delete allow OpenSSH`. Also delete any `<port>/tcp` SSH rules.
3. Owner opens a **new** tailnet SSH session. If it works: `sudo systemctl stop lockdown-failsafe.timer`. If not,
   wait for the timer.
4. Optional on a home machine: stop advertising on the LAN with `sudo systemctl disable --now avahi-daemon.socket
   avahi-daemon.service` (mask them to keep them off). This means `name.local` stops resolving.
5. **Cloud VM:** also remove the public port-22 rule from the provider's firewall/security group, but only after
   stage B works. Tailscale needs no inbound ports.
6. Write the recovery recipe in the log and cheatsheet: *at the keyboard or provider console, run
   `sudo ufw allow OpenSSH` and/or `sudo tailscale up`; if you added the `AllowUsers` line, remove it and
   `sudo systemctl reload ssh` too, or LAN/public logins stay refused.*

**Docker bypasses ufw.** Published container ports are inserted into iptables before ufw sees them. The only safe
defence is section 10's localhost binding. Never rely on ufw for container ports.

## 6. Always on

Skip or soften these on a daily-use machine. Ask first.
- Mask sleep: `sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
  suspend-then-hibernate.target`.
- Laptop lid: `/etc/systemd/logind.conf.d/10-server-lid.conf` with `HandleLidSwitch=ignore`,
  `HandleLidSwitchExternalPower=ignore`, `HandleLidSwitchDocked=ignore`, `IdleAction=ignore`. Then
  `sudo systemctl reload systemd-logind`. Never `restart` logind over SSH, because it can end sessions.
- If a GNOME desktop is installed: `gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type
  'nothing'` (same for `-battery-type`). Run it as the desktop user, with `DBUS_SESSION_BUS_ADDRESS` set if you're
  over SSH.
- Wi-Fi only: turn off Wi-Fi power saving (NetworkManager `/etc/NetworkManager/conf.d/wifi-powersave-off.conf` →
  `[connection]` `wifi.powersave = 2`, then `nmcli general reload conf`). Wired is better if possible.
- BIOS/firmware: if available, turn on "restore on AC power loss" so it boots after a power cut.
- More laptop settings (battery charge cap, Wi-Fi watchdog) are in module 7.

## 7. Security updates (no surprise reboots)

- Debian/Ubuntu: `unattended-upgrades` with `/etc/apt/apt.conf.d/20auto-upgrades` (update lists + upgrade daily)
  and a drop-in `52unattended-upgrades-server` that sets `Automatic-Reboot "false"`,
  `Remove-Unused-Kernel-Packages "true"` and `Remove-New-Unused-Dependencies "true"`.
- Third-party apt repos are **not** covered by default. Add `Origins-Pattern` lines for the ones that matter for
  security, especially Google Chrome if module 3 installs it (`origin=Google LLC,archive=stable,label=Google`).
  Check with `sudo unattended-upgrade --dry-run --debug | grep -i allowed`.
- Reboots are the owner's call: `[ -f /var/run/reboot-required ] && cat /var/run/reboot-required.pkgs`. Put that
  line in the cheatsheet.

## 8. Shell, tmux, mosh

- tmux config worth having: `mouse on`, `history-limit 100000`, `escape-time 0` (no Esc lag in agent TUIs),
  true colour (`terminal-features ",*:RGB"`), `extended-keys on` + `extended-keys-format csi-u` (Shift+Enter works
  in Claude Code), `set-clipboard on` (OSC 52, so copy reaches the laptop), and splits/new windows that keep the cwd.
- mosh (UDP 60000–61000) is allowed by the `tailscale0` rule and survives Wi-Fi changes and laptop sleep. The laptop
  connects with `mosh <name>`. Don't open those ports on any other interface.
- `~/.local/bin` on PATH. Add these secrets helpers to `~/.bashrc` (or `~/.zshrc`): `loadsecrets NAME` (export
  `~/.secrets/NAME.env` into this shell), `withsecrets NAME -- CMD` (run one command with them), and
  `newsecret NAME` (create a 600 file and open it in `$EDITOR`).
- `~/.secrets/` (700) with a README that says "one file per service, never commit, never print".
- `~/.gitignore_global` with `.env`, `.env.*`, `!.env.example`, `*.pem` and `.secrets/`, set as `core.excludesFile`.

## 9. git + GitHub

- `git config --global` with the owner's `user.name` / `user.email` (ask for them), plus `init.defaultBranch main`
  and `push.autoSetupRemote true`.
- **New** SSH key for GitHub on this machine (`~/.ssh/id_ed25519_github`). Don't copy one from the laptop. Without
  a passphrase, unattended agents can push, but anyone with the file can too, so ask the owner. Add a `Host
  github.com` block (`IdentityFile`, `IdentitiesOnly yes`). Add GitHub's host key only after checking its fingerprint
  against GitHub's published one.
- Install `gh` from GitHub's official apt repo. On Ubuntu with Pro/ESM, an older `gh` can outrank it, so pin the
  official origin in `/etc/apt/preferences.d/`. `gh auth login` (device flow, SSH protocol, owner approves).
- **Headless gotcha:** if a desktop keyring exists, `gh` may store its token there and lose it after reboot when
  nobody is logged in. Move it to the file: `gh auth token | gh auth login --with-token --insecure-storage`
  (`~/.config/gh/hosts.yml`, mode 600). Check with `gh auth status` from a fresh SSH session after a reboot.
- The owner adds the new public key at github.com/settings/keys (gh can do it: `gh ssh-key add`).

## 10. Docker (ports on localhost only)

- **Before installing**, create `/etc/docker/daemon.json` with `{"ip": "127.0.0.1", "log-driver": "local"}`.
  `-p 8080:80` then binds to 127.0.0.1 only. To publish on purpose, use the Cloudflare Tunnel (module 5), not
  `0.0.0.0`.
- Install Docker Engine from Docker's official repo (not the distro's old one), with the compose and buildx plugins.
  `systemctl enable --now docker containerd`.
- `usermod -aG docker <user>`. Tell the owner this group is root-equivalent. It takes effect at the next login.
- Check: `docker run --rm -d -p 18080:80 --name probe nginx` → `ss -ltnp | grep 18080` shows `127.0.0.1:18080`,
  then remove the probe container.
- Every app container uses `restart: unless-stopped` so it comes back after a reboot.

## 11. Node and agent CLIs

- Node 22 LTS or newer (distro package if it's ≥22, else NodeSource or `fnm`). Set
  `npm config set prefix ~/.local --location=user` so `npm i -g` needs no sudo and lands in `~/.local/bin`.
- **Claude Code**: the official native installer (`curl -fsSL https://claude.ai/install.sh | bash`), then the owner
  runs `claude` and signs in once (or sets an API key, see module 6). **Codex**: `npm i -g @openai/codex`, then
  `codex login --device-auth` for a headless machine. Install other CLIs the owner names the same way: use the official
  installer and let the owner sign in.
- Trust prompt: the first `claude` run in `~/projects` asks to trust the folder. Answer it once interactively so
  services started there later don't hang on it.
- **systemd user services and PATH:** user units start with a minimal PATH that lacks `~/.local/bin`. Every unit
  or wrapper that runs an agent must set `PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin` (plus any language
  toolchains), or MCP servers and CLIs "disappear" after a reboot.
- `sudo loginctl enable-linger <user>` so user services start at boot without anyone logging in.

## 12. Projects folder

- `~/projects/<repo>` for main checkouts and `~/projects/wt/<task>/<repo>` for task worktrees (module 4 explains
  why). Optional `~/projects/.env` for tool API keys (600, gitignored), sourced by agent launchers.

## Verify (record the output)

- From the laptop: `ssh <name>` works over the tailnet. Password login is refused
  (`ssh -o PubkeyAuthentication=no <name>` → `Permission denied (publickey)`). From outside the tailnet, the port is
  closed or filtered.
- `sudo ufw status verbose` shows only `tailscale0` allowed in. `tailscale status` shows the owner's laptop.
- `systemctl status sleep.target` shows masked (if applied). `systemd-analyze cat-config systemd/logind.conf | grep Lid` shows the lid settings (laptop).
- `docker run hello-world` works without sudo after re-login. The probe port is bound to 127.0.0.1.
- `gh auth status`, `ssh -T git@github.com`, `claude --version`, `node -v`.
- `loginctl show-user <user> -p Linger` → `Linger=yes`.

## Undo summary (copy the relevant lines into the log)

- sshd: `sudo rm /etc/ssh/sshd_config.d/00-key-only.conf && sudo systemctl reload ssh` (also removes `AllowUsers` if it lives there)
- ufw: `sudo ufw allow OpenSSH` (re-open), `sudo ufw disable` (everything)
- Tailscale: `sudo tailscale down && sudo tailscale logout`, then purge the package
- sleep: `sudo systemctl unmask <targets>`, then remove the logind drop-in and reload logind
- Docker: purge the packages and `rm -rf /var/lib/docker /var/lib/containerd /etc/docker` (this deletes data, so ask first)
- updates: remove the `52unattended-upgrades-server` drop-in
