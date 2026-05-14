# Color poll — implementation plan

## Overview

Greenfield **Python + FastAPI** service for a simple color poll interview exercise. The browser UI is served from the same process as the API. There is **no database** and **no external store**; each instance keeps vote totals in an in-memory dictionary. Before returning a submit response, the **business layer** queries configured **peer** servers for their vote totals, merges them with local counts, and computes global percentages.

**Public API (only two endpoints for clients):**

| Method | Path | Purpose |
| ------ | ---- | ------- |
| `GET` | `/health` | Liveness check; always reports healthy |
| `POST` | `/submit` | Accept a color vote and return global percentage statistics |

The backend is split into an **API layer** (HTTP, validation, logging, response mapping) and a **business layer** (local counters, peer queries, merge, percentage math). The API layer never embeds business rules beyond input validation.

## Problem statement (interview)

See [requirements.md](requirements.md). Summary:

- User picks one of three predefined colors (e.g. Red, Green, Don't care).
- The choice is posted to the server.
- The response shows **percentage statistics** for each option (e.g. Red 20%, Green 60%, Don't care 20%), reflecting **all votes recorded on all poll servers** up to that time.
- Multiple load-balanced server instances may run; **no database** or other external server is allowed.
- Peer servers are listed in configuration, e.g. `server_ips = ['192.168.1.1', '192.168.1.2', '192.168.1.3']`.
- Correctness matters more than efficiency.
- A single instance must be able to run **standalone** when **no peers are configured** (`server_ips` empty).

## Requirements vs plan extras

[requirements.md](requirements.md) does not spell out every implementation choice below. Treat them as **acceptable plan extras** unless stakeholders object:

| Item | Required by requirements narrative? | Plan choice |
| ---- | ------------------------------------- | ----------- |
| `GET /health` | No | Include for operability and Phase 1 checks |
| `total_votes` in submit response | No | Include in JSON alongside `statistics` |
| UI field for which host receives `POST /submit` | No | Include for multi-instance manual demos (not a request body field) |
| `GET /internal/vote-totals` | No (client surface) | **Peer-only** route for server-to-server aggregation; not a third **client** endpoint |
| API logging of full submit payload | No | Log `chosen_color` at INFO in the API layer |
| HTTP `422` on validation errors | No | Use for missing/invalid color |
| HTTP `500` when a configured peer is unreachable | No | Strict failure; no partial statistics |

Clients and reviewers should still describe the product as **two public endpoints** (`/health`, `/submit`). Internal vote-totals is implementation detail for aggregation.

## Agreed design decisions

| Topic | Decision |
| ----- | -------- |
| Stack | Python + FastAPI |
| Public endpoints | `GET /health`, `POST /submit` only |
| `POST /submit` input | **Color only** — one field (`chosen_color`); **no IP address** in the request body |
| Peer configuration | Other poll instances in [app/config.py](app/config.py) as `server_ips` (see semantics below) |
| Vote / statistics logic | Business layer **queries peers** for vote totals before computing the response |
| `total_votes` | **Included** in the submit response (plan extra) |
| Vote storage (local) | `dict[str, int]` — key = color, value = counter |
| Standalone mode | Empty `server_ips`: skip peer calls; use **local counts only**; return `200` |
| Unreachable peers | Any configured peer that cannot be reached: **`POST /submit` returns HTTP `500`** (no partial merge) |
| API logging | API layer logs **all** `/submit` payload values |
| UI layout | Upper half: results; lower half: color dropdown, server host field (submit **target** only), Submit |
| UI color labels | **Exact** strings `Red`, `Green`, `Don't care` — identical to API validation (avoid `422`) |

## Peer list semantics (`server_ips`)

**Convention:** `server_ips` lists **all other poll instances only** — addresses of peer servers this instance should query. **Do not** include this instance’s own address in `server_ips`.

**Query rule:** On submit, fetch vote totals from **every** entry in `server_ips`. **Never** HTTP-query self. Merge **local** `counts` (after incrementing for the current vote) with each peer’s returned dict. That avoids double-counting if an operator mistakenly lists self in `server_ips` (self is still not queried; misconfiguration may mean one instance’s votes are missing from that peer’s merge path).

**Standalone:** `server_ips = []` — no peer HTTP calls; statistics from local `counts` only.

Document this convention in [app/config.py](app/config.py) comments and verify in Phase 3 and Phase 5.

## Peer URL construction

One fixed rule for Phase 3 and config:

- **Scheme:** `http`
- **Path:** `/internal/vote-totals`
- **Config entry shape:** each `server_ips` element is `host:port` (e.g. `127.0.0.1:8002`, `192.168.1.2:8000`).
- **Built URL:** `http://{host}:{port}/internal/vote-totals` — i.e. `http://` + entry + `/internal/vote-totals` when the entry already contains `host:port`.

**Environment (this process):** `HOST` and `PORT` for binding uvicorn (default `0.0.0.0` / `8000`). Peer entries carry their own ports; there is no separate default peer port env var unless an entry omits `:port` (out of scope — require `host:port` in config for the exercise).

## Architecture

```mermaid
flowchart TB
  subgraph browser [Browser]
  UI[Poll UI]
  end
  subgraph apiLayer [API layer]
  Health[GET /health]
  Submit[POST /submit]
  end
  subgraph business [Business layer]
  LocalCounts["local counts dict"]
  PeerQuery[Query peer vote totals]
  Merge[Merge counts]
  Percentages[Compute percentages]
  end
  subgraph peers [Other instances in server_ips]
  P1[Peer 1]
  P2[Peer 2]
  end
  UI --> Health
  UI --> Submit
  Submit -->|"validate and log color"| LocalCounts
  LocalCounts --> PeerQuery
  PeerQuery -->|"GET vote-totals per peer"| P1
  PeerQuery -->|"GET vote-totals per peer"| P2
  PeerQuery --> Merge
  LocalCounts --> Merge
  Merge --> Percentages
  Percentages --> Submit
  Submit -->|"JSON statistics and total_votes"| UI
```

```mermaid
sequenceDiagram
  participant Client
  participant ApiLayer
  participant Business
  participant Peers
  Client->>ApiLayer: POST /submit chosen_color
  ApiLayer->>ApiLayer: validate and log payload
  ApiLayer->>Business: submit_vote chosen_color
  Business->>Business: increment local counts
  Business->>Peers: GET internal vote-totals per server_ips entry
  Peers-->>Business: per-peer counts dict
  Business->>Business: merge local and peer counts
  Business->>Business: compute percentages and total_votes
  Business-->>ApiLayer: statistics and total_votes
  ApiLayer-->>Client: 200 JSON response
```

### Global statistics without a database

Each instance increments **only** votes that arrive at that instance. Before returning from `POST /submit`, the handling instance increments local `counts`, then requests raw totals from **each other instance** in `server_ips`, merges with local counts, and computes percentages and `total_votes`. No vote replication on write when reads aggregate all peers.

### Standalone operation

- **`server_ips` empty:** skip peer HTTP calls; percentages and `total_votes` from local `counts` only; HTTP `200`.

### Unreachable peers and failed submits

[requirements.md](requirements.md) does not define peer-down behavior. **Plan choice:** strict **`500`** on `POST /submit` with **no** partial statistics if any configured peer is unreachable (connection error, timeout, or non-success HTTP status).

- Log failing peer address and error (ERROR or WARNING).
- **Local increment may already have run** on the handling instance before peer failure; **no rollback** in scope.
- **Retries / duplicate submits:** a client retry after `500` or a repeated submit **counts another vote** unless idempotency is added later (**out of scope**). Call this out in review and Phase 5 demos.

### Consistency and races

Concurrent submits on one instance and slightly stale peer totals during merge are **acceptable** for this exercise (“efficiency not important”, no distributed transactions). Reviewers should **not** expect linearizable or strongly consistent global totals across instances.

### Peer vote totals (server-to-server)

Clients use only `/health` and `/submit`. Peers expose **raw** `{color: count}` via **`GET /internal/vote-totals`** (local counts only, **no** peer fan-out on that route). Not part of the two public client endpoints.

## Non-functional alignment

| Concern | Alignment |
| ------- | --------- |
| **Correctness** | Merge runs **after** local increment so the current vote is included on the handling instance. Cross-instance totals require **every** `server_ips` peer to be reachable when the list is non-empty. |
| **Scalability (logical)** | More instances and more peers per submit; no shared persistence. |
| **Operability** | Health and logging support demos; not mandated by [requirements.md](requirements.md). |
| **Exercise delivery** | Serving the UI plus correct aggregated response can be shown via **manual Phase 5** verification; automated tests, Docker, and production load balancer config remain out of scope. |

## Known limitations

- **Process restart** wipes in-memory votes on that instance.
- **Duplicate submits** (retries, double-clicks, repeated POSTs) each increment counters; no deduplication.
- **Peer failure** after local increment can leave cluster totals inconsistent until operators recover or accept missing peer data (submit still returns `500` when peers are required).

## HTTP contract

### `GET /health`

- **Success:** HTTP `200`.
- **Body:** JSON with a boolean health flag always **`true`**, e.g. `{"healthy": true}`.
- **Behavior:** API layer only; no business-layer call.

### `POST /submit`

**Input (one parameter):**

| Field | Type | Rules |
| ----- | ---- | ----- |
| `chosen_color` | string | Required; exactly one of `Red`, `Green`, `Don't care` |

Accept **JSON** (`application/json`) as the primary format. Optionally accept `application/x-www-form-urlencoded` for a simple HTML form.

**Success:** HTTP `200`.

**Body example:**

```json
{
  "statistics": {
    "Red": 20,
    "Green": 60,
    "Don't care": 20
  },
  "total_votes": 5
}
```

**Percentage rules:**

- Integer percentages per allowed color.
- When merged `total_votes` is **zero**, return `0` for every color and `total_votes: 0`.
- When `total_votes` &gt; 0, percentages sum to **100** (largest-remainder adjustment if needed).

**Validation errors:** HTTP `422` for missing or invalid color.

**Peer unreachable:** HTTP `500` on `POST /submit`; generic error body; no merged statistics.

**Other unexpected errors:** HTTP `500`; details in server logs.

## Layer responsibilities

### API layer

Files: [app/api/routes.py](app/api/routes.py), [app/api/schemas.py](app/api/schemas.py).

- Routes: public `GET /health`, `POST /submit`; peer-only `GET /internal/vote-totals` (local counts only).
- Extract and validate `chosen_color` on `/submit`.
- **Log** method, path, and full submit payload (`chosen_color`) at `INFO`.
- Call `submit_vote(chosen_color)`; on success map to `SubmitResponse` with `statistics` and `total_votes`.
- On peer unreachable or other business failure, map to HTTP **`500`**.
- Do **not** store counters, query peers, or compute percentages here.

### Business layer

Files: [app/business/votes.py](app/business/votes.py), [app/business/peers.py](app/business/peers.py).

- Maintain local `counts: dict[str, int]` for all allowed colors at `0`.
- `submit_vote(chosen_color: str)`: increment local counter; fetch totals from each `server_ips` entry via peer helper; merge; compute percentages and `total_votes`; return plain structure for the API layer.
- `get_local_counts() -> dict[str, int]`: for peer-only route (no peer fan-out).
- Peer helper: build `http://{host:port}/internal/vote-totals` per entry; short timeout; any failure propagates as **`500`** at API layer; empty `server_ips` skips peer calls.
- No FastAPI types or HTTP payload logging in business code.

**Shared state:** one in-memory store per process (singleton or FastAPI dependency).

## Target repository layout

```text
ColorApp/
  plan.md
  requirements.md
  requirements.txt
  app/
    __init__.py
    main.py
    config.py
    api/
      __init__.py
      routes.py
      schemas.py
    business/
      __init__.py
      votes.py
      peers.py
  static/
    index.html
    styles.css
    app.js
```

## Dependencies

[requirements.txt](requirements.txt):

- `fastapi`
- `uvicorn[standard]`
- `pydantic`
- `httpx` (peer HTTP calls from the business layer)

## Implementation phases

Complete verification for a phase before starting the next.

### Phase 1 — Backend API layer

**Goal:** Public endpoints with validation, logging, and HTTP mapping; business logic may be stubbed.

1. **Scaffold** — `app` package, [requirements.txt](requirements.txt), [app/config.py](app/config.py) with `ALLOWED_COLORS`, `server_ips` (document **other instances only**, never self), `HOST` / `PORT`.
2. **Schemas** — `HealthResponse`, `SubmitRequest` (`chosen_color` only), `SubmitResponse` (`statistics`, `total_votes`).
3. **Routes** — `GET /health`; `POST /submit` (log color, validate, call business stub); peer-only `GET /internal/vote-totals` returning stub local counts.
4. **Business stub** — fixed or empty `statistics` / `total_votes` for contract testing.
5. **Verification** — `/health` always true; valid submit returns `statistics` and `total_votes`; invalid color → `422`; logs show submit color.

### Phase 2 — Business layer (local votes)

**Goal:** Real local counting without peer calls yet.

1. Initialize `counts` for all allowed colors.
2. Implement local increment in `submit_vote`; when `server_ips` is empty, compute percentages from local totals only.
3. Wire `GET /internal/vote-totals` to `get_local_counts()`.
4. **Verification** — repeated submits on one process update local percentages and `total_votes`.

### Phase 3 — Peer query and merge

**Goal:** Global statistics before each submit response.

1. Implement [app/business/peers.py](app/business/peers.py): `GET http://{host:port}/internal/vote-totals` for each `server_ips` entry; parse `{color: count}`; **do not** query self.
2. Merge peer dicts with local `counts`; compute `statistics` and `total_votes` from merged totals.
3. Empty `server_ips` → local only, `200`. Non-empty `server_ips`: any unreachable peer → `500` on submit (no partial merge).
4. **Verification** — multiple instances; each instance’s `server_ips` lists **the other instances only**; votes across instances yield consistent global percentages when all peers are up; stopping one peer yields `500`; document retry duplicate-vote risk if demoing failures.

### Phase 4 — Static UI

**Goal:** Simple two-panel page aligned with the API.

1. Upper panel: `statistics` and optionally `total_votes` from the last submit response.
2. Lower panel: color `<select>` with options **exactly** `Red`, `Green`, `Don't care`; server host field (submit target, not JSON body); Submit button.
3. `POST` body: `{ "chosen_color": "..." }` only.
4. Mount static files at `/`; optional `GET /health` on the chosen host.
5. **Verification** — UI updates from submit response; dropdown labels match API validation.

### Phase 5 — Multi-instance local demo

1. Run several uvicorn processes on different ports; on each instance, set `server_ips` to **every other instance** (`host:port`), **not** including self.
2. Submit through the UI to different target hosts; confirm merged global percentages and `total_votes` when all peers are healthy.
3. Empty `server_ips` on one process — standalone `200` from local counts only.
4. Manual verification satisfies [requirements.md](requirements.md) for serving UI and aggregated response; no automated test suite required.

## Configuration reference

```python
# app/config.py (illustrative)
ALLOWED_COLORS = ["Red", "Green", "Don't care"]

# Other poll instances only (host:port). Do not list this instance. Empty = standalone.
server_ips = [
    "192.168.1.2:8000",
    "192.168.1.3:8000",
]

# HOST / PORT — bind address for this process (uvicorn)
```

Peer request URL for each entry: `http://{entry}/internal/vote-totals`.

## Out of scope (unless requirements change)

- Database, Redis, or external coordination
- Vote replication / write fan-out to peers
- `ip_address` in `POST /submit` body
- Authentication, persistence across restarts, **idempotency** for retried submits
- Docker, production load balancer configuration, automated tests

## Local run (after implementation)

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

Repeat on additional ports for Phase 5; configure each instance’s `server_ips` with **other** instances only. Open the app, pick a color and target host, submit, and read merged results in the upper panel.
