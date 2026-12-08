# Module 1 — Core (macOS)

Same goal as the Linux core: reachable **only** over the owner's tailnet with SSH keys, always on, patched,
Docker without exposed ports, agent CLIs ready. The tools differ: launchd instead of systemd, `pmset` instead of
masking sleep targets, `sshd` AllowUsers and the Application Firewall instead of ufw.

> **Status:** written from the Linux setup plus macOS docs and has not yet been run end to end on a real Mac. Check
> each step's result, and fix and log any difference.

Log every step in `~/server-setup/SETUP_LOG.md` with an **Undo:** line.

## 0. Decide: dedicated server or daily-use Mac?

Ask this first, because it changes several steps:

| | Dedicated Mac (mini, old MacBook) | Daily-use Mac |
|---|---|---|
| Sleep | never sleeps | sleep off **only while on power**, or skip |
| Auto-login after power cut | yes, which means **FileVault off** (see below) | no |
| Tailscale variant | Homebrew `tailscaled` daemon (runs before login) | the normal Tailscale app |
| Agent services | LaunchDaemons, or LaunchAgents + auto-login | LaunchAgents (run while logged in) |

**FileVault trade-off:** with FileVault on, a Mac that restarts after a power cut stops at the unlock screen.
Nothing runs (not Tailscale, not SSH) until someone types the password at the keyboard. `sudo fdesetup authrestart`
gets around it only for **planned** restarts. A dedicated server that must recover alone needs FileVault off plus
auto-login, which means anyone with physical access can read the disk. Explain this and let the owner choose. Don't
change FileVault yourself.

## 1. Baseline

- `sw_vers`, `uname -m` (Apple Silicon or Intel), `pmset -g batt`, `fdesetup status`, `whoami`, `scutil --get
  LocalHostName`.
- Install Homebrew if missing (official one-liner from brew.sh; the owner may need to enter their password). Then
  `brew install git tmux mosh jq gh node`. Use `node@22` if the current major is too new for a tool.
- Optional host name: `sudo scutil --set ComputerName NAME`, `--set LocalHostName NAME`, `--set HostName NAME`.

## 2. SSH (Remote Login), keys only

