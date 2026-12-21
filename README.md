# Apstra Network Workspace

A centralized, authenticated web workspace for operating Juniper Apstra network infrastructure.

Apstra Network Workspace turns the repository's existing MCP server into a multi-user network management platform. Network operations are presented as purpose-built workflows — dashboards, blueprints, topology, devices, configuration, anomalies, deployment, and an AI assistant — while MCP remains the internal execution layer.

> MCP is an implementation detail. Operators do not need to understand or invoke MCP tools to use the workspace.

---

## Highlights

- **Secure authentication portal** with enterprise dark-mode NOC design.
- **Server-side sessions** using opaque tokens stored as hashes in the database.
- **Argon2id password hashing** with password policy enforcement.
- **Role-based access control (RBAC)** enforced on every API and MCP operation.
- **Admin-only user management** with roles, enable/disable, password reset, and deletion.
- **Audit logging** for authentication, user, settings, deployment, and network operations.
- **First-run bootstrap** for the initial Super Admin; no default credentials.
- **Blueprint-aware workspace** with a persistent active-blueprint context.
- **Interactive React Flow topology** with device and link inspection.
- **Dedicated configuration modules** for links, resources, allocations, generators, and templates.
- **Deployment Center** with explicit confirmation and audit-backed history.
- **Read-only AI Network Assistant** using live workspace context, with deterministic fallback.
- **Advanced MCP Tool Console** for diagnostics and manual tool execution.
- **SQLite by default**, PostgreSQL-ready through `DATABASE_URL` and Alembic.
- **Docker deployment** with a persistent data volume.

---

## Application Modules

### Dashboard
Live operational overview including:

- Total and active blueprints
- Total and connected devices
- Device health percentage
- Network anomalies and high/critical counts
- Deployment status and recent deployment history
- Recent network and security activity
- Blueprint overview and quick actions

### Blueprint Management
- List, create, open, switch, and delete blueprints
- Freeform blueprint creation
- Datacenter blueprint creation with explicit template ID
- Blueprint workspace with status, device counts, anomaly counts, and deployment history
- Persistent active blueprint context across modules

### Network Topology
- Interactive React Flow canvas with pan/zoom/minimap
- Spine / leaf / other layered layout
- P2P and aggregate link edges
- Device and link detail panels
- Interface, speed, status, and raw property inspection
- Unresolved-link warnings instead of invented connections

### Systems / Device Management
- Device inventory with hostname, management IP, role, model, status, agent status, and management level
- Search and filters
- Device detail drawer
- Device onboarding workflow with explicit confirmation
- Device profile import and assignment workflows

### Network Configuration
Dedicated interfaces for:

- P2P links
- Aggregate links / LAG
- Global resource pools (ASN, IP, integer)
- Resource groups
- Resource allocations and allocated resources
- Resource generators
- Junos / Jinja2 configuration templates

### Anomaly Monitoring
- Centralized anomaly list for the active blueprint
- Severity, affected device, description, status, and timestamp
- Search and severity/status filters
- Raw anomaly detail inspection

### Deployment Center
- Current blueprint status
- Explicit deployment confirmation
- Operator-provided staging version
- Deployment description
- Audit-backed deployment history
- Clear notice where the current MCP integration cannot supply Apstra-native pending changes or staging metadata

### AI Network Assistant
- Read-only conversational assistant
- Builds context from the active blueprint, devices, anomalies, links, and deployment history
- OpenAI-compatible provider integration when configured
- Deterministic live-data summary fallback when no provider is configured or the provider fails
- Never executes network-changing operations
- No credentials or secrets are included in the prompt context

### Administration
- User management
- Role and permission matrix
- Active session management with revocation
- Audit log
- Application security information
- Apstra connection settings
- AI provider settings

### Advanced MCP Tool Console
- Secondary module for developers and diagnostics
- Dynamically generated forms from actual MCP tool schemas
- Same server-side permissions, CSRF, and audit enforcement as the rest of the workspace
- Not the primary operator experience

