# rl-policy-server image: serves the trained PPO policy over HTTP so the
# patched PCF can BE the agent.
#
# Build context expects to be the repo root, so policy_server.py + simulator.py
# + sla.py + env.py + the .zip checkpoint at scripts/rl/ are visible.
#
# Build:
#   docker build -f dockerfiles/rl-policy-server/Dockerfile \
#                -t ghcr.io/alyelaswad/rl-policy-server:v2 .
#
# Run locally for smoke test:
#   docker run --rm -p 8090:8090 ghcr.io/alyelaswad/rl-policy-server:v2
#
# Notes on versions: ppo_realistic.zip was saved with numpy 2.x (cloudpickle
# embeds the `numpy._core` module path, not the 1.x `numpy.core` path), so the
# image MUST use numpy >= 2.0. stable-baselines3 only added numpy 2.x support
# at v2.5 (sb3 2.4 still pins numpy<2.0). Ranges below let pip resolve a
# compatible set; the resolver will likely pick sb3 2.5/2.6 + gymnasium 1.x.

FROM python:3.11-slim

WORKDIR /app

# Torch is the heavy dep; install CPU-only wheel from the official index.
RUN pip install --no-cache-dir \
        --index-url https://download.pytorch.org/whl/cpu \
        torch==2.4.1 \
 && pip install --no-cache-dir \
        "numpy>=2.0,<3" \
        "gymnasium>=0.29" \
        "stable-baselines3>=2.5"

COPY scripts/rl/simulator.py     /app/simulator.py
COPY scripts/rl/sla.py           /app/sla.py
COPY scripts/rl/env.py           /app/env.py
COPY scripts/rl/policy_server.py /app/policy_server.py
COPY scripts/rl/ppo_realistic.zip /app/ppo_realistic.zip

ENV MODEL_PATH=/app/ppo_realistic.zip
ENV PORT=8090

EXPOSE 8090

# Warm-load happens inside policy_server.main() before serve_forever().
CMD ["sh", "-c", "python3 -u /app/policy_server.py --model ${MODEL_PATH} --host 0.0.0.0 --port ${PORT}"]
