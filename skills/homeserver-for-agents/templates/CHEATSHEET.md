# <server-name> cheat sheet

## Connect (from the laptop, on the tailnet)
    ssh <name>                       # plain SSH
    mosh <name>                      # survives Wi-Fi changes and laptop sleep
    ssh -t <name> tmux new -A -s work
    zed ssh://<name>/~/projects      # or VS Code / Cursor Remote-SSH
T3 Code: <how the owner opens it: T3 Connect / app>
bb: <bb connect URL>
Remote Control: Claude app → Code → <environment name>

## tmux
    tmux new -s NAME | tmux ls | tmux attach -t NAME
    tmux -L rc attach -t rc          # Remote Control's own tmux (detach: Ctrl-b d)

## Services
    systemctl --user status <t3code bb claude-rc>
    systemctl status tailscaled ssh docker cloudflared

## Watch the agents' desktop (vdesk)
    ssh -L 6080:localhost:6080 <name>   → http://localhost:6080

## CLIProxyAPI panel
    ssh -L 8317:localhost:8317 -L <callback ports…> <name>   → http://localhost:8317/management.html

## Publish an app (Cloudflare Tunnel)
    docker compose up -d                                  # ports bind 127.0.0.1
    sudoedit /etc/cloudflared/config.yml                  # add above the 404 rule
    sudo cloudflared tunnel --config /etc/cloudflared/config.yml ingress validate
    cloudflared tunnel route dns <tunnel> <app>.<domain> && sudo systemctl restart cloudflared

## Secrets
    newsecret APP · loadsecrets APP · withsecrets APP -- CMD     # ~/.secrets/APP.env (600)

## Health
    tailscale status · sudo ufw status · docker ps · df -h / · free -h
    [ -f /var/run/reboot-required ] && cat /var/run/reboot-required.pkgs
    post-reboot-check

## If locked out (at the keyboard or the cloud console)
    sudo ufw allow OpenSSH        # re-open SSH on the LAN/public IP
    sudo tailscale up             # re-join the tailnet
    # if sshd has an AllowUsers <user>@100.64.0.0/10 line: remove it, then sudo systemctl reload ssh