- Owner's laptop public key → `~/.ssh/authorized_keys` (dir 700, file 600).
- Turn on Remote Login: System Settings → General → Sharing → Remote Login (limit it to the owner's user), or
  `sudo systemsetup -setremotelogin on`. On recent macOS, that command needs the terminal to have Full Disk Access.
  If it refuses, ask the owner to flip the switch.
- Keys only: create `/etc/ssh/sshd_config.d/100-key-only.conf` with `PasswordAuthentication no`,
  `KbdInteractiveAuthentication no`, `PermitRootLogin no`. Check that `/etc/ssh/sshd_config` has
  `Include /etc/ssh/sshd_config.d/*` (it does on current macOS). Validate with `sudo sshd -t`. sshd is started per
  connection by launchd, so new connections pick up the change. To force it:
  `sudo launchctl kickstart -k system/com.openssh.sshd`.
- Only after a key login is proven, check password login fails with `ssh -o PubkeyAuthentication=no`.

## 3. Tailscale

- **Dedicated:** `brew install tailscale` and `sudo brew services start tailscale`. That's the open-source
  `tailscaled`, installed as a LaunchDaemon, so it's up before anyone logs in. Then `sudo tailscale up --hostname=<name>`
  (the owner opens the login URL).
- **Daily-use:** the standard Tailscale app (download from tailscale.com) and sign in. It runs while the user is
  logged in.
- Don't install both variants. Disable key expiry for this machine in the admin console. Check with `tailscale
  status`, and from the laptop `tailscale ping <name>`.

## 4. Tailnet-only SSH (the risky part — keep a way back)

macOS has no ufw, and its sshd is launched by launchd, so `ListenAddress` is unreliable. Use these layers:
1. **Before** changing anything, confirm the owner has a fallback: physical keyboard, or Screen Sharing over the
   tailnet.
2. Owner proves `ssh <user>@<tailscale-name>` works from the laptop, and keeps that session open.
3. Add `AllowUsers <user>@100.64.0.0/10 <user>@fd7a:115c:a1e0::/48 <user>@127.0.0.1 <user>@::1` to the drop-in.
   Logins from any non-tailnet address are then refused, even though port 22 still answers.
   `sudo sshd -t` → new tailnet session from the laptop → if it fails, remove the line from the still-open session.
4. Turn on the Application Firewall with stealth mode (no reply to pings or closed-port probes):
   `sudo /usr/libexec/ApplicationFirewall/socketfilterfw --setglobalstate on` and `--setstealthmode on`. It filters
   by app, not by interface, so step 3 is the real lock.
5. Optional, advanced: a `pf` anchor that blocks TCP 22 on everything except `utun*` (Tailscale) and `lo0`.
   Only do it if the owner asks, keep a 10-minute revert running (`sleep 600; pfctl -d` in a separate root shell),
   and log the anchor file.
6. On the LAN, the Mac still advertises itself over Bonjour. That's harmless once step 3 is in place.

## 5. Always on

- Dedicated: `sudo pmset -a sleep 0 disksleep 0 displaysleep 10 powernap 0 womp 1 autorestart 1`
  (`autorestart` = boot after a power cut; it only works on desktops and Macs on AC). Also System Settings → Energy →
  "Prevent automatic sleeping when the display is off" and "Start up automatically after a power failure".
- Daily-use: `sudo pmset -c sleep 0` (on charger only), and leave battery settings alone.
- **MacBook with the lid closed:** without an external display, macOS sleeps on lid close. `sudo pmset -a
  disablesleep 1` prevents it (undocumented but widely used; undo with `0`). Ask first. A closed laptop runs warmer.
  Keep it on a hard surface and on power.
- Auto-login (dedicated, FileVault off): System Settings → Users & Groups → Automatically log in as. That's the
  owner's action.
- Check with `pmset -g`, and test that `pmset -g assertions` shows nothing unexpected.

## 6. Updates

- `sudo softwareupdate --schedule on`. In System Settings → General → Software Update → Automatic Updates, turn on
  "Install Security Responses and system files", but leave "Install macOS updates" **off** on a dedicated server
  (they reboot), and remind the owner to update manually. `brew upgrade` weekly (module 7's janitor can do it).

## 7. Shell, tmux, mosh, secrets, git, gh

Same content as Linux core sections 8–9, adapted:
- macOS default shell is zsh, so put the helpers in `~/.zshrc`. Non-interactive SSH sessions don't load Homebrew's PATH,
  so add `eval "$(/opt/homebrew/bin/brew shellenv)"` to `~/.zprofile` **and** `~/.zshenv`. Otherwise `mosh`, `tmux`
  and `node` are "not found" over SSH.
- mosh from the laptop: `mosh --server=/opt/homebrew/bin/mosh-server <name>` if PATH still isn't picked up.
- `gh auth login` stores the token in the login keychain, which is locked if nobody is logged in after a reboot.
  On a dedicated server use `gh auth login --insecure-storage` (or `gh auth token | gh auth login --with-token
  --insecure-storage`) and check it from a fresh SSH session.
- Same GitHub rule: a **new** key for this machine, never one copied from the laptop.

## 8. Docker (ports on localhost only)

Docker on a Mac runs in a Linux VM. Pick one (ask, or default to what's already installed):
- **OrbStack**: light and fast. Settings → toggle off exposing container ports to the LAN, if offered.
- **Docker Desktop**: Settings → Docker Engine → add `"ip": "127.0.0.1"` to the JSON, then Apply & Restart.
  Turn on "Start Docker Desktop when you sign in".
- **Colima** (headless, no GUI login needed): `brew install colima docker docker-compose`, start it with
  `colima start --cpu 4 --memory 8`, and set `"ip": "127.0.0.1"` in its Docker daemon config. Run it as a
  LaunchAgent/LaunchDaemon so it starts at boot.

Whichever you pick, check with the probe container from the Linux module and `lsof -nP -iTCP:18080 -sTCP:LISTEN`,
which must show `127.0.0.1`, not `*`. Desktop apps (OrbStack, Docker Desktop) only run after a GUI login, so on a
dedicated server that means auto-login.

## 9. Node, agent CLIs, services

- `npm config set prefix ~/.local --location=user` and add `~/.local/bin` to PATH (zshenv). Claude Code: official
  installer. Codex: `npm i -g @openai/codex` or `brew install codex`. The owner signs in.
- **Services = launchd plists.** For each long-running thing (bb, Remote Control, tunnels), write
  `~/Library/LaunchAgents/<reverse-dns>.<name>.plist` with `ProgramArguments`, `RunAtLoad true`, `KeepAlive true`,
  `EnvironmentVariables` (PATH incl. `/opt/homebrew/bin` and `~/.local/bin`) and `StandardOutPath` /
  `StandardErrorPath` under `~/Library/Logs/`. Load with `launchctl bootstrap gui/$(id -u) <plist>`, restart with
  `launchctl kickstart -k gui/$(id -u)/<label>`, remove with `launchctl bootout gui/$(id -u)/<label>`.
  Use a LaunchDaemon (`/Library/LaunchDaemons`, `UserName` key, root-owned 644) only for things that must run before
  login. The owner's keychain is not available there.
- Privacy prompts (Full Disk Access, Accessibility, Screen Recording) can't be granted over SSH. List which apps need
  them and have the owner click them at the Mac once.

## Verify (record the output)

- From the laptop over the tailnet: `ssh <name>` works and the password attempt is refused. From a non-tailnet address
  (if you can test one), login is refused.
- `pmset -g` shows `sleep 0` (dedicated). `tailscale status` OK. `socketfilterfw --getglobalstate` shows enabled.
- Docker probe bound to 127.0.0.1. `gh auth status`, `claude --version` from a **fresh** non-interactive SSH command
  (`ssh <name> 'gh auth status; claude --version'`), which tests that PATH works without a login shell.
- Dedicated: reboot with the owner's OK and check everything comes back without anyone touching the Mac.

## Undo summary

- `sudo rm /etc/ssh/sshd_config.d/100-key-only.conf` (this also removes the `AllowUsers` tailnet lock; delete only that line
  to re-allow LAN logins); turn off Remote Login in Sharing.
- `sudo pmset -a disablesleep 0`, `sudo pmset restoredefaults` (resets all power settings; ask first).
- `sudo socketfilterfw --setstealthmode off` / `--setglobalstate off`.
- Tailscale: `sudo tailscale down`, `sudo brew services stop tailscale`, `brew uninstall tailscale`.
- launchd: `launchctl bootout gui/$(id -u)/<label>` and delete the plist.
