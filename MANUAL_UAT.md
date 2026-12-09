# Kaku Craft — Manual User Test Plan

**Goal:** Prove the real browser path works (cookie BFF, UI, role gates)—not just Django APIClient.

**How to use:** Mark each step **Pass / Fail / Blocked** and add a one-line note when something fails.

| Field | Value |
|-------|--------|
| Tester | |
| Date | |
| Environment (local / staging) | |
| Frontend URL | |
| Backend URL | |
| Build / commit | |

---

## Prep

1. Backend + frontend running.
2. Seed accounts: `python manage.py seed_users` (from `Backend/`).
3. Use **3 browsers / profiles** (or private windows) so sessions don’t collide:
   - A: customer
   - B: expert
   - C: admin / system admin
4. Have 1–2 small PNG screenshots ready (payment “proof”).
5. Catalog ready: ≥1 in-stock product, ≥1 MTO (`stock 0`), optional size variants.

### Seed logins

| Role | Email | Password |
|------|--------|----------|
| Customer | `customer@kakucraft.com` | `KakuCustomer2024!` |
| Expert | `expert@kakucraft.com` | `KakuExpert2024!` |
| Admin | `admin@kakucraft.com` | `KakuAdmin2024!` |
| Super admin | `superadmin@kakucraft.com` | `KakuSuperAdmin2024!` |
| System admin | `system@kakucraft.com` | `KakuSystem2024!` |

---

## Suggested order (≈ 60–90 min)

1. Smoke + anonymous (10m)
2. Customer bag → checkout → deposit (20m)
3. Admin proof approve + assign (10m)
4. Expert start → complete (10m)
5. Remaining pay → review → messaging (10m)
6. Custom order full loop (15m)
7. Cancel/stock + discounts + CMS (10m)
8. Impersonation (5m)

---

## 0. Smoke (5 min)

| # | Step | Result | Notes |
|---|------|--------|-------|
| 0.1 | Home, About, Contact, Shop load | ☐ Pass ☐ Fail ☐ Blocked | |
| 0.2 | Unauthenticated: cart/checkout/account redirect or prompt sign-in | ☐ Pass ☐ Fail ☐ Blocked | |
| 0.3 | FAQ / assistant ask returns a sensible answer | ☐ Pass ☐ Fail ☐ Blocked | |
| 0.4 | After login: DevTools → Application → **no** JWT in `localStorage` (httpOnly cookies only) | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 1. Anonymous

| # | Step | Result | Notes |
|---|------|--------|-------|
| 1.1 | Browse shop + product detail (in-stock + MTO) | ☐ Pass ☐ Fail ☐ Blocked | |
| 1.2 | Add-to-cart without login → blocked / redirected | ☐ Pass ☐ Fail ☐ Blocked | |
| 1.3 | Register new customer → lands signed in | ☐ Pass ☐ Fail ☐ Blocked | |
| 1.4 | Sign out → protected routes locked again | ☐ Pass ☐ Fail ☐ Blocked | |
| 1.5 | Sign in with seed customer → session sticky on refresh | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 2. Customer — profile & bag

| # | Step | Result | Notes |
|---|------|--------|-------|
| 2.1 | `/account`: see profile; edit name (+ optional avatar) | ☐ Pass ☐ Fail ☐ Blocked | |
| 2.2 | Change password → sign out → sign in with new password → restore seed password after | ☐ Pass ☐ Fail ☐ Blocked | |
| 2.3 | Wishlist add/remove on a product | ☐ Pass ☐ Fail ☐ Blocked | |
| 2.4 | Cart: add in-stock qty 2 + one MTO; change qty; remove one line | ☐ Pass ☐ Fail ☐ Blocked | |
| 2.5 | Apply a valid discount code at checkout (or validate UI if separate) | ☐ Pass ☐ Fail ☐ Blocked | |
| 2.6 | Invalid discount → clear error | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 3. Customer — checkout & payment (money path)

### Happy path

| # | Step | Result | Notes |
|---|------|--------|-------|
| 3.1 | Checkout with mixed cart → order `pending_payment` | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.2 | In-stock line stock dropped at order create; MTO not taken from finite stock | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.3 | Cart empty after place order | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.4 | Upload deposit **&lt; 50%** → rejected | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.5 | Upload deposit **≥ 50%** with note (e.g. Telebirr) → submitted | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.6 | After admin deposit approve: order shows deposit met / in-progress path | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.7 | Upload remaining balance → after admin approve, order completes | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.8 | Leave a review on a purchased product | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.9 | Notifications list updates for order events | ☐ Pass ☐ Fail ☐ Blocked | |

### Cancel / inventory

| # | Step | Result | Notes |
|---|------|--------|-------|
| 3.10 | New order → admin cancels before completion → product stock restored | ☐ Pass ☐ Fail ☐ Blocked | |

### Custom commission

