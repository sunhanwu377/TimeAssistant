# MCP Token User Self-Service Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add user-scoped MCP token management (create/list/revoke) and expose it in Settings -> Account with one-time plaintext token display.

**Architecture:** Keep the existing Flask + Vue monolith and add a JWT-protected token-management API under `/api/mcp/tokens`. Reuse `MachineToken` model for persistence, return masked token records for list/revoke, and keep plaintext token in create response only. Extend the existing Settings account panel to manage tokens using current request/message patterns.

**Tech Stack:** Flask, Flask-SQLAlchemy, pytest, Vue 3 (SFC), existing SettingsPage component.

---

### Task 1: Backend Token Management API

**Files:**
- Create: `app/api/mcp_tokens.py`
- Modify: `app/__init__.py`
- Test: `tests/test_mcp_tokens.py`

- [ ] **Step 1: Write the failing tests for list/create/revoke and ownership checks**

```python
def test_list_mcp_tokens_returns_only_current_user_tokens(client, auth_headers, app, user):
    ...

def test_create_mcp_token_returns_plaintext_once(client, auth_headers):
    ...

def test_revoke_mcp_token_requires_ownership(client, auth_headers, app):
    ...
```

- [ ] **Step 2: Run tests to verify RED**

Run: `PYTHONPATH=. pytest tests/test_mcp_tokens.py -q`
Expected: FAIL (missing endpoint/logic)

- [ ] **Step 3: Implement minimal API and blueprint registration**

```python
@mcp_tokens_bp.route("/mcp/tokens", methods=["GET"])
@jwt_required
def list_mcp_tokens():
    ...

@mcp_tokens_bp.route("/mcp/tokens", methods=["POST"])
@jwt_required
def create_mcp_token():
    ...

@mcp_tokens_bp.route("/mcp/tokens/<int:token_id>/revoke", methods=["POST"])
@jwt_required
def revoke_mcp_token(token_id):
    ...
```

- [ ] **Step 4: Run tests to verify GREEN**

Run: `PYTHONPATH=. pytest tests/test_mcp_tokens.py -q`
Expected: PASS

- [ ] **Step 5: Commit backend API**

```bash
git add app/api/mcp_tokens.py app/__init__.py tests/test_mcp_tokens.py
git commit -m "feat: add user-scoped MCP token management API"
```

### Task 2: MCP Auth Regression for Revoked Tokens

**Files:**
- Modify: `tests/test_mcp_http.py`
- Modify: `app/mcp/auth/token.py` (only if needed for strictness)

- [ ] **Step 1: Write failing revoke regression test in MCP HTTP flow**

```python
def test_revoked_machine_token_cannot_access_mcp_tools(...):
    ...
```

- [ ] **Step 2: Run targeted test to verify RED**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py::test_revoked_machine_token_cannot_access_mcp_tools -q`
Expected: FAIL

- [ ] **Step 3: Implement minimal auth behavior fix (if test exposes gap)**

```python
if token is None or token.status != "active":
    raise McpError("unauthorized", "Invalid machine token", 401)
```

- [ ] **Step 4: Run MCP HTTP suite to verify GREEN**

Run: `PYTHONPATH=. pytest tests/test_mcp_http.py -q`
Expected: PASS

- [ ] **Step 5: Commit MCP auth regression coverage**

```bash
git add tests/test_mcp_http.py app/mcp/auth/token.py
git commit -m "test: cover revoked MCP token authentication behavior"
```

### Task 3: Settings Account UI for Token Management

**Files:**
- Modify: `frontend/src/components/SettingsPage.vue`

- [ ] **Step 1: Add reactive state and API methods for token list/create/revoke**

```javascript
const mcpTokenForm = reactive({ name: '', scopes: [...ALL_MCP_SCOPES] })
const mcpTokens = ref([])
const createdMcpTokenPlaintext = ref('')

async function loadMcpTokens() { ... }
async function createMcpToken() { ... }
async function revokeMcpToken(id) { ... }
```

- [ ] **Step 2: Add account panel UI block with one-time token display and scope checkboxes**

```html
<section class="settings-subsection">
  <!-- create form + one-time plaintext alert + token list -->
</section>
```

- [ ] **Step 3: Hook token loading into existing settings hydration flow**

```javascript
await Promise.all([
  ...,
  loadMcpTokens(),
])
```

- [ ] **Step 4: Build frontend to verify no compile errors**

Run: `npm run build`
Workdir: `frontend`
Expected: PASS

- [ ] **Step 5: Commit frontend token management UI**

```bash
git add frontend/src/components/SettingsPage.vue
git commit -m "feat: add MCP token management in account settings"
```

### Task 4: Docs and Final Verification

**Files:**
- Modify: `docs/mcp-usage-http.md`

- [ ] **Step 1: Add token acquisition and revoke workflow docs**

```markdown
## Token 管理
- 在设置页账号设置创建/吊销
- 明文仅创建时显示一次
```

- [ ] **Step 2: Run focused backend verification suite**

Run: `PYTHONPATH=. pytest tests/test_mcp_tokens.py tests/test_mcp_http.py -q`
Expected: PASS

- [ ] **Step 3: Run representative regression checks**

Run: `PYTHONPATH=. pytest tests/test_auth.py::test_login_success tests/test_tasks.py::test_create_task -q`
Expected: PASS

- [ ] **Step 4: Commit docs and verification updates**

```bash
git add docs/mcp-usage-http.md
git commit -m "docs: document MCP token self-service workflow"
```