---

## Architecture

```text
React 18 + TypeScript + Vite
        │
        │  HttpOnly session cookie + CSRF header
        ▼
FastAPI backend
  ├── Authentication / sessions / CSRF / RBAC
  ├── Domain services and structured adapters
  ├── AI assistant service
  └── MCP gateway (permission + audit + cache)
        │
        ▼
Existing MCP registry / apstra_mcp.py
        │
        ▼
Existing apstra_core.py
        │
        ▼
Juniper Apstra controller
        │
        ▼
SQLite (default) / PostgreSQL via SQLAlchemy + Alembic
```

The workspace does **not** implement a second Apstra REST client. All network operations call the existing MCP tools. Structured views are produced by an adapter layer that parses and normalizes the MCP responses while preserving raw payloads for detail panels.

---

## Roles and Access

| Capability | Super Admin | Admin | Network Operator | Viewer |
| --- | --- | --- | --- | --- |
| View dashboards, blueprints, topology, devices, anomalies, resources | Yes | Yes | Yes | Yes |
| Create / delete blueprints | Yes | Yes | No | No |
| Create / delete P2P and aggregate links | Yes | Yes | Yes | No |
| Create config templates and assign templates | Yes | Yes | Yes | No |
| Delete config templates | Yes | Yes | No | No |
| Create resource pools / groups / allocations / generators | Yes | Yes | Yes | No |
| Delete resources | Yes | Yes | No | No |
| Onboard devices | Yes | Yes | No | No |
| Deploy blueprint changes | Yes | No | No | No |
| Manage users (non-Super-Admin accounts) | Yes | Yes | No | No |
| Manage Super Admin accounts | Yes | No | No | No |
| View audit log | Yes | Yes | No | No |
| View sessions / revoke sessions | Yes | Yes | No | No |
| Change global security settings | Yes | No | No | No |
| Read Apstra / AI settings | Yes | Yes | No | No |
| Write Apstra / AI settings | Yes | No | No | No |
| Advanced MCP Tool Console | Per tool permission | Per tool permission | Per tool permission | Read-only tools |

All authorization is enforced server-side. Hiding a button is never the only control.

---

## Quick Start: Local Development

### Prerequisites

- Python 3.12+
- Node.js 18+ / 20+
- Access to a Juniper Apstra controller for live network data

### Backend

```bash
cd /home/ubuntu/platform_mcp

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Edit `.env` for local development:

```dotenv
APP_ENV=development
APP_SECRET_KEY=<generated-secret>
DATABASE_URL=sqlite:///./data/apstra.db
COOKIE_SECURE=false
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:8000
```

Apply the database schema and start the backend:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

- Application: `http://localhost:8000`
- Health check: `http://localhost:8000/api/health`
- API documentation (non-production only): `http://localhost:8000/api/docs`

### First-Run Setup

On first startup, the application requires creation of the initial Super Admin:

1. Open `http://localhost:8000/setup`
2. Create the first Super Admin with a strong password
3. Sign in
4. Configure Apstra under **Administration → Settings → Apstra Connection**
5. Configure the AI provider under **Administration → Settings → AI Provider** (optional)

The setup page is disabled after the first administrator exists. No default production credentials are included.

### Frontend

For a separate Vite development server:

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server runs at `http://localhost:5173` and proxies `/api` to `http://localhost:8000`.

To build production assets served directly by FastAPI:

```bash
cd frontend
npm run build
```

The build output is written to `app/static/`.

---

## Docker Deployment

```bash
cp .env.example .env
```

Set at minimum:

```dotenv
APP_ENV=production
APP_SECRET_KEY=<long-random-secret>
COOKIE_SECURE=true
DATABASE_URL=sqlite:////app/data/apstra.db
ALLOWED_ORIGINS=https://your-workspace.example.com
```

Start the service:

```bash
docker compose up -d --build
```

