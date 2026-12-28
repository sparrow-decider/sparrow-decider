# Run `sparrow-decider serve` as a service

`sparrow-decider serve` puts one local model behind HTTP, for programs that are not written in Python or that
should share one copy of the model. This page is what you need to keep it running: the limits, the health
check, the log, a systemd unit and a container file.

## Limits: read these first

- **No sign-in.** Anyone who can reach the port can ask the model and read its answers. `$SPARROW_API_KEY` is
  sent by the client to servers that check a key; this server does not check one.
- **No TLS.** It speaks plain HTTP.
- **So keep it on 127.0.0.1, or put a proxy in front.** The default `--host 127.0.0.1` can be reached only from
  the same computer. For anything else, run a reverse proxy (nginx, Caddy, Envoy, your gateway) that does the
  sign-in and the TLS, and let only the proxy reach this server.
- **It is a small server from Python's standard library**, with a thread for each connection and one model. It
  has no rate limit and no request queue of its own. It holds 128 connections that wait to be accepted; before
  0.5.1 it held 5, and a burst of 50 new connections lost about half.
- **One request body is at most 1 MiB.** The models read the first 512 tokens of the text.
- **Text only.** Images, audio and packs are refused.
- It answers only to its own host names unless you allow others: see `--allow-host` below.

## Routes

| Route | What it gives |
|---|---|
| `POST /v1/systemone` | answers; the body is `{"state": ..., "questions": {...}}` and needs `Content-Type: application/json` |
| `GET /health` | `{"status": "ok", "model": "...", "inputs": ["text"], "version": "..."}`. The health check. `GET /` gives the same |
| `GET /metrics` | counts since the start, in the Prometheus text format |
| `GET /v1/packs` | `{"packs": []}`: this server loads no packs |

Every error is JSON: `{"error": {"code": "...", "message": "..."}}`, with status 400 (not JSON), 403 (a web page
of another site), 404, 405, 411, 413 (over 1 MiB), 415 (no JSON content type), 421 (a host name it does not
answer to), 422 (a question it cannot use) or 500. A 405 is the answer to any method other than GET and POST,
and it carries `Allow: GET, POST`; a GET or POST to a path that is not in the table gets 404.

Start the server in one terminal, with `sparrow-decider serve`, and ask it from another:

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/v1/systemone -H 'Content-Type: application/json' -d '{"state": "I was charged twice",
  "questions": {"team": {"type": "choice", "instructions": "Which team?",
                         "criteria": {"billing": "charges, refunds", "travel": "flights, hotels"}}}}'
```

## Logs and metrics

By default the server prints its start line on stderr and then nothing. Start it with `--access-log` for one
line on stderr for each request:

```text
2026-12-25T10:31:07+0000 127.0.0.1 POST /v1/systemone 200 187 0.9ms
```

That is the time, the client address, the method, the path without its query string, the status, the bytes sent
and the milliseconds. The line never holds the text that was sent or the answer. Behind a proxy the client
address is the proxy's: take the caller from the proxy's own log. A request that fails inside the server
prints a `request failed` line with the reason, with or without `--access-log`.

`GET /metrics` gives:

```text
sparrow_decider_info{version="0.5.1",model="sparrow-nano-general-v1.1"} 1
sparrow_decider_uptime_seconds 3605.118
sparrow_decider_requests_total{status="200"} 6412
sparrow_decider_requests_total{status="422"} 3
sparrow_decider_request_seconds_sum 5.731402
```

The counts start again at zero when the server restarts. There is no histogram: for percentiles, measure at
the proxy or in the caller. `/metrics` has no sign-in either, like every route.

## systemd

Install into a virtual environment owned by root, and run as a user that owns nothing. If you are root
already, as in most containers, leave out `sudo`:

```bash
sudo python3 -m venv /opt/sparrow
sudo /opt/sparrow/bin/pip install sparrow-decider==0.5.1
sudo useradd --system --no-create-home --shell /usr/sbin/nologin sparrow
```

`/etc/systemd/system/sparrow-decider.service`:

```ini
[Unit]
Description=sparrow-decider: one local decision model over HTTP on 127.0.0.1
After=network.target

