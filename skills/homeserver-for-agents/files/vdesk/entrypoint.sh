#!/bin/bash
# Start Xvfb :99 + XFCE + x11vnc + noVNC. Exit (so Docker restarts us) if any of them dies.
set -u
export DISPLAY=:99 HOME=/home/agent
rm -f /tmp/.X99-lock /tmp/.X11-unix/X99            # stale after a container restart

# First start: seed the default XFCE panel so no "first start of the panel" dialog pops up.
P=$HOME/.config/xfce4/xfconf/xfce-perchannel-xml
[ -f $P/xfce4-panel.xml ] || { mkdir -p $P; cp /etc/xdg/xfce4/panel/default.xml $P/xfce4-panel.xml; }
# Compositor off: lighter, and avoids black windows in screenshots on Xvfb.
[ -f $P/xfwm4.xml ] || cat > $P/xfwm4.xml <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfwm4" version="1.0"><property name="general" type="empty"><property name="use_compositing" type="bool" value="false"/></property></channel>
XML

# -extension MIT-SHM: host apps live in another IPC namespace; with shared memory their windows render black.
Xvfb :99 -screen 0 "${VDESK_GEOMETRY:-1280x800x24}" -ac -nolisten tcp -extension MIT-SHM &
for _ in $(seq 50); do xdpyinfo >/dev/null 2>&1 && break; sleep 0.2; done
xset s off s noblank -dpms 2>/dev/null
dbus-launch --exit-with-session startxfce4 >/tmp/xfce.log 2>&1 &
x11vnc -display :99 -forever -shared -nopw -quiet -noshm -rfbport 5900 >/tmp/x11vnc.log 2>&1 &
websockify --web /usr/share/novnc 6080 localhost:5900 >/tmp/novnc.log 2>&1 &
wait -n
echo "vdesk: a component exited; restarting container" >&2
exit 1