| # | Step | Result | Notes |
|---|------|--------|-------|
| 3.11 | Submit custom order (image + description) | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.12 | After admin quote: confirm quote → awaiting payment | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.13 | Deposit proof → admin approve → in progress | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.14 | Balance proof → admin complete only when fully paid | ☐ Pass ☐ Fail ☐ Blocked | |

### Messaging

| # | Step | Result | Notes |
|---|------|--------|-------|
| 3.15 | Open / start conversation from contact or account | ☐ Pass ☐ Fail ☐ Blocked | |
| 3.16 | Send message; see admin reply after admin inbox step | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 4. Expert desk (`/expert`)

**Prereq:** Admin assigned a **paid** (deposit-approved) job to `expert@kakucraft.com`.

| # | Step | Result | Notes |
|---|------|--------|-------|
| 4.1 | Expert sees only own jobs | ☐ Pass ☐ Fail ☐ Blocked | |
| 4.2 | Cannot open `/admin` (redirect / 403) | ☐ Pass ☐ Fail ☐ Blocked | |
| 4.3 | **Start** job → production in progress | ☐ Pass ☐ Fail ☐ Blocked | |
| 4.4 | Change production days → start clock unchanged | ☐ Pass ☐ Fail ☐ Blocked | |
| 4.5 | **Complete** → delivered / leaves queue | ☐ Pass ☐ Fail ☐ Blocked | |
| 4.6 | Admin assigns unpaid order → expert **Start** fails with clear message | ☐ Pass ☐ Fail ☐ Blocked | |
| 4.7 | After deposit approved → Start works | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 5. Admin (`/admin/…`)

Use admin or super_admin.

| # | Area | Step | Result | Notes |
|---|------|------|--------|-------|
| 5.1 | Overview | Analytics range weekly/monthly loads | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.2 | Products | Create / edit / stock / MTO-ish zero stock | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.3 | Orders | Reject a bad proof | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.4 | Orders | Approve deposit | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.5 | Orders | Approve balance | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.6 | Orders | Cancel restores stock | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.7 | Orders | Assign expert; workload list looks sane | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.8 | Custom orders | Reject one | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.9 | Custom orders | Approve + quote another | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.10 | Custom orders | Block complete if unpaid | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.11 | Custom orders | Complete when paid | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.12 | Reviews | Approve / flag | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.13 | Users | List; role edit within privilege; cannot escalate yourself wrongly | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.14 | Discounts | Create % and fixed | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.15 | Discounts | **100% without max_uses** blocked | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.16 | Discounts | Validate / preview works | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.17 | Content | Publish hero/FAQ; public site reflects it | ☐ Pass ☐ Fail ☐ Blocked | |
| 5.18 | Inbox | Reply to customer thread | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 6. System admin — impersonation

| # | Step | Result | Notes |
|---|------|--------|-------|
| 6.1 | Sign in as `system@kakucraft.com` | ☐ Pass ☐ Fail ☐ Blocked | |
| 6.2 | Impersonate **customer** → UI acts as customer | ☐ Pass ☐ Fail ☐ Blocked | |
| 6.3 | Stop impersonation → returns to system admin | ☐ Pass ☐ Fail ☐ Blocked | |
| 6.4 | Impersonate **admin / expert / system** → blocked | ☐ Pass ☐ Fail ☐ Blocked | |
| 6.5 | Cookies swap cleanly (no leftover customer session after stop) | ☐ Pass ☐ Fail ☐ Blocked | |

---

## 7. Cross-cutting / browser regression

These are the ones automated API tests don’t fully cover in the browser.

| # | Step | Result | Notes |
|---|------|--------|-------|
| 7.1 | Hard refresh mid-session stays logged in (cookie BFF) | ☐ Pass ☐ Fail ☐ Blocked | |
| 7.2 | Idle ~access-token lifetime, then click a protected action → still works | ☐ Pass ☐ Fail ☐ Blocked | |
| 7.3 | Mobile nav: shop, cart, account, admin/expert links | ☐ Pass ☐ Fail ☐ Blocked | |
| 7.4 | Two tabs: cart updates don’t corrupt checkout | ☐ Pass ☐ Fail ☐ Blocked | |
| 7.5 | Signed-out API calls via UI don’t dump raw JWT errors | ☐ Pass ☐ Fail ☐ Blocked | |

---

## Pass bar (release-ready)

Treat as release-ready only if all of the following hold:

- [ ] Cookie auth holds (no localStorage JWT)
- [ ] 50% deposit + stock reserve/restore behave in UI
- [ ] Expert cannot start unpaid work
- [ ] Custom order cannot complete unpaid
- [ ] Impersonation cannot hit privileged roles

---

## Session summary

| Metric | Value |
|--------|--------|
| Total steps marked Pass | |
| Total Fail | |
| Total Blocked | |
| Blockers (list) | |
| Verdict | ☐ Ready ☐ Not ready |
| Sign-off | |