[Service]
User=sparrow
Group=sparrow
ExecStart=/opt/sparrow/bin/sparrow-decider serve --host 127.0.0.1 --port 8000 --access-log
Restart=on-failure
RestartSec=2
# The model is read once at start; nothing is written, so the file system can be read-only.
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
MemoryMax=512M

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sparrow-decider
curl -s http://127.0.0.1:8000/health
journalctl -u sparrow-decider -f          # the start line and, with --access-log, the requests
```

- The server stops at once on SIGTERM, which is what `systemctl stop` sends. Requests in flight are dropped, so
  let the caller retry: the package's own client does.
- `serve` is one process. It starts itself again once at launch to limit the maths library to one thread, and
  the new program takes the place of the first under the same name, so systemd sees one process id, and
  `systemctl status`, `ps` and `pgrep -f 'sparrow-decider serve'` show `sparrow-decider serve ...`. Set
  `Environment=OPENBLAS_NUM_THREADS=1` in the unit if you want no restart at all.
- For a model that is not in the package, such as `micro-general` or one saved by `tune`, put the `.sparrow`
  file in a folder the service user can read and add `Environment=SPARROW_MODELS=/opt/sparrow/models` and
  `--model NAME` to `ExecStart`. `ProtectHome=true` hides `~/.cache/sparrow-decider`.
- systemd has no HTTP health check of its own. Point your monitoring at `GET /health`.

## A container

No image is published. This file builds one of about 320 MB on `python:3.12-slim`:

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir sparrow-decider==0.5.1 && useradd --system --no-create-home sparrow
USER sparrow
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
# 0.0.0.0 inside the container only. Publish the port to 127.0.0.1 on the host: see below.
CMD ["sparrow-decider", "serve", "--host", "0.0.0.0", "--port", "8000", "--access-log"]
```

```bash
docker build -t sparrow-decider-serve .
docker run -d --name sparrow --read-only --memory 512m -p 127.0.0.1:8000:8000 sparrow-decider-serve
curl -s http://127.0.0.1:8000/health
docker inspect --format '{{.State.Health.Status}}' sparrow      # healthy
docker logs -f sparrow
```

- `-p 127.0.0.1:8000:8000` publishes the port to the host's loopback address only. `-p 8000:8000` would open it
  to every machine that can reach the host, with no sign-in.
- `docker stop sparrow` stops it at once, with exit code 143. `serve` is process 1 in this container, and Linux
  gives process 1 no default action for SIGTERM, so `serve` handles that signal itself from 0.5.1 on. Kubernetes
  ends a pod with the same signal.
- With `--host 0.0.0.0` the server answers to any host name. To narrow that, add `--allow-host NAME` for each
  name callers use, for example the service name in a compose file. The health check above keeps working with
  no further flag: `127.0.0.1` and `localhost` are always answered.
- The server prints a warning line at start with `--host 0.0.0.0`. In a container whose port is published to
  loopback only, that is expected.
- As a sidecar in Kubernetes, use `httpGet` on `/health` port 8000 for the liveness and readiness probes, and
  call it from the other container at `http://127.0.0.1:8000`.

## Memory and CPU

Measured by an independent tester on 0.5.0 with the default model, in a container on a laptop, so treat the
figures as rough: about 46 MB of memory idle and 57 to 59 MB after 6,500 requests, healthy in under a second
from start. Our own check of the container above showed 32 MiB just after start. `tiny-general` and
`small-general` need more memory and far more CPU for each answer. The
`MemoryMax=512M` and `--memory 512m` above leave room for the default model; they were not tuned.

## Upgrading

Install the new version into the same environment and restart the service. A release may add fields to the
`/v1/systemone` request and answer, and a patch release does not break the existing ones: see
[Versions and support](../versioning.md). After the restart, `GET /health` shows the new `version`.

## What was checked

- The container file was built and run with the 0.5.1 wheel: the image was 317 MB, the container ran read-only as the user `sparrow`, used 32 MiB of memory just after
  start, and its health check reported healthy.
- `docker stop` on that container, with the 0.5.1 code: 0.4 s, exit code 143. With 0.5.0, and with the first
  0.5.1 build, an independent tester measured 10.3 s and exit code 137 (killed).
- Under systemd 257 an independent tester started the unit from this page with the first 0.5.1 build: it ran as
  `sparrow`, one process, and `systemctl stop` took 0.01 s. That run was not repeated after the SIGTERM change;
  outside a container the server still ends as a program stopped by SIGTERM (checked with `kill -TERM`).
- The unit file passed `systemd-analyze verify` with systemd 252 in a Debian 12 container.
- A burst of 50 new connections, three times, in a container: 0.5.0 lost 15 to 30 of the 50 each time, and 0.5.1
  answered all of them.
- Kubernetes was not tried, and nothing here was measured on a server.
