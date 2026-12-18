# Throwaway sandbox for the agent: it sees only the mounted task checkout.
FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends git nodejs npm build-essential \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g @anthropic-ai/claude-code
WORKDIR /work
