# vdesk — virtual desktop for AI agents (computer use) on a headless server.
# Xvfb display :99 (socket shared with the host via /tmp/.X11-unix), XFCE, x11vnc + noVNC.
FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      xvfb x11-utils x11-xserver-utils xdotool scrot wmctrl \
      xfce4 xfce4-terminal dbus-x11 at-spi2-core \
      x11vnc novnc websockify \
      fonts-noto-core fonts-noto-color-emoji procps ca-certificates tzdata \
  && rm -rf /var/lib/apt/lists/* \
  && groupadd -g 1000 agent && useradd -m -u 1000 -g 1000 -s /bin/bash agent \
  && ln -sf vnc.html /usr/share/novnc/index.html
COPY entrypoint.sh /usr/local/bin/
USER agent
WORKDIR /home/agent
EXPOSE 5900 6080
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
