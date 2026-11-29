ARG BASE_IMAGE=docker.1ms.run/library/ubuntu:22.04
FROM ${BASE_IMAGE}

ARG APT_MIRROR=http://mirrors.ustc.edu.cn/ubuntu-ports
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1 SUMO_HOME=/usr/share/sumo

RUN sed -i \
      -e "s|http://ports.ubuntu.com/ubuntu-ports|${APT_MIRROR}|g" \
      -e "s|http://archive.ubuntu.com/ubuntu|${APT_MIRROR}|g" \
      /etc/apt/sources.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg software-properties-common \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update \
    && apt-get install -y --no-install-recommends python3.11 python3.11-venv sumo sumo-tools ffmpeg \
    && python3.11 -m venv /opt/venv \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN /opt/venv/bin/python -m pip install --upgrade pip \
    && /opt/venv/bin/python -m pip install --index-url "${PIP_INDEX_URL}" -r /tmp/requirements.txt \
    && /opt/venv/bin/python -m pip check

WORKDIR /app
COPY app/ /app/
COPY docker-entrypoint.sh /usr/local/bin/edge-entrypoint
RUN chmod +x /usr/local/bin/edge-entrypoint /app/edge_deploy/preflight_cpu.sh \
    && mkdir -p /workspace/output

ENTRYPOINT ["/usr/local/bin/edge-entrypoint"]
CMD ["demo"]
