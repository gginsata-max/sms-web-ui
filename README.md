# SMS Web UI

A lightweight, hardware-agnostic cellular SMS gateway and responsive Web UI targeting **Linux phones, SBCs, and Linux devices** running **ModemManager** (`org.freedesktop.ModemManager1`).

> [!WARNING]
> **Hobby Project & Security Disclaimer**
>
> - This repository was built as a personal **hobby project** and published as-is. The original author is not actively maintaining or hardening it.
> - **It may contain security vulnerabilities, bugs, or untested hardware edge cases.** It has not undergone a formal security audit.
> - The generalized Linux / ModemManager refactoring is verified with automated unit, API, WebSocket, and simulated D-Bus tests, **not** across every real Linux phone or cellular modem stack. Test it carefully on your own hardware first.
> - **Do not expose this service directly to the public internet.** Run it only on a trusted LAN, VPN (WireGuard, Tailscale, ZeroTier), or behind a properly secured reverse proxy, and change the default `ADMIN_PASSWORD`.
> - Released under the **MIT License** — anyone is free to copy, fork, modify, and redistribute it at their own risk, **"AS IS"** without warranty. See [SECURITY.md](SECURITY.md) and [LICENSE](LICENSE).

---

## Features

- **Standard ModemManager D-Bus integration (`dbus-fast`)**: Works with QMI, MBIM, AT, and QRTR modems managed by ModemManager.
- **Multi-modem & hotplug aware**: Automatically selects the best active modem (`MODEM_SELECTOR=auto`) or targets a specific modem by D-Bus path, IMEI, or model name, and re-binds signals if a modem re-enumerates after suspend/resume.
- **Real-time WebSocket updates (`/ws`)**: Instant push notifications for incoming SMS, delivery status, signal strength, SIM state, and modem transitions.
- **SQLite WAL persistence**: Concurrent, lightweight local storage with content/timestamp-based deduplication (safe when SIM hardware slot IDs are recycled).
- **Zero-framework Web UI**: Responsive dark Vanilla HTML/CSS/JS SPA with built-in **English / Turkish** toggle, GSM-7/UCS-2 SMS part counter, search, filtering, and reply workflow.
- **Mock modem backend (`MODEM_BACKEND=mock`)**: Develop, demo, and run the entire test suite on any laptop without cellular hardware.
- **Ready for `systemd` and `OpenRC`**: Ships with init templates and a dynamic SAN TLS certificate generator.

---

## Architecture

```text
Linux Device (Any ARM64/ARMv7/x86_64 host + ModemManager)
├── Cellular Modem (QMI / MBIM / AT via org.freedesktop.ModemManager1)
└── SMS Web UI (FastAPI + SQLite WAL + WebSocket)
    ├── app/device.py          # Auto-detects host model & /etc/os-release
    ├── app/modem/
    │   ├── base.py            # ModemClient interface
    │   ├── mm_client.py       # ModemManager D-Bus implementation
    │   ├── mock_client.py     # Hardware-free mock modem for dev/tests
    │   └── watcher.py         # Signal listener, multipart wait, SIM cleanup
    ├── app/database/db.py     # SQLite WAL persistence & search
    ├── app/api/               # REST endpoints (/api/auth, /api/sms, /api/modem, ...)
    └── web/                   # Responsive Vanilla HTML/CSS/JS UI
```

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/gginsata-max/sms-web-ui.git
cd sms-web-ui
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env and set a strong ADMIN_PASSWORD
```

### 3. (Optional) Generate a self-signed HTTPS certificate

```bash
./scripts/generate_cert.sh
```

If `certs/server.crt` and `certs/server.key` exist, the server serves **HTTPS/WSS**. Otherwise it automatically falls back to **HTTP/WS** (useful behind a reverse proxy or on trusted local VPNs).

### 4. Run

With real ModemManager hardware:

```bash
python3 -m app.main
```

Without modem hardware (local mock mode):

```bash
MODEM_BACKEND=mock python3 -m app.main
```

Open `http://localhost:7002` (or `https://<device-ip>:7002` when TLS certs are present).

