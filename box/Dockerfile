# Two things, both Linux, both built for the processor in this computer (Intel or Arm).
#
#   box    the pretend NjordLINK+. Debian 12, which Raspberry Pi OS is built on, with Viam's own program on it.
#          Viam then sends it the same readers it sends a real box. Only the wires are made up: wires.py for NMEA 2000,
#          and connectors/<id>/pretend.py for a plug of its own. python3-venv is for the readers written in Python.
#   tools  what sets it up: Viam's command tool and its Python kit.

FROM debian:12-slim AS box
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends python3 python3-venv ca-certificates curl >/dev/null \
 && curl -fsSL -o /usr/local/bin/viam-server \
      "https://storage.googleapis.com/packages.viam.com/apps/viam-server/viam-server-stable-$(uname -m)" \
 && chmod 755 /usr/local/bin/viam-server
COPY wires.py start.sh /box/
COPY connectors /box/connectors/
# Git on Windows may have turned the line endings round, and a shell can't read those.
RUN sed -i 's/\r$//' /box/start.sh
CMD ["sh", "/box/start.sh"]

FROM python:3.12-slim-bookworm AS tools
RUN python -c "import platform, urllib.request; \
arch = {'x86_64': 'amd64', 'aarch64': 'arm64'}[platform.machine()]; \
urllib.request.urlretrieve('https://storage.googleapis.com/packages.viam.com/apps/viam-cli/viam-cli-stable-linux-' + arch, '/usr/local/bin/viam')" \
 && chmod 755 /usr/local/bin/viam \
 && pip install --quiet --no-cache-dir --root-user-action=ignore viam-sdk==0.86.1
ENV HOME=/owner-keys RUST_LOG=off PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /tools
COPY tools.py page.py wires.py /tools/
ENTRYPOINT ["python", "/tools/tools.py"]
