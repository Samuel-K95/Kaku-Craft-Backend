# Kaku Craft — Multi-Persona E2E Report

**Date:** 2026-12-11  
**Scope:** Backend API journeys for anonymous, customer, expert, admin, and system_admin  
**Primary suite:** `test_e2e_personas_report.py`  
**Supporting suites:** `test_e2e_platform.py`, `orders/tests.py`, `notifications/tests.py`, `users/tests.py`, `products/tests.py`  
**Machine-readable steps:** [`e2e_persona_report.json`](e2e_persona_report.json)

---

## Executive verdict

| Suite | Result |
|-------|--------|
| Persona matrix (`test_e2e_all_personas_full_matrix`) | **90/90 steps PASS (100%)** |
| Platform E2E (`test_e2e_platform.py`) | **3/3 PASS** |
| Orders unit/integration | **11/11 PASS** |
| Notifications | **PASS** (suite green) |
| Users | **PASS** (suite green) |
| Products | **PASS** (suite green) |

**No failing assertions in the persona matrix.** All covered customer / expert / admin / system_admin / anonymous scenarios behaved as designed.

---

## Persona matrix — step counts

| Persona | Steps | Failed |
|---------|------:|-------:|
| Anonymous | 13 | 0 |
| Customer | 42 | 0 |
| Expert | 11 | 0 |
| Admin | 21 | 0 |
| System admin | 3 | 0 |
| **Total** | **90** | **0** |

---

## Anonymous visitor

| Scenario | Step | HTTP | Result |
|----------|------|-----:|--------|
| public_catalog | list_products | 200 | PASS |
| public_catalog | product_detail_mto | 200 | PASS — `stock_quantity: 0` |
| public_catalog | list_categories | 200 | PASS |
| auth_gates | cart_requires_auth | 401 | PASS |
| auth_gates | orders_require_auth | 401 | PASS |
| auth_gates | expert_jobs_require_auth | 401 | PASS |
| cms | content_list | 200 | PASS |
| cms | assistant_ask | 200 | PASS |
| cms | assistant_has_answer | — | PASS |
| auth | signup | 201 | PASS |
| auth | signin_returns_jwt | 200 | PASS — access+refresh present (Django API) |
| auth | signin_has_tokens | — | PASS |
| auth | token_refresh | 200 | PASS |

**Findings:** Public catalog and CMS work unauthenticated. Protected commerce/expert routes correctly return **401**. Signup/signin/refresh JWT endpoints work at the Django layer (Next BFF cookie wrapping is frontend-only and not exercised by APIClient).

---

## Customer

### Profile & bag
| Step | HTTP | Result |
|------|-----:|--------|
| get_profile | 200 | PASS |
| profile_email | — | PASS |
| edit_profile (multipart) | 200 | PASS — JSON rejected by design (parsers) |
| wishlist MTO | 201 | PASS |
| cart add in-stock qty 2 | 201 | PASS |
| cart add MTO | 201 | PASS |
| cart detail / count 3 | 200 | PASS |
| cart update qty | 200 | PASS |
| discount validate PERSONA10 | 200 | PASS |

### Checkout & deposit
| Step | HTTP | Result |
|------|-----:|--------|
| create_order | 201 | PASS — `pending_payment` |
| stock_reserved_at_checkout | — | PASS — inventory decremented at create |
| stock_required on in-stock line | — | PASS — `stock_taken=1` |
| MTO not stock-taken | — | PASS |
| cart cleared after order | — | PASS |
| deposit below 50% floor | 400 | PASS |
| upload deposit proof | 201 | PASS — `customer_note` contains Telebirr |
| second pending while submitted | 201 | PASS — allowed via pending-coverage shortfall math |
| order after deposit approve | 200 | PASS — `has_minimum_deposit` |
| upload remaining / completed | 201→200 | PASS — order **completed** |
| create review | 201 | PASS |

### Other customer paths
| Step | HTTP | Result |
|------|-----:|--------|
| start messaging thread | 201 | PASS |
| blocked from analytics | 403 | PASS |
| blocked from expert jobs | 403 | PASS |
| notifications list | 200 | PASS |
| telegram link | 200 | PASS |
| cancel lane: create + stock restore | 201 / restored | PASS |
| unpaid order for assign-before-deposit | 201 | PASS |
| custom create / confirm / deposit / balance | 201/200 | PASS |
| change_password same value | 200 | PASS (accepted by current validators) |

**Findings:** Stock reservation at checkout works (in-stock vs MTO). Deposit floor enforcement works. Role gates keep customers out of admin/expert surfaces. Custom commission full cycle works after quote confirm.

---

## Expert