- The application is exposed on port `8000`.
- The named volume `apstra_data` persists `/app/data`, including the SQLite database, users, sessions, audit history, and encrypted settings.
- Put the service behind an HTTPS reverse proxy in production.
- Set `FORWARDED_ALLOW_IPS` to your trusted proxy addresses so `X-Forwarded-*` headers are handled correctly.

Health check:

```bash
curl http://localhost:8000/api/health
```

---

## Environment Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `APP_ENV` | `development`, `test`, or `production` | `development` |
| `APP_NAME` | Display name | `Apstra Network Workspace` |
| `APP_SECRET_KEY` | Key material for encryption and signing | Insecure development default |
| `DATABASE_URL` | SQLAlchemy database URL | `sqlite:///./data/apstra.db` |
| `COOKIE_SECURE` | Secure cookie flag | `true` in production |
| `COOKIE_SAMESITE` | Session cookie SameSite policy | `lax` |
| `ALLOWED_ORIGINS` | Comma-separated allowed browser origins | localhost origins |
| `SESSION_IDLE_MINUTES` | Sliding idle timeout | `30` |
| `SESSION_ABSOLUTE_HOURS` | Absolute session lifetime | `8` |
| `SESSION_REMEMBER_DAYS` | Remember-me lifetime | `30` |
| `LOGIN_MAX_FAILURES` | Failed attempts before lockout | `5` |
| `LOGIN_FAILURE_WINDOW_MINUTES` | Failure counting window | `15` |
| `LOGIN_LOCKOUT_MINUTES` | Lockout duration | `15` |
| `LOGIN_IP_MAX_FAILURES` | Per-IP failure threshold | `20` |
| `PASSWORD_MIN_LENGTH` | Minimum password length | `12` |
| `BOOTSTRAP_ADMIN_*` | Optional first-run admin bootstrap | Empty |
| `APSTRA_*` | Optional Apstra defaults | Empty |
| `AI_*` | Optional AI provider defaults | Empty |
| `FORWARDED_ALLOW_IPS` | Trusted reverse proxy addresses | `127.0.0.1` |

### Secret Handling

- `.env`, `data/`, SQLite databases, logs, virtual environments, and built assets are excluded from Git.
- Apstra and AI credentials saved through the UI are encrypted at rest using a Fernet key derived from `APP_SECRET_KEY`.
- Changing `APP_SECRET_KEY` makes previously stored encrypted settings unreadable; re-enter them after rotation.
- Never commit real credentials or bootstrap passwords.

---

## Authentication and Security

- **Password hashing:** Argon2id (`argon2-cffi`), automatic rehash when parameters change.
- **Session storage:** opaque random session tokens; only SHA-256 hashes are stored server-side.
- **Cookies:** `HttpOnly`, `SameSite=Lax` by default, `Secure` configurable and enabled by default in production.
- **Session lifecycle:** rotation after login and password change, idle expiration, absolute expiration, revocation on logout/disable/password reset.
- **CSRF:** pre-auth double-submit token for login/setup plus session-bound CSRF tokens for state-changing requests.
- **Rate limiting:** database-backed login throttling by username and IP with lockout.
- **Enumeration resistance:** generic invalid-credential errors; timing equalization with a dummy Argon2 verification; disabled-account notice only after a correct password.
- **Password policy:** length, uppercase, lowercase, digit, symbol, common-password rejection, identity-substring rejection.
- **Server-side authorization:** every network endpoint and MCP operation validates the authenticated user's permissions.
- **Audit trail:** login success/failure/lockout, logout, password changes/resets, user changes, session revocation, settings changes, tool execution/denial, deployments, onboarding, and assistant queries.
- **No authentication tokens in `localStorage`.**
- **MCP logging redaction:** credentials, tokens, and secrets are redacted; verbose HTTP payload logging is opt-in.
- **AI safety:** the assistant receives read-only context and has no tool-execution capability.

---

## API Surface

All endpoints return JSON and require an authenticated session unless explicitly public.

