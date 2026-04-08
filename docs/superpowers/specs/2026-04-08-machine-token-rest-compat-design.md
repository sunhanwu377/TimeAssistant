# Machine Token Compatibility for Standard REST APIs Design

Date: 2026-04-08

## 1. Background and Goal

Current state:

- Standard business REST APIs under `/api/*` are protected by JWT (`jwt_required`) and used by the web frontend.
- MCP HTTP endpoint (`/mcp/http`) uses machine token auth + scope checks.
- Machine token lifecycle APIs (`/api/mcp/tokens`) exist and are JWT-protected for user self-service.

Goal:

- Make machine tokens compatible with standard REST APIs (for example `/api/tasks`), including a path toward broad `/api/*` coverage.
- Keep frontend behavior unchanged (still JWT).
- Keep historical machine tokens unchanged (no migration, no token format change).
- Provide a design for both:
  - Option 1: unified dual-stack auth at API layer (recommended)
  - Option 3: machine-token-to-short-JWT token exchange

Non-goals:

- No frontend UI changes.
- No schema changes to existing machine token storage model required by this design.

## 2. Constraints

- Backward compatibility for frontend and existing JWT routes is mandatory.
- Existing machine token issue/revoke/expiry/scope model must continue to work.
- Security posture cannot be weakened compared with current MCP machine token checks.
- Rollout must support staged enablement and rapid rollback.

## 3. Option 1 (Recommended): Unified Auth Decorator (JWT + Machine Token)

### 3.1 High-Level Design

Introduce a unified auth guard usable by `/api/*` routes:

- `auth_required(required_scopes=None, allow_user_jwt=True, allow_machine_token=True)`

Behavior:

1. Read `Authorization: Bearer <token>`.
2. Attempt JWT path first (to preserve frontend behavior and error expectations).
3. If JWT fails, attempt machine token lookup by hash.
4. If both fail, return 401 unauthorized.
5. If machine token path succeeds, enforce `required_scopes`.
6. Populate a unified request auth context.

### 3.2 Request Auth Context

Populate:

- `g.auth_context.auth_type`: `jwt` or `machine_token`
- `g.auth_context.user_id`
- `g.auth_context.token_id` (machine token only)
- `g.auth_context.scopes` (machine token scopes; JWT may use wildcard sentinel internally)

Compatibility:

- Continue setting `g.current_user` so existing business handlers remain stable.

### 3.3 Permission Model for `/api/*`

Define a centralized API scope map (endpoint-to-scopes), for machine token calls.

Examples:

- Read APIs -> `*.read`
- Data mutation -> `*.write`
- State transitions (complete/reopen/reorder/postpone) -> `*.manage`
- Deletion -> `*.delete`

JWT path:

- Continue current user-auth semantics (no frontend-visible change).

Machine token path:

- Strict scope requirement enforcement.

Secure default:

- Endpoints not yet mapped remain JWT-only.

### 3.4 Rollout Strategy

Phase 1 (high-value domain):

- `/api/tasks*`
- `/api/task_lists*`
- `/api/tags*`
- `/api/subtasks*`

Phase 2 (broader business APIs):

- preferences, notifications, weekly goals, task sources, etc.

Feature flag:

- `M2M_API_AUTH_ENABLED` (default off).

### 3.5 Error Semantics

Machine token path should align with MCP auth semantics while preserving API compatibility:

- Missing/invalid bearer -> 401 unauthorized
- Expired machine token -> 401 token_expired
- Scope missing -> 403 forbidden
- Business-level missing resources/ownership -> existing route semantics

JWT path should keep existing response style where needed for frontend compatibility.

### 3.6 Observability

Log and metrics fields:

- `request_id`
- `auth_type`
- `user_id`
- `token_id` (if machine token)
- `endpoint`
- `status_code`
- `latency_ms`

Add dashboards/counters for:

- machine-token API request volume
- 401/403 rates per endpoint
- error spikes after rollout

### 3.7 Security Notes

