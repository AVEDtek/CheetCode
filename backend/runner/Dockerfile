# The runner service: runs player code for the CheetCode backend (see README, "Deploying").
# Build from backend/, so the image can take the runner package and nothing else:
#   docker build -f runner/Dockerfile -t cheetcode-runner .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /work

# Player code runs as `sandbox`. The service runs as root, so that it can start
# processes as `sandbox` and so that `sandbox` can't read its environment (the token).
# `sandbox` can write only to its own job directory, made under /work/jobs (0711:
# it can't list other jobs) and deleted after each run. Hosts mount fresh, world-
# writable directories at runtime (Render: /tmp, /opt/render-ssh), so the service
# locks those at startup too (service.SHARED_WRITABLE_DIRS).
RUN useradd --system --no-create-home --shell /usr/sbin/nologin sandbox \
 && mkdir -m 0711 /work/jobs \
 && chmod 0711 /tmp /var/tmp

# Only the runner: no problem bank, no game server.
COPY cheetcode/__init__.py cheetcode/
COPY cheetcode/runner/__init__.py cheetcode/runner/execute.py cheetcode/runner/harness.py \
     cheetcode/runner/service.py cheetcode/runner/
RUN chmod -R a+rX,go-w /work/cheetcode

# Set CHEETCODE_RUNNER_TOKEN when running the container; never bake it into the image.
ENV TMPDIR=/work/jobs CHEETCODE_RUNNER_USER=sandbox PORT=10000
EXPOSE 10000
CMD ["python", "-m", "cheetcode.runner.service"]
