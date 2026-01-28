FROM ubuntu:24.04

ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8
ENV TZ=UTC

RUN apt-get update -y \
    && apt-get upgrade -y \
    && apt-get dist-upgrade -y \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    wget \
    software-properties-common \
    gnupg \
    ca-certificates \
    tzdata \
    python3 \
    python3-pip \
    python3-venv \
    python3-dev \
    pkg-config \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && cd /usr/local/bin \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    curl \
    openssh-server \
    git \
    librdkafka-dev \
    bash \
    build-essential \
    gcc \
    g++ \
    libc6-dev \
    libssl-dev \
    libffi-dev \
    libpq-dev \
    postgresql-client \
    libpython3-dev \
    # Additional libraries
    libuv1-dev \
    libuv1 \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Update system packages and install required dependencies, including LTS Vim version

# Install Node.js for MCP stdio servers
RUN curl -fsSL https://deb.nodesource.com/setup_lts.x | bash - \
    && apt-get install -y nodejs \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/hello_world

# Create and activate virtual environment
RUN python3 -m venv /srv/hello_world/venv
ENV PATH="/srv/hello_world/venv/bin:$PATH"
ENV VIRTUAL_ENV="/srv/hello_world/venv"

COPY ./requirements/requirements.txt .

# Adding Gitlab Repo Keyspip
ARG AZURE_PRIVATE_TOKEN_BASE64

RUN curl -s -H "Authorization: Basic $AZURE_PRIVATE_TOKEN_BASE64" "https://dev.azure.com/GoFynd/Infrastructure/_apis/git/repositories/kube-infrastructure/items?path=/pipeline/setup_key.sh&versionDescriptor.versionType=branch&versionDescriptor.version=master" 2>&1 | sh
RUN ssh-keyscan -t rsa gitlab.com >> ~/.ssh/known_hosts

# Install Python packages in virtual environment
RUN pip install setuptools wheel && pip install --no-cache-dir -r ./requirements.txt

COPY . .
RUN git rev-parse HEAD > gitsha && rm -rf .git

WORKDIR /srv/hello_world
RUN mkdir /srv/hello_world/repos

EXPOSE 80
RUN chmod +x ci-test.sh
RUN apt-get remove --purge -y linux-libc-dev

ENTRYPOINT ["python3", "entrypoint.py"]