- Revoke should take effect immediately (next request fails due to status check).
- No extra bearer artifacts introduced.
- Scope boundaries remain explicit and auditable.

### 3.8 Testing Plan

- Unit tests: dual-path auth, expired token, revoked token, missing scope.
- Integration tests: same `/api/tasks` endpoint callable via JWT and machine token with expected outcomes.
- Regression tests: core frontend JWT flows unaffected.

## 4. Option 3: Token Exchange (Machine Token -> Short-Lived JWT)

### 4.1 High-Level Design

Introduce exchange capability:

- Client presents machine token to exchange endpoint.
- Server validates machine token and issues short-lived JWT (for `/api/*`).
- Subsequent API calls use exchanged JWT with current `jwt_required` routes.

Potential endpoint form:

- `POST /api/auth/token-exchange`

### 4.2 JWT Claims

Include:

- `sub` (user id)
- `act` = `machine_token`
- `token_id`
- `scopes`
- `exp` (short TTL, for example 5-15 minutes)
- optional `jti`

### 4.3 Authorization Model

Two required layers:

1. Exchange-time validation of machine token status/scope.
2. Route-time scope enforcement based on exchanged JWT claims.

Without route-time scope enforcement, privilege drift risk exists because legacy JWT guards do not encode machine-scope semantics.

### 4.4 Revocation and Risk Window

Primary caveat:

- After machine token revoke, previously exchanged JWT may remain valid until TTL expiry.

Mitigations:

- Very short TTL
- `jti` blacklist support (added complexity)
- token-introspection check on each request (partly defeats simplicity gains)

### 4.5 Error Semantics

- Exchange failure (invalid/expired/revoked machine token) -> 401
- Exchange scope mismatch -> 403
- Exchanged JWT expiry -> 401 (client re-exchange required)

### 4.6 Operational Considerations

- New exchange endpoint hardening and monitoring required.
- Additional bearer type lifecycle and incident handling complexity.
- Rollback is delayed by in-flight exchanged JWT validity window.

### 4.7 Testing Plan

- Exchange success/failure paths.
- Revoke then exchange fails.
- Existing exchanged JWT behavior during TTL window documented and verified.

## 5. Option Comparison

### 5.1 Compatibility

- Option 1: native compatibility on original `/api/*` paths; frontend unaffected.
- Option 3: also compatible on `/api/*`, but requires exchange flow client-side.

### 5.2 Security

- Option 1: immediate revoke effect; cleaner trust chain.
- Option 3: revoke delay window unless extra controls added.

### 5.3 Complexity

- Option 1: requires endpoint scope mapping work but cleaner long-term model.
- Option 3: adds exchange service and dual-token lifecycle complexity.

### 5.4 Operability

- Option 1: straightforward observability at route boundary.
- Option 3: extra exchange telemetry and incident surface.

## 6. Recommendation

Recommend Option 1 as primary implementation path.

Rationale:

- Preserves current frontend behavior naturally.
- Preserves historical machine tokens without migration.
- Supports strict, explicit scope control on standard REST endpoints.
- Ensures immediate revocation semantics and lower long-term operational risk.

Keep Option 3 documented as an alternative for scenarios requiring minimal route decorator migration, but not as default due to security/operational trade-offs.

## 7. Acceptance Criteria

- Machine token can access mapped `/api/*` endpoints when scopes are sufficient.
- Insufficient machine scopes return 403.
- Revoked/expired machine token returns 401 consistently.
- Existing JWT frontend flows remain unchanged.
- Rollout can be enabled/disabled via feature flag.
- Logs and metrics can distinguish `jwt` vs `machine_token` traffic.

## 8. Open Questions (To Resolve Before Implementation)

- Whether JWT-first then machine-token fallback should preserve exact historical JWT error payload in all edge cases.
- Final scope taxonomy for non-task domains (`notifications`, `weekly_goals`, `task_sources`, etc.).
- Whether service-to-service clients need endpoint-level allowlist beyond scope model.