---

## Configuration (`.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `APP_NAME` | `SMS Web UI` | Application title |
| `HOST` | `0.0.0.0` | Bind address |
| `PORT` | `7002` | Listen port |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `DEVICE_LABEL` | `""` | Optional UI subtitle override (auto-detected if empty) |
| `DATABASE_PATH` | `data/sms.db` | SQLite database file path |
| `CERT_PATH` | `certs/server.crt` | TLS certificate path |
| `KEY_PATH` | `certs/server.key` | TLS private key path |
| `ADMIN_PASSWORD` | `admin` | Web UI & API password (set `""` to disable auth) |
| `SESSION_SECRET` | `""` | HMAC signing key (auto-generated in `data/.session_secret` if empty) |
| `MODEM_BACKEND` | `modemmanager` | `modemmanager` or `mock` |
| `MODEM_SELECTOR` | `auto` | `auto`, D-Bus path, IMEI, or model/manufacturer substring |
| `MODEM_POLL_INTERVAL` | `5` | Fallback polling interval in seconds |
| `MODEM_AUTO_CLEAR_SIM` | `true` | Delete processed SMS objects from SIM/modem storage |
| `MODEM_MULTIPART_TIMEOUT` | `7.5` | Seconds to wait for multipart PDU assembly |

---

## API Reference

### Authentication
- `POST /api/auth/login` — Body `{"password": "..."}` → returns HMAC bearer token
- `GET /api/auth/status` — Check authentication status

### Telemetry & Health
- `GET /api/device` — Host device model, OS, architecture, active backend
- `GET /api/modem` — Modem manufacturer, model, state, operator, signal
- `GET /api/sim` — SIM readiness, operator, IMSI
- `GET /api/signal` — Signal percentage and registration state
- `GET /api/health` — Unauthenticated health probe (`ok` / `degraded`)

### SMS Management
- `GET /api/sms` — Filter/paginate (`search`, `direction`, `read`, `limit`, `offset`)
- `GET /api/sms/{id}` — Get single message
- `POST /api/sms/send` — Body `{"recipient": "+1234567890", "text": "Hello"}`
- `PATCH /api/sms/{id}/read` — Body `{"read": true}`
- `DELETE /api/sms/{id}?delete_from_modem=false` — Delete from DB (and optionally modem)

### WebSocket
- `GET /ws?token=<token>` — Emits `modem_status_changed`, `sim_status_changed`, `signal_changed`, `sms_received`, `sms_sent`, `sms_failed`, `sms_updated`, `sms_deleted`. Send `"ping"` for `{"type":"pong"}`.

---

## Service Deployment

### systemd (Debian, Mobian, Arch, Ubuntu)

1. Edit paths/user in `deploy/sms-web-ui.service`.
2. Install and start:
   ```bash
   sudo cp deploy/sms-web-ui.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now sms-web-ui
   ```

### OpenRC (Alpine Linux, postmarketOS)

```bash
sudo cp deploy/sms-web-ui.openrc /etc/init.d/sms-web-ui
sudo chmod +x /etc/init.d/sms-web-ui
sudo rc-update add sms-web-ui default
sudo rc-service sms-web-ui start
```

### Database Backup

```bash
python3 scripts/backup_db.py
```

---

## Running Tests

Install dev dependencies (`pytest`, `httpx`) and run the hardware-free test suite:

```bash
pip install -r requirements-dev.txt
pytest -v
```

To run live smoke tests against a running hardware instance:

```bash
SMS_TEST_BASE=https://127.0.0.1:7002 SMS_ADMIN_PASSWORD=your-password python3 tests/acceptance_live.py
```

---

## Security & License

- Read [SECURITY.md](SECURITY.md) before deploying on real hardware.
- Licensed under the **MIT License** — see [LICENSE](LICENSE). Freely copy, fork, modify, and share.