| Scenario | Step | HTTP | Result |
|----------|------|-----:|--------|
| desk_permissions | other_expert_cannot_start | 403 | PASS |
| desk | list_jobs | 200 | PASS |
| desk | sees_assigned_job | — | PASS |
| desk | start_job | 200 | PASS — `production_status=in_progress` |
| desk | update_days_preserves_start | 200 | PASS — clock unchanged |
| desk | complete_job | 200 | PASS — status `delivered` |
| assign_before_deposit | cannot_start_unpaid | 400 | PASS |
| auth_gates | expert_blocked_from_analytics | 403 | PASS |

**Findings:** Assignment ownership is enforced. Deposit gate blocks start. Day override does not reset `expert_started_at`. Complete marks delivered and clears queue fields (validated via payload). Experts cannot access admin analytics.

---

## Admin

| Scenario | Step | HTTP | Result |
|----------|------|-----:|--------|
| payment_review | reject_proof | 200 | PASS |
| payment_review | approve_deposit | 200 | PASS |
| admin_ops | list_users / list_experts | 200 | PASS |
| admin_ops | analytics_monthly | 200 | PASS |
| messaging | admin_reply | 201 | PASS |
| assign_queue | assign_expert | 200 | PASS — queue position 1 |
| assign_queue | experts_workload | 200 | PASS |
| remaining_pay | approve_balance | 200 | PASS |
| reviews | approve_review | 200 | PASS |
| cancel_restores_stock | cancel_order | 200 | PASS |
| assign_before_deposit | assign without queue entry | 200 | PASS |
| custom_order | reject then approve quote | 200 | PASS |
| custom_order | deposit → in_progress | 200 | PASS |
| custom_order | complete without full pay | 400 | PASS |
| custom_order | custom_completed | 200 | PASS |
| discount_guards | 100% requires max_uses | — | PASS (serializer invalid) |

**Findings:** Proof reject/approve, user management, analytics, queue assign, cancel→inventory restore, and custom-order guards all green. 100% discount codes are blocked without `max_uses`.

---

## System admin

| Scenario | Step | HTTP | Result |
|----------|------|-----:|--------|
| impersonation | cannot_impersonate_admin | 403 | PASS |
| impersonation | impersonate_customer | 200 | PASS |
| impersonation | impersonate_returns_tokens | — | PASS (Django JWT response) |

**Findings:** Admin-role impersonation is blocked; customer impersonation succeeds at the API. (Frontend cookie stash for impersonation is separate from this APIClient test.)

---

## Supporting platform E2E (prior suite)

All **3** journeys in `test_e2e_platform.py` passed:

1. Auth → catalog → cart → discount → checkout → messaging → deposit approve → assign → expert start/update/complete → remaining pay → review → CMS/analytics  
2. Custom order quote → confirm → deposit → production → balance → complete  
3. Assign before deposit → expert blocked → pay → queue unlock → start  

Orders suite: **11 passed** including FIFO queue, ETA, cancel stock restore, deposit gates.

---

## Notable behaviors observed (not failures)

1. **Profile edit** requires `multipart` (not JSON) — expected given `MultiPartParser` / image upload support.  
2. **Second deposit proof** while a covering pending exists can return **201** (shortfall floor is 0) — by design after pending-aware deposit validation.  
3. **Django signin still returns JWT in JSON** — correct for API; the Next BFF login route strips tokens for the browser. APIClient tests hit Django directly.  
4. **Test DB teardown warning** (`test_postgres` still in use) is environmental on Windows/Postgres, not a product bug.  
5. **Frontend cookie BFF** (login via `/api/auth/login`, `/api/backend` proxy) is **not** covered by these Django E2Es; it was typechecked separately earlier.

---

## Gaps intentionally outside this API E2E

| Area | Why |
|------|-----|
| Next.js cookie BFF browser flow | Needs Playwright/Cypress against the frontend |
| WebSocket live messaging | Channels + ticket handshake; REST messaging covered |
| Real Telebirr/CBE settlement | Manual proof trust by design |
| Concurrent double-tab checkout race | Locking exists; not load-tested here |
| Size picker in cart UI | Variants pool synced at stock layer; cart is product-level |

---

## Raw artifacts

- Step JSON: `Backend/e2e_persona_report.json` (90 steps with payloads)  
- Persona pytest console: `Backend/e2e_pytest_console.txt`  
- Supporting suites console: `Backend/e2e_supporting_console.txt`

---

## Bottom line

Across **anonymous, customer, expert, admin, and system_admin**, the backend E2E matrix is **100% green (90/90)**. Core money/inventory/queue/custom/commission/review/messaging/auth-gate paths all behaved correctly under the current production-hardening rules (stock reserve at checkout, deposit floor, cancel restore, expert ownership, impersonation limits, discount caps).