| Group | Prefix | Purpose |
| --- | --- | --- |
| Authentication | `/api/auth` | Login, logout, current user, session status, password change |
| Setup | `/api/setup` | First-run status and initial Super Admin creation |
| Network | `/api/network` | Dashboard, blueprints, devices, topology, anomalies, deployment, onboarding |
| Configuration | `/api/configuration` | Links, pools, groups, allocations, generators, templates |
| Assistant | `/api/assistant` | AI status and read-only chat |
| MCP Console | `/api/tools` | Tool schema listing and manual execution |
| Administration | `/api/admin` | Roles, sessions, application information |
| Users | `/api/users` | User CRUD, role updates, enable/disable, password reset |
| Audit | `/api/audit` | Audit log search |
| Settings | `/api/settings` | Apstra and AI provider configuration |
| Health | `/api/health` | Public health check |

---

## Project Structure

```text
platform_mcp/
├── app/
│   ├── main.py                 # FastAPI app, SPA serving, startup bootstrap
│   ├── config.py               # Environment configuration
│   ├── db.py                   # SQLAlchemy engine/session
│   ├── models.py               # Users, sessions, audit, settings
│   ├── schemas.py              # Auth/admin request/response schemas
│   ├── schemas_network.py      # Network workflow schemas
│   ├── routers/                # Auth, setup, network, configuration, assistant, admin, tools
│   ├── security/               # Passwords, sessions, CSRF, rate limiting, RBAC, dependencies
│   ├── services/               # MCP gateway, result adapters, domain services, AI, audit
│   └── static/                 # Built SPA assets (ignored by Git)
├── frontend/
│   └── src/
│       ├── api/                # Typed API clients
│       ├── auth/               # Auth context and route guards
│       ├── components/         # Layout, UI primitives, icons, modals
│       ├── context/            # Blueprint context
│       └── pages/              # Dashboard, blueprints, topology, devices, config, admin
├── apstra_mcp.py               # Existing FastMCP tool layer
├── apstra_core.py              # Existing Apstra API logic
├── logger_config.py            # Shared logging configuration
├── Templates/                  # Junos/Jinja2 templates
├── alembic/                    # Database migrations
├── tests/                      # Backend test suite
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## Development and Testing

Run backend tests:

```bash
.venv/bin/python -m pytest -q
```

Run frontend type checking and production build:

```bash
cd frontend
npx tsc --noEmit
npm run build
```

Run database migrations:

```bash
alembic upgrade head
alembic check
```

The test suite covers authentication, disabled accounts, session expiry, logout, password hashing, password reset, user creation, role assignment, unauthorized access, viewer/operator/admin restrictions, CSRF, login rate limiting, bootstrap behavior, MCP result parsing, network endpoints, deployment permissions, the AI fallback/provider paths, roles, and session revocation.

---

## Data and Integration Limitations

- **Deployment metadata:** the current MCP surface exposes deploy execution but not pending changes or the staging version. Deployment Center requires an explicitly entered staging version and uses blueprint status plus local audit history. It does not fabricate Apstra-native deployment data.
- **Topology:** derived from systems and P2P/aggregate link responses. Unresolved endpoints are surfaced as warnings rather than silently invented nodes.
- **Freeform blueprints:** device inventory merges `/systems` results with generic-system results where available.
- **Deployment history:** local audit history, not Apstra's native deployment records.
- **Caching:** read results use a short-lived in-process TTL cache. Use a single worker or a shared cache if scaling horizontally.
- **AI provider:** must expose an OpenAI-compatible `/chat/completions` endpoint. Without a configured provider, the assistant returns deterministic live-data summaries.
- **TLS to Apstra:** the existing `apstra_core` HTTP client uses `verify=False` for lab compatibility. Deploy inside a trusted network path until certificate verification is implemented in the core layer.
- **Resource pool deletion:** the existing MCP delete operation removes pools by type and does not accept a pool ID; the UI displays an explicit warning.
- **MCP Console:** intended for advanced diagnostics, not routine operations.

---

## License

No license file is included in this repository. Add one before distributing the project publicly if required.
