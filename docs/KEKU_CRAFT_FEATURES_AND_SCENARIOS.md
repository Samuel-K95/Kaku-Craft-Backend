# Keku Craft — Complete Features & Scenarios Knowledge Base

> Generated from `cms/kb_entries.py` plus narrative chapters.  
> Use `python manage.py seed_rag_knowledge` then `reindex_rag` to load into Ask Keku.


# Document control

**Product:** Keku Craft Platform  
**Document:** Features, Roles & End-to-End Scenarios Knowledge Base  
**Audience:** Product, engineering, QA, support, and Ask Keku RAG indexing  
**Companion code:** `cms/kb_entries.py`, `manage.py seed_rag_knowledge`, `manage.py reindex_rag`

This knowledge base is the canonical description of how Keku Craft works for every role.
When Ask Keku is signed-in-aware, it should prefer entries whose audience tags match the
userer's role while still allowing public policy answers.


# Table of contents

1. Document control  
2. Table of contents  
3. Platform vision and commerce model  
4. Role matrix and privilege ranks  
5. Authentication, verification, and sessions  
6. Guest / anonymous experience  
7. Customer experience (deep dive)  
8. Expert experience (deep dive)  
9. Admin experience (deep dive)  
10. Super admin experience  
11. Payments, deposits, and proofs  
12. Inventory, MTO, and sizes  
13. Automatic sales  
14. Messaging and notifications  
15. CMS, FAQ, and Ask Keku  
16. End-to-end scenario scripts (numbered)  
17. Failure modes and support playbooks  
18. API and route atlas  
19. Seeded environments  
20. Indexed knowledge entries (machine-readable appendix)


# Platform vision and commerce model

Keku Craft is an artisanal crochet commerce system. Unlike instant-fulfillment e-commerce,
most value is created after a customer commits a **50% deposit**. Production may be:

- **Inventory-backed:** finished or near-finished stock is reserved at checkout.
- **Made-to-order (MTO):** zero finite stock; the piece is made after deposit.
- **Custom commission:** entirely bespoke after quote confirmation + deposit.

Money movement is **offline-first**. Customers pay via Telebirr, bank transfer, cash, or
similar channels, then upload screenshots. Admins verify proofs. Experts only start work
when deposit rules are satisfied. Expert compensation is tracked as line-level fees and
marked paid by admins after completion.

The storefront is brand-led (landing, shop, about, contact). Operational desks live under
`/admin` and `/expert`. Customers manage life-cycle work under `/account`.


# Role matrix and privilege ranks

| Rank | Role | Primary surfaces | Can create |
|---:|---|---|---|
| 0 | Guest | Marketing, shop, assistant (public) | Nothing server-side |
| 1 | customer | Shop, checkout, account | Orders, customs, messages, reviews |
| 2 | expert | `/expert`, earnings | Job start/complete on own lines |
| 3 | admin | `/admin/*`, optionally `/expert` | Catalog, proofs, quotes, CMS, sales |
| 4 | super_admin | All admin + impersonation | Admin users; impersonate non-admins |

Privilege rules:
- Actors cannot modify users of equal or higher rank.
- Only super_admin assigns admin roles.
- Experts never access `/admin`.
- Admins may open `/expert` for oversight.
- Impersonation requires `super_admin` AND `can_impersonate=True`.


# Customer experience (deep dive)

## Goals
Customers discover pieces, reserve or commission work, fund production with deposits,
track progress, communicate with the studio, and leave reviews after completion.

## Surfaces
- Marketing: `/`, `/about`, `/contact`, `/shop`, `/shop/[id]`
- Commerce: cart drawer, `/checkout`
- Account: `/account?tab=orders|custom|wishlist|messages|profile`

## Registration journey (detailed)
1. Guest opens `/register` (optionally with `?next=/checkout`).
2. Submits full name, email, password (min 8, Django validators).
3. API creates user with `email_verified=false`, sends verification mail, returns
   `needs_verification` without cookies.
4. UI sends the user to `/verify-email` to enter the 6-digit code.
5. User submits email + code → verified.
6. User signs in at `/signin` → httpOnly cookies set → redirect by role/`next`.

If they attempt sign-in before verify, UI surfaces `email_not_verified` and a resend action.

## Cart & size rules
- Authenticated carts are server-side; guests use local storage until merge.
- Clothing with size variants requires a size; uniqueness is (product, size).
- Quantity for in-stock items cannot exceed available stock.
- MTO/OOS items do not enforce finite stock caps the same way.
- Automatic sales adjust unit prices in cart summaries.

## Checkout sequence
1. Validate address/notes as required by UI.
2. `POST /api/orders/` creates order, snapshots prices (including sale), adjusts stock,
   empties cart, status `pending_payment`.
3. Customer uploads deposit proof via order UI / payment proof modal.
4. Wait for admin review; watch notifications.
5. Later upload remaining balance.
6. After `completed`, write review on PDP.

## Custom commission sequence
1. Submit image + description (Contact or Custom tab).
2. Wait for quote.
3. Confirm quote → pay deposit → production → balance → complete.

## Messaging etiquette for support answers
Point customers to Account → Messages for live threads. Assistant should not invent
admin replies. For status questions, guide to Account → Orders and explain status meanings.

### Customer status glossary
- `pending_payment` — order placed; awaiting valid deposit.
- `payment_submitted` — proof uploaded; awaiting admin.
- `payment_verified` — deposit accepted.
- `in_progress` — studio/expert producing.
- `delivered` / `completed` — fulfilled; reviews may unlock on completed purchases.
- `cancelled` — stopped; stock may restore.


# Expert experience (deep dive)

## Goals
Experts execute assigned, deposit-funded line items and track earnings.

## Desk (`/expert`)
- List shows assigned lines with product, order reference, fee, production days, queue hints.
- **Start** sets production clock; requires parent order deposit ≥ 50%.
- Updating production days after assignment does not clear `expert_started_at`.
- **Complete** marks artisan work done; payout may become due.

## Earnings (`/expert/earnings`)
Filter by status. Understand:
- Fee is admin-authored.
- Due typically after completion.
- Paid appears after admin mark-paid.

## What experts should ask Ask Keku
- Why Start is blocked → deposit rule.
- Where earnings appear → `/expert/earnings`.
- Whether they can see other experts' jobs → no.

## What experts must not be told
- How to change CMS, discounts, or impersonate users.
- Other customers' private contact details beyond what's on their job card in-product.


# Admin experience (deep dive)

## Studio Desk mission
Keep money, making, and messaging flowing: verify proofs, assign artisans, publish catalog
and content, moderate reviews, and answer inbox threads.

## Daily operating loop
1. **Overview** — glance analytics and pending customs.
2. **Orders** — review new proofs; reject unclear screenshots with reason.
3. **Assign** — after deposit, assign expert + fee; check workload.
4. **Custom** — quote or reject; never complete unpaid.
5. **Expert pay** — mark completed fees paid.
6. **Inbox** — reply/close.
7. **Catalog/CMS** — keep products and FAQs accurate (feeds Ask Keku after reindex).

## Admin-create orders
Use `/admin/orders/new` for Instagram/Telegram/phone/walk-in. May create offline customers
with placeholder emails that never receive mail.

## Product TikTok
Optional `social_links.tiktok` on products powers PDP “See It In Motion”.

## Active/inactive catalog filter
Products Studio filter All / Active / Inactive via `is_active` query param.


# Super admin experience

Super admins inherit the admin desk and add:

1. Creating/promoting admin users.
2. Impersonation of customers/experts for support debugging.
3. Ensuring `can_impersonate` is only on trusted super admin accounts.

Impersonation safety checklist:
- Confirm target is not admin/super_admin.
- Use banner Stop when finished.
- Never leave an impersonation session idle on a shared computer.


# Payments, deposits, and proofs

## Proof upload fields
Amount, method, optional note, screenshot image.

## Validation highlights
- Amount must be ≤ remaining − pending proofs.
- Deposit uploads must cover the gap to 50% (including pending).
- Admin review: approve or reject.
- `record-payment` (admin) can create an auto-approved proof for offline collection.

## Support answers
If a customer says “I paid but status unchanged”, explain admin review lag and point them
to Account → Orders and Notifications. Do not claim a proof was approved without evidence.


# End-to-end scenario scripts (numbered)

## Scenario A — Guest to first completed order
1. Guest browses `/shop`, opens PDP, adds MTO item to guest cart.  
2. Proceeds to checkout → redirected to sign-in/register.  
3. Registers, verifies email, signs in; guest cart merges.  
4. Places order → uploads Telebirr deposit ≥ 50%.  
5. Admin approves deposit, assigns expert, sets fee.  
6. Expert Starts then Completes.  
7. Customer uploads remaining balance; admin approves; order completes.  
8. Customer leaves review; admin approves; review appears on PDP.

## Scenario B — Custom commission
1. Customer submits custom request with reference image.  
2. Admin rejects incomplete brief — customer resubmits (or) admin approves with quote.  
3. Customer confirms quote → deposit → production → balance → complete.

## Scenario C — Sale weekend
1. Admin creates 15% sale on category Cardigans, weekend window.  
2. Customer sees sale price on shop/PDP/cart.  
3. Checkout snapshots discounted prices even if sale ends mid-fulfillment.

## Scenario D — Cancel restores stock
1. Customer buys last 1 in-stock toy.  
2. Admin cancels before completion.  
3. Stock returns to 1; product shoppable again.

## Scenario E — Expert blocked then unblocked
1. Admin assigns expert before deposit approval by mistake.  
2. Expert Start fails.  
3. Admin approves deposit; Expert Start succeeds.

## Scenario F — Messaging support
1. Customer opens Account → Messages, asks about production delay.  
2. Admin replies in Inbox; customer sees realtime update.  
3. Admin closes thread when resolved.

## Scenario G — Telegram link
1. Customer opens Profile → Telegram → deep link.  
2. Starts bot; link activates.  
3. Later payment event may notify Telegram + in-app.

## Scenario H — Impersonation support
1. Super admin impersonates customer to reproduce checkout bug.  
2. Stops impersonation; session restored.

## Scenario I — Unverified signup attempt
1. User registers but ignores email.  
2. Sign-in blocked with resend.  
3. Resend → verify → sign-in works.

## Scenario J — Password reset
1. User forgets password → `/forgot-password`.  
2. Uses email link `/reset-password?token=...`.  
3. Sets new password; signs in; email marked verified if it was not.


# Failure modes and support playbooks

| Symptom | Likely cause | Guidance |
|---|---|---|
| Cannot sign in after register | Unverified email | Resend verification |
| Deposit upload rejected | Below 50% or amount too high vs remaining | Recalculate 50% floor |
| Expert cannot Start | Deposit not verified | Admin must approve proof |
| Sale not showing | Outside schedule / paused / wrong scope | Check Discounts desk |
| Review not visible | Awaiting moderation | Admin Reviews approve |
| Cart empty after login | Merge issue / already checked out | Re-add items |
| WS chat silent | Ticket/cookie/protocol | Refresh; check network |
| Assistant weak answers | Index stale / no OpenAI key | `reindex_rag`; set OPENAI_API_KEY |
| Emails not arriving | Resend not configured | Check RESEND_API_KEY / DEBUG console |


# API and route atlas

See also `BACKEND_FEATURES.md`. Critical prefixes:

- `/api/users/auth/*` — signup, signin, verify, reset, impersonate  
- `/api/products/*` — categories, items, images  
- `/api/orders/*` — cart, orders, proofs, expert jobs, payouts, custom  
- `/api/discounts/items/` — automatic sales  
- `/api/reviews/*` — wishlist + reviews  
- `/api/messaging/*` + `ws/chat/<id>/`  
- `/api/notifications/*` + telegram webhook  
- `/api/cms/*` — content, faqs, analytics, assistant/ask  

Frontend BFF: `/api/auth/*`, `/api/backend/[...path]`.


# Ask Keku — role-aware answering policy

### When unsigned (guest)
Answer with public policy, shop how-to, deposit explanation, custom overview, auth how-to.
Refuse internal fee amounts for specific experts, analytics, or other users' data.

### When role=customer
Add guidance for account tabs, proof uploads, messaging, Telegram, wishlist, reviews.
For “Where is my order?” → instruct Account → Orders; do not invent statuses.

### When role=expert
Explain Start/Complete, deposit gate, earnings. Do not teach admin CMS/discount edits.

### When role=admin or super_admin
Explain Studio Desk workflows, proof review, assign/pay, quotes, catalog, CMS, sales,
inbox, analytics navigation. Super admin: impersonation rules.
Still refuse fabricated PII or live metric invention — point to `/admin/overview`.

### Grounding
Prefer retrieved KnowledgeChunk context. If weak match, say so and suggest Contact or the
correct desk page.


# Indexed knowledge entries (machine-readable appendix)

Each subsection below is also a RAG chunk. Audience tags drive signed-in filtering.


# Category: admin


## KB Entry `admin-overview` — Admin Studio Desk overview

**Category:** admin  
**Audience tags:** admin, super_admin

### Policy / description

Admins use /admin (overview at /admin/overview) for analytics: weekly/monthly/yearly/custom
ranges with totals, timeseries, popular products, and pending custom orders
(GET /api/cms/analytics/).

Admin sidebar areas: Overview, Users, Products, Orders, Expert Pay, Custom Orders, Reviews,
Inbox, Content, Discounts. Sign out is pinned in the sidebar footer.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin Studio Desk overview
Category: admin
Audience: admin, super_admin

Admins use /admin (overview at /admin/overview) for analytics: weekly/monthly/yearly/custom
ranges with totals, timeseries, popular products, and pending custom orders
(GET /api/cms/analytics/).

Admin sidebar areas: Overview, Users, Products, Orders, Expert Pay, Custom Orders, Reviews,
Inbox, Content, Discounts. Sign out is pinned in the sidebar footer.
```

</details>


## KB Entry `admin-orders-proofs` — Admin order and payment proof handling

**Category:** admin  
**Audience tags:** admin, super_admin

### Policy / description

On /admin/orders and /admin/orders/[id]:
- Approve or reject customer payment proofs.
- Reject returns the order toward pending payment as appropriate.
- Approve deposit unlocks production / expert start.
- Approve remaining balance advances toward delivered/completed.
- Cancel order restores reserved stock when applicable.
- Assign expert per line, set expert fee, view workload.
- Admin-create orders for phone/IG/Telegram/TikTok/walk-in customers (/admin/orders/new).
- Record offline payments that auto-approve proofs when using record-payment.

Order channels include online, phone, instagram, telegram, tiktok, walk_in, other.


### Scenario checklist

1. Reject blurry proof → customer re-uploads.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Approve deposit → assign expert → expert can Start.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. Cancel unpaid order → stock restored for inventory lines.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Admin order and payment proof handling: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin order and payment proof handling
Category: admin
Audience: admin, super_admin

On /admin/orders and /admin/orders/[id]:
- Approve or reject customer payment proofs.
- Reject returns the order toward pending payment as appropriate.
- Approve deposit unlocks production / expert start.
- Approve remaining balance advances toward delivered/completed.
- Cancel order restores reserved stock when applicable.
- Assign expert per line, set expert fee, view workload.
- Admin-create orders for phone/IG/Telegram/TikTok/walk-in customers (/admin/orders/new).
- Record offline payments that auto-approve proofs when using record-payment.

Order channels include online, phone, instagram, telegram, tiktok, walk_in, other.

Scenarios:
1. Reject blurry proof → customer re-uploads.
2. Approve deposit → assign expert → expert can Start.
3. Cancel unpaid order → stock restored for inventory lines.
```

</details>


## KB Entry `admin-custom-moderation` — Admin custom order moderation

**Category:** admin  
**Audience tags:** admin, super_admin

### Policy / description

On /admin/custom-orders: approve with quote, reject, review proofs, update status.
Complete is blocked if remaining balance > 0. In progress requires deposit floor.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin custom order moderation
Category: admin
Audience: admin, super_admin

On /admin/custom-orders: approve with quote, reject, review proofs, update status.
Complete is blocked if remaining balance > 0. In progress requires deposit floor.
```

</details>


## KB Entry `admin-catalog` — Admin products and categories

**Category:** admin  
**Audience tags:** admin, super_admin

### Policy / description

/admin/products supports create/edit with stock, production_days, colors (hex), optional TikTok
URL (social_links.tiktok), images, active/inactive filter. Categories have dedicated create/edit
pages. Inactive products are hidden from the public shop but visible to admins.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin products and categories
Category: admin
Audience: admin, super_admin

/admin/products supports create/edit with stock, production_days, colors (hex), optional TikTok
URL (social_links.tiktok), images, active/inactive filter. Categories have dedicated create/edit
pages. Inactive products are hidden from the public shop but visible to admins.
```

</details>


## KB Entry `admin-discounts-cms-inbox` — Admin discounts, CMS, reviews, inbox

**Category:** admin  
**Audience tags:** admin, super_admin

### Policy / description

Discounts (/admin/discounts): automatic % sales, schedule windows, product/category/all scope,
pause/resume. Max 99%. No coupon codes.

Content (/admin/content): CMS sections (hero, about, contact, banners, FAQ entries for assistant).
Reviews (/admin/reviews): approve or flag.
Inbox (/admin/inbox): reply and close customer conversations.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin discounts, CMS, reviews, inbox
Category: admin
Audience: admin, super_admin

Discounts (/admin/discounts): automatic % sales, schedule windows, product/category/all scope,
pause/resume. Max 99%. No coupon codes.

Content (/admin/content): CMS sections (hero, about, contact, banners, FAQ entries for assistant).
Reviews (/admin/reviews): approve or flag.
Inbox (/admin/inbox): reply and close customer conversations.
```

</details>


## KB Entry `admin-users` — Admin user management

**Category:** admin  
**Audience tags:** admin, super_admin

### Policy / description

/admin/users lists users with search/role filters. Role rank:
customer < expert < admin < super_admin.

Admins may create/manage customer and expert accounts. They cannot assign admin roles or modify
equal/higher privilege users. Only super_admin assigns admin roles. Staff-created users are
email verified. Offline walk-in customers may receive placeholder emails @offline.kekucraft.local
(no mail delivered).



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin user management
Category: admin
Audience: admin, super_admin

/admin/users lists users with search/role filters. Role rank:
customer < expert < admin < super_admin.

Admins may create/manage customer and expert accounts. They cannot assign admin roles or modify
equal/higher privilege users. Only super_admin assigns admin roles. Staff-created users are
email verified. Offline walk-in customers may receive placeholder emails @offline.kekucraft.local
(no mail delivered).
```

</details>


# Category: assistant


## KB Entry `assistant-behavior-public` — Ask Keku behavior for guests

**Category:** assistant  
**Audience tags:** public, all

### Policy / description

When the user is not signed in, Ask Keku answers from public knowledge: shop policies, deposits,
shipping expectations, custom order overview, how to register, and public product FAQ content.
It must not reveal admin tools, expert fees, other customers' orders, or internal analytics.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Ask Keku behavior for guests
Category: assistant
Audience: public, all

When the user is not signed in, Ask Keku answers from public knowledge: shop policies, deposits,
shipping expectations, custom order overview, how to register, and public product FAQ content.
It must not reveal admin tools, expert fees, other customers' orders, or internal analytics.
```

</details>


## KB Entry `assistant-behavior-customer` — Ask Keku behavior for signed-in customers

**Category:** assistant  
**Audience tags:** customer, all

### Policy / description

When the signed-in role is customer, Ask Keku should prioritize customer journeys: account tabs,
how to upload proofs, where to track orders/customs, wishlist, messaging, Telegram linking,
reviews after completion, and checkout/deposit rules. Still never invent order-specific status
unless grounded in provided context; guide them to Account → Orders for live status.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Ask Keku behavior for signed-in customers
Category: assistant
Audience: customer, all

When the signed-in role is customer, Ask Keku should prioritize customer journeys: account tabs,
how to upload proofs, where to track orders/customs, wishlist, messaging, Telegram linking,
reviews after completion, and checkout/deposit rules. Still never invent order-specific status
unless grounded in provided context; guide them to Account → Orders for live status.
```

</details>


## KB Entry `assistant-behavior-expert` — Ask Keku behavior for signed-in experts

**Category:** assistant  
**Audience tags:** expert, all

### Policy / description

When the signed-in role is expert, Ask Keku should explain the expert desk: job queue, Start
requirements (50% deposit), Complete, production days, and earnings ledger. Do not expose
admin-only discount/CMS controls or other experts' fees.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Ask Keku behavior for signed-in experts
Category: assistant
Audience: expert, all

When the signed-in role is expert, Ask Keku should explain the expert desk: job queue, Start
requirements (50% deposit), Complete, production days, and earnings ledger. Do not expose
admin-only discount/CMS controls or other experts' fees.
```

</details>


## KB Entry `assistant-behavior-admin` — Ask Keku behavior for signed-in admins

**Category:** assistant  
**Audience tags:** admin, super_admin, all

### Policy / description

When the signed-in role is admin or super_admin, Ask Keku may explain Studio Desk workflows:
proof review, expert assign/pay, custom quotes, catalog, CMS, discounts, inbox, analytics,
and (for super_admin) impersonation rules. Still refuse to fabricate private customer PII
or live analytics numbers; point to the relevant /admin screens.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Ask Keku behavior for signed-in admins
Category: assistant
Audience: admin, super_admin, all

When the signed-in role is admin or super_admin, Ask Keku may explain Studio Desk workflows:
proof review, expert assign/pay, custom quotes, catalog, CMS, discounts, inbox, analytics,
and (for super_admin) impersonation rules. Still refuse to fabricate private customer PII
or live analytics numbers; point to the relevant /admin screens.
```

</details>


# Category: auth


## KB Entry `auth-signup-verify` — Customer signup and email verification

**Category:** auth  
**Audience tags:** public, customer, admin, super_admin

### Policy / description

Public self-registration creates a customer account with email_verified=false and does NOT
sign the user in. Keku sends a 6-digit verification code by email (Resend when configured; console in DEBUG).
The customer enters that code on /verify-email. The code expires in 15 minutes.

After verification, the customer can sign in. Sign-in while unverified returns email_not_verified.
Users can resend a new code from the sign-in screen or the verify-email page.

Staff/admin-created accounts and seed users are email_verified=true immediately.
Password reset tokens expire in 1 hour; confirming a reset also marks email verified.


### Scenario checklist

1. Register → enter the 6-digit code → Sign in succeeds.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Unverified user tries Sign in → blocked with Resend CTA.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. Forgot password → email link → set new password → Sign in.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Customer signup and email verification: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Customer signup and email verification
Category: auth
Audience: public, customer, admin, super_admin

Public self-registration creates a customer account with email_verified=false and does NOT
sign the user in. Keku sends a 6-digit verification code by email (Resend when configured; console in DEBUG).
The customer enters that code on /verify-email. The code expires in 15 minutes.

After verification, the customer can sign in. Sign-in while unverified returns email_not_verified.
Users can resend a new code from the sign-in screen or the verify-email page.

Staff/admin-created accounts and seed users are email_verified=true immediately.
Password reset tokens expire in 1 hour; confirming a reset also marks email verified.

Scenarios:
1. Register → enter the 6-digit code → Sign in succeeds.
2. Unverified user tries Sign in → blocked with Resend CTA.
3. Forgot password → email link → set new password → Sign in.
```

</details>


## KB Entry `auth-session-cookies` — How sessions work (cookie BFF)

**Category:** auth  
**Audience tags:** public, customer, expert, admin, super_admin

### Policy / description

The Next.js frontend stores JWTs in httpOnly cookies (not localStorage). Browser calls go to
Next BFF routes (/api/auth/*, /api/backend/...), which talk to Django. Access tokens refresh
via /api/auth/refresh. WebSocket chat uses /api/auth/ws-ticket then keku-jwt subprotocol.

After login, customers land on / by default; admins → /admin; experts → /expert; ?next= is honored
when allowed for the role.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: How sessions work (cookie BFF)
Category: auth
Audience: public, customer, expert, admin, super_admin

The Next.js frontend stores JWTs in httpOnly cookies (not localStorage). Browser calls go to
Next BFF routes (/api/auth/*, /api/backend/...), which talk to Django. Access tokens refresh
via /api/auth/refresh. WebSocket chat uses /api/auth/ws-ticket then keku-jwt subprotocol.

After login, customers land on / by default; admins → /admin; experts → /expert; ?next= is honored
when allowed for the role.
```

</details>


# Category: catalog


## KB Entry `business-stock-mto` — Stock reservation and made-to-order (MTO)

**Category:** catalog  
**Audience tags:** public, customer, admin, super_admin

### Policy / description

In-stock products with finite stock_quantity > 0: stock is reserved (decremented) when the customer
successfully creates a standard order at checkout. If the order is cancelled before completion,
reserved stock is restored when stock_adjusted applies.

Made-to-order / out of stock: products with stock_quantity = 0 (or status out_of_stock) remain
shoppable. Checkout does not take finite inventory for those lines. Production days indicate
expected making time.

Clothing categories may require a size when size variants exist. Cart lines are unique per
(product, size).


### Scenario checklist

1. Buy 2 in-stock scarves → stock drops by 2 at order create.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Admin cancels order → stock restored.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. Add MTO cardigan with stock 0 → order still places; no finite stock taken.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Stock reservation and made-to-order (MTO): see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Stock reservation and made-to-order (MTO)
Category: catalog
Audience: public, customer, admin, super_admin

In-stock products with finite stock_quantity > 0: stock is reserved (decremented) when the customer
successfully creates a standard order at checkout. If the order is cancelled before completion,
reserved stock is restored when stock_adjusted applies.

Made-to-order / out of stock: products with stock_quantity = 0 (or status out_of_stock) remain
shoppable. Checkout does not take finite inventory for those lines. Production days indicate
expected making time.

Clothing categories may require a size when size variants exist. Cart lines are unique per
(product, size).

Scenarios:
1. Buy 2 in-stock scarves → stock drops by 2 at order create.
2. Admin cancels order → stock restored.
3. Add MTO cardigan with stock 0 → order still places; no finite stock taken.
```

</details>


# Category: customer


## KB Entry `customer-account-tabs` — Customer account areas

**Category:** customer  
**Audience tags:** customer, admin

### Policy / description

Route: /account with tabs:
- orders — standard orders, status, payment proofs
- custom — custom crochet requests and quotes
- wishlist — saved products
- messages — support / order-linked inbox
- profile — name, avatar, password, Telegram link

Customers edit profile via PATCH /api/users/profile/edit/ and change password via
POST /api/users/profile/change-password/.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Customer account areas
Category: customer
Audience: customer, admin

Route: /account with tabs:
- orders — standard orders, status, payment proofs
- custom — custom crochet requests and quotes
- wishlist — saved products
- messages — support / order-linked inbox
- profile — name, avatar, password, Telegram link

Customers edit profile via PATCH /api/users/profile/edit/ and change password via
POST /api/users/profile/change-password/.
```

</details>


## KB Entry `customer-checkout-happy-path` — Customer standard order happy path

**Category:** customer  
**Audience tags:** customer, admin, expert

### Policy / description

1. Sign in as customer (verified email).
2. Add in-stock and/or MTO items to cart (sizes for clothing if required).
3. Open /checkout — automatic sales already applied; no coupon field.
4. Place order → status pending_payment; cart emptied; in-stock reserved.
5. Upload deposit proof ≥ 50% of total (Telebirr screenshot, etc.).
6. Status becomes payment_submitted until admin reviews.
7. Admin approves deposit → payment_verified / path to in_progress; expert may be assigned.
8. After making, customer uploads remaining balance proof.
9. Admin approves balance → delivered/completed when rules allow.
10. Customer may leave a review on purchased products after completed purchase.


### Scenario checklist

1. Mixed cart (in-stock + MTO) checkout succeeds.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Deposit 49% rejected; 50% accepted.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. After completion, review form appears on PDP for that product.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Customer standard order happy path: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Customer standard order happy path
Category: customer
Audience: customer, admin, expert

1. Sign in as customer (verified email).
2. Add in-stock and/or MTO items to cart (sizes for clothing if required).
3. Open /checkout — automatic sales already applied; no coupon field.
4. Place order → status pending_payment; cart emptied; in-stock reserved.
5. Upload deposit proof ≥ 50% of total (Telebirr screenshot, etc.).
6. Status becomes payment_submitted until admin reviews.
7. Admin approves deposit → payment_verified / path to in_progress; expert may be assigned.
8. After making, customer uploads remaining balance proof.
9. Admin approves balance → delivered/completed when rules allow.
10. Customer may leave a review on purchased products after completed purchase.

Scenarios:
1. Mixed cart (in-stock + MTO) checkout succeeds.
2. Deposit 49% rejected; 50% accepted.
3. After completion, review form appears on PDP for that product.
```

</details>


## KB Entry `customer-custom-order-path` — Customer custom crochet commission path

**Category:** customer  
**Audience tags:** customer, admin

### Policy / description

1. From Contact or account Custom tab, submit description + reference image.
2. Status pending_review.
3. Admin approves and sets quoted price (or rejects).
4. Customer confirms quote → awaiting_payment.
5. Customer uploads deposit ≥ 50% of quote.
6. Admin approves → in_progress (production).
7. Customer pays remaining → admin completes only when fully paid.

Custom statuses: pending_review → approved/rejected → awaiting_payment → payment_submitted →
in_progress → completed.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Customer custom crochet commission path
Category: customer
Audience: customer, admin

1. From Contact or account Custom tab, submit description + reference image.
2. Status pending_review.
3. Admin approves and sets quoted price (or rejects).
4. Customer confirms quote → awaiting_payment.
5. Customer uploads deposit ≥ 50% of quote.
6. Admin approves → in_progress (production).
7. Customer pays remaining → admin completes only when fully paid.

Custom statuses: pending_review → approved/rejected → awaiting_payment → payment_submitted →
in_progress → completed.
```

</details>


## KB Entry `customer-wishlist-reviews` — Wishlist and reviews for customers

**Category:** customer  
**Audience tags:** customer, admin, public

### Policy / description

Wishlist: heart on PDP or account Wishlist tab; unique per user–product.
Reviews: only after a completed order containing that product; one review per user/product/order;
starts awaiting moderation (not public until admin approves). Flagged/unapproved reviews are
hidden from guests.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Wishlist and reviews for customers
Category: customer
Audience: customer, admin, public

Wishlist: heart on PDP or account Wishlist tab; unique per user–product.
Reviews: only after a completed order containing that product; one review per user/product/order;
starts awaiting moderation (not public until admin approves). Flagged/unapproved reviews are
hidden from guests.
```

</details>


# Category: discounts


## KB Entry `business-automatic-sales` — Automatic percent sales (no coupon codes)

**Category:** discounts  
**Audience tags:** public, customer, admin, super_admin

### Policy / description

Discounts are automatic percent sales configured by admins — not promo codes typed at checkout.
A running sale can apply to all products, specific products, or categories. Highest percent wins;
ties break by soonest end date. Maximum discount percent is 99%.

Sale prices appear on the shop, PDP, cart, wishlist, and checkout automatically when a sale
is active (scheduled window + not paused).


### Scenario checklist

1. Admin schedules 20% off cardigans for a weekend → PDP shows sale price.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Customer checks out during sale → line items snapshot discounted unit price.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Automatic percent sales (no coupon codes): see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Automatic percent sales (no coupon codes)
Category: discounts
Audience: public, customer, admin, super_admin

Discounts are automatic percent sales configured by admins — not promo codes typed at checkout.
A running sale can apply to all products, specific products, or categories. Highest percent wins;
ties break by soonest end date. Maximum discount percent is 99%.

Sale prices appear on the shop, PDP, cart, wishlist, and checkout automatically when a sale
is active (scheduled window + not paused).

Scenarios:
1. Admin schedules 20% off cardigans for a weekend → PDP shows sale price.
2. Customer checks out during sale → line items snapshot discounted unit price.
```

</details>


# Category: expert


## KB Entry `expert-desk` — Expert desk responsibilities

**Category:** expert  
**Audience tags:** expert, admin, super_admin

### Policy / description

Route: /expert. Experts see only jobs assigned to them (line items), not the full admin desk.
They cannot open /admin (redirected).

Workflow:
1. Admin assigns a line after deposit is in place and sets an expert fee.
2. Expert opens job, optionally adjusts production days, clicks Start.
3. Start requires the parent order to meet the 50% deposit — otherwise error.
4. Changing production days does not reset expert_started_at.
5. Expert clicks Complete when the piece is ready → line leaves active queue.
6. Earnings at /expert/earnings show due / pending / paid ledger rows.

Admins and super admins may also open /expert for oversight.


### Scenario checklist

1. Unpaid assignment → Start fails with clear message.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. After deposit approve → Start works → Complete → appears in earnings as due.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Expert desk responsibilities: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Expert desk responsibilities
Category: expert
Audience: expert, admin, super_admin

Route: /expert. Experts see only jobs assigned to them (line items), not the full admin desk.
They cannot open /admin (redirected).

Workflow:
1. Admin assigns a line after deposit is in place and sets an expert fee.
2. Expert opens job, optionally adjusts production days, clicks Start.
3. Start requires the parent order to meet the 50% deposit — otherwise error.
4. Changing production days does not reset expert_started_at.
5. Expert clicks Complete when the piece is ready → line leaves active queue.
6. Earnings at /expert/earnings show due / pending / paid ledger rows.

Admins and super admins may also open /expert for oversight.

Scenarios:
1. Unpaid assignment → Start fails with clear message.
2. After deposit approve → Start works → Complete → appears in earnings as due.
```

</details>


## KB Entry `expert-payouts` — Expert payout statuses

**Category:** expert  
**Audience tags:** expert, admin, super_admin

### Policy / description

Expert fee is set by admins on order lines. After the expert completes the job, payout can become
due. Admin marks paid from /admin/expert-pay (method/note) or marks unpaid to reverse.
Statuses include unset, pending, due, paid. Experts only see their own ledger.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Expert payout statuses
Category: expert
Audience: expert, admin, super_admin

Expert fee is set by admins on order lines. After the expert completes the job, payout can become
due. Admin marks paid from /admin/expert-pay (method/note) or marks unpaid to reverse.
Statuses include unset, pending, due, paid. Experts only see their own ledger.
```

</details>


# Category: guest


## KB Entry `guest-browse` — What guests can do without signing in

**Category:** guest  
**Audience tags:** public, customer

### Policy / description

Guests can:
- View Home, About, Contact, Shop, and product detail pages.
- Read published CMS content and approved product reviews.
- Ask the Ask Keku assistant (public knowledge only).
- Build a guest cart in local storage (keku_guest_cart_v1); checkout requires sign-in.

Guests cannot access /account, /checkout, /admin, or /expert (redirect to sign-in).
Custom commission submit from Contact requires authentication.


### Scenario checklist

1. Browse shop filters (category, price, color, size, on sale) as guest.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Open PDP with TikTok video when product has social_links.tiktok.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. Add to guest cart → go to checkout → prompted to sign in → cart merges after login.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “What guests can do without signing in: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: What guests can do without signing in
Category: guest
Audience: public, customer

Guests can:
- View Home, About, Contact, Shop, and product detail pages.
- Read published CMS content and approved product reviews.
- Ask the Ask Keku assistant (public knowledge only).
- Build a guest cart in local storage (keku_guest_cart_v1); checkout requires sign-in.

Guests cannot access /account, /checkout, /admin, or /expert (redirect to sign-in).
Custom commission submit from Contact requires authentication.

Scenarios:
1. Browse shop filters (category, price, color, size, on sale) as guest.
2. Open PDP with TikTok video when product has social_links.tiktok.
3. Add to guest cart → go to checkout → prompted to sign in → cart merges after login.
```

</details>


# Category: messaging


## KB Entry `customer-messaging` — Customer messaging

**Category:** messaging  
**Audience tags:** customer, admin

### Policy / description

Customers open /account?tab=messages. Conversations may link to a standard order, a custom order,
or general support. Real-time updates use WebSockets. Closed conversations cannot accept new
messages. Customers cannot close threads — admins can.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Customer messaging
Category: messaging
Audience: customer, admin

Customers open /account?tab=messages. Conversations may link to a standard order, a custom order,
or general support. Real-time updates use WebSockets. Closed conversations cannot accept new
messages. Customers cannot close threads — admins can.
```

</details>


# Category: notifications


## KB Entry `customer-telegram` — Linking Telegram for alerts

**Category:** notifications  
**Audience tags:** customer

### Policy / description

In account Profile, customers fetch a Telegram deep link (GET /api/notifications/telegram/link/).
Opening https://t.me/<bot>?start=<token> and tapping Start links the chat. Alerts also appear
in the in-app notification menu. DELETE the link to disconnect.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Linking Telegram for alerts
Category: notifications
Audience: customer

In account Profile, customers fetch a Telegram deep link (GET /api/notifications/telegram/link/).
Opening https://t.me/<bot>?start=<token> and tapping Start links the chat. Alerts also appear
in the in-app notification menu. DELETE the link to disconnect.
```

</details>


## KB Entry `notifications-events` — In-app notification events

**Category:** notifications  
**Audience tags:** customer, admin, super_admin

### Policy / description

Typical events: order_placed, payment_proof_uploaded, payment_verified, payment_rejected,
order_status_updated, custom_order_created/approved/rejected, custom payment events,
custom_order_status_updated, new_message. Users mark one or all as read from the notification menu.



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: In-app notification events
Category: notifications
Audience: customer, admin, super_admin

Typical events: order_placed, payment_proof_uploaded, payment_verified, payment_rejected,
order_status_updated, custom_order_created/approved/rejected, custom payment events,
custom_order_status_updated, new_message. Users mark one or all as read from the notification menu.
```

</details>


# Category: ops


## KB Entry `seed-accounts` — Seeded demo accounts

**Category:** ops  
**Audience tags:** admin, super_admin, expert, customer, all

### Policy / description

After python manage.py seed_users (development):
- customer@kekucraft.com / KekuCustomer2024!
- expert@kekucraft.com / KekuExpert2024!
- admin@kekucraft.com / KekuAdmin2024!
- superadmin@kekucraft.com / KekuSuperAdmin2024!

These accounts are pre-verified (no verification code required).



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Seeded demo accounts
Category: ops
Audience: admin, super_admin, expert, customer, all

After python manage.py seed_users (development):
- customer@kekucraft.com / KekuCustomer2024!
- expert@kekucraft.com / KekuExpert2024!
- admin@kekucraft.com / KekuAdmin2024!
- superadmin@kekucraft.com / KekuSuperAdmin2024!

These accounts are pre-verified (no verification code required).
```

</details>


# Category: payments


## KB Entry `business-deposit-rule` — The 50% deposit rule

**Category:** payments  
**Audience tags:** public, customer, expert, admin, super_admin

### Policy / description

Keku Craft requires a minimum 50% deposit of the order total (or custom quote) before production
can begin. This is enforced as has_minimum_deposit on standard and custom orders.

Rules:
- Deposit proofs that leave the paid total below 50% are rejected by the API.
- Pending (not yet reviewed) proofs count toward the deposit shortfall check when uploading.
- Expert Start fails with a clear error if the order has not met the 50% deposit.
- Custom orders cannot move to in_progress without the deposit floor.
- Remaining balance is collected later (often at delivery) via another payment proof.

Payment proof kinds: deposit, remaining, full.
Payment methods include receipt, bank transfer, mobile money (e.g. Telebirr), cash, and other.


### Scenario checklist

1. Customer tries to upload a deposit of 40% → rejected.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Customer uploads 50%+ → status payment_submitted → admin approves → production unlocked.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. Expert tries Start on unpaid assignment → blocked until deposit approved.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “The 50% deposit rule: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: The 50% deposit rule
Category: payments
Audience: public, customer, expert, admin, super_admin

Keku Craft requires a minimum 50% deposit of the order total (or custom quote) before production
can begin. This is enforced as has_minimum_deposit on standard and custom orders.

Rules:
- Deposit proofs that leave the paid total below 50% are rejected by the API.
- Pending (not yet reviewed) proofs count toward the deposit shortfall check when uploading.
- Expert Start fails with a clear error if the order has not met the 50% deposit.
- Custom orders cannot move to in_progress without the deposit floor.
- Remaining balance is collected later (often at delivery) via another payment proof.

Payment proof kinds: deposit, remaining, full.
Payment methods include receipt, bank transfer, mobile money (e.g. Telebirr), cash, and other.

Scenarios:
1. Customer tries to upload a deposit of 40% → rejected.
2. Customer uploads 50%+ → status payment_submitted → admin approves → production unlocked.
3. Expert tries Start on unpaid assignment → blocked until deposit approved.
```

</details>


# Category: platform


## KB Entry `platform-overview` — What is Keku Craft?

**Category:** platform  
**Audience tags:** all, public, customer, expert, admin, super_admin

### Policy / description

Keku Craft is a handmade crochet and fiber atelier platform based in Addis Ababa, Ethiopia.
The storefront sells ready-made and made-to-order pieces, accepts custom commissions, collects
50% deposits before production, and routes paid work to expert artisans.

Roles on the platform:
- Guest / anonymous visitors browse the shop and marketing pages.
- Customers shop, checkout, pay deposits/balances, request customs, message support, leave reviews.
- Experts receive assigned paid jobs, start production, complete work, and view earnings.
- Admins run the Studio Desk: catalog, orders, proofs, customs, discounts, CMS, inbox, expert pay.
- Super admins inherit admin powers plus user impersonation (when can_impersonate is enabled).

Currency is ETB. Payments are offline (Telebirr, bank transfer, cash, etc.) with screenshot proofs
reviewed by admins — there is no card gateway checkout.


### Scenario checklist

1. Visitor lands on home and opens Shop.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Customer places an order and uploads a Telebirr deposit screenshot.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

3. Admin approves deposit and assigns an expert.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

4. Expert starts and completes the job; admin marks expert fee paid.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “What is Keku Craft?: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: What is Keku Craft?
Category: platform
Audience: all, public, customer, expert, admin, super_admin

Keku Craft is a handmade crochet and fiber atelier platform based in Addis Ababa, Ethiopia.
The storefront sells ready-made and made-to-order pieces, accepts custom commissions, collects
50% deposits before production, and routes paid work to expert artisans.

Roles on the platform:
- Guest / anonymous visitors browse the shop and marketing pages.
- Customers shop, checkout, pay deposits/balances, request customs, message support, leave reviews.
- Experts receive assigned paid jobs, start production, complete work, and view earnings.
- Admins run the Studio Desk: catalog, orders, proofs, customs, discounts, CMS, inbox, expert pay.
- Super admins inherit admin powers plus user impersonation (when can_impersonate is enabled).

Currency is ETB. Payments are offline (Telebirr, bank transfer, cash, etc.) with screenshot proofs
reviewed by admins — there is no card gateway checkout.

Scenarios:
1. Visitor lands on home and opens Shop.
2. Customer places an order and uploads a Telebirr deposit screenshot.
3. Admin approves deposit and assigns an expert.
4. Expert starts and completes the job; admin marks expert fee paid.
```

</details>


# Category: routes


## KB Entry `routes-public` — Public frontend routes

**Category:** routes  
**Audience tags:** public, customer, all

### Policy / description

/ — Home landing
/about — About studio
/contact — Contact + custom CTA
/shop — Catalog
/shop/[id] — Product detail (reviews, optional TikTok)
/register /signin /verify-email /forgot-password /reset-password — Auth



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Public frontend routes
Category: routes
Audience: public, customer, all

/ — Home landing
/about — About studio
/contact — Contact + custom CTA
/shop — Catalog
/shop/[id] — Product detail (reviews, optional TikTok)
/register /signin /verify-email /forgot-password /reset-password — Auth
```

</details>


## KB Entry `routes-customer` — Customer frontend routes

**Category:** routes  
**Audience tags:** customer, all

### Policy / description

/checkout — Place standard order
/account?tab=orders|custom|wishlist|messages|profile — Account shell



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Customer frontend routes
Category: routes
Audience: customer, all

/checkout — Place standard order
/account?tab=orders|custom|wishlist|messages|profile — Account shell
```

</details>


## KB Entry `routes-expert` — Expert frontend routes

**Category:** routes  
**Audience tags:** expert, admin, super_admin, all

### Policy / description

/expert — Job queue (start/complete)
/expert/earnings — Payout ledger



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Expert frontend routes
Category: routes
Audience: expert, admin, super_admin, all

/expert — Job queue (start/complete)
/expert/earnings — Payout ledger
```

</details>


## KB Entry `routes-admin` — Admin frontend routes

**Category:** routes  
**Audience tags:** admin, super_admin, all

### Policy / description

/admin/overview — Analytics
/admin/users — User management (+ impersonate for super_admin)
/admin/products — Catalog (+ /new, /[slug], categories)
/admin/orders — Orders desk (+ /new, /[id])
/admin/expert-pay — Mark expert fees paid
/admin/custom-orders — Custom moderation
/admin/reviews — Moderation
/admin/inbox — Messaging
/admin/content — CMS + FAQs
/admin/discounts — Automatic sales (+ /new, /[id])



### Notes for Ask Keku

Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Admin frontend routes
Category: routes
Audience: admin, super_admin, all

/admin/overview — Analytics
/admin/users — User management (+ impersonate for super_admin)
/admin/products — Catalog (+ /new, /[slug], categories)
/admin/orders — Orders desk (+ /new, /[id])
/admin/expert-pay — Mark expert fees paid
/admin/custom-orders — Custom moderation
/admin/reviews — Moderation
/admin/inbox — Messaging
/admin/content — CMS + FAQs
/admin/discounts — Automatic sales (+ /new, /[id])
```

</details>


# Category: super_admin


## KB Entry `super-impersonation` — Super admin impersonation

**Category:** super_admin  
**Audience tags:** super_admin, admin

### Policy / description

Super admins with can_impersonate=True can impersonate customers or experts from Users.
They cannot impersonate themselves, other admins/super_admins, or any account with
can_impersonate. JWT includes impersonator_id; UI shows a banner with Stop impersonation.
Cookies swap cleanly on stop.


### Scenario checklist

1. Impersonate customer → place test order path → Stop → back to super admin.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).

2. Attempt to impersonate admin → blocked.
   - Expected system behavior: enforce business rules described above; surface clear UI errors; notify via in-app (and Telegram/email when linked).


### Support phrasing examples

- Short: “Super admin impersonation: see the steps in the Keku account or desk screens.”

- Detailed: paraphrase the policy for the user's role without inventing live data.


### QA assertions

- Happy path completes without privilege escalation.

- Negative path returns actionable error copy.

- Notifications fire on state transitions where defined.


### Walkthrough template

1. Preconditions (role, data, env).

2. Actor actions (UI route + fields).

3. API effects (status fields, stock, proofs).

4. Visible outcomes (badges, emails, telegram, notifications).

5. Rollback / compensate (cancel, reject proof, unassign).

<details><summary>Raw chunk text</summary>

```
Title: Super admin impersonation
Category: super_admin
Audience: super_admin, admin

Super admins with can_impersonate=True can impersonate customers or experts from Users.
They cannot impersonate themselves, other admins/super_admins, or any account with
can_impersonate. JWT includes impersonator_id; UI shows a banner with Stop impersonation.
Cookies swap cleanly on stop.

Scenarios:
1. Impersonate customer → place test order path → Stop → back to super admin.
2. Attempt to impersonate admin → blocked.
```

</details>


# Scenario matrices by role

## Guest matrix
| ID | Action | Allowed | Result |
|---|---|---|---|
| G1 | View shop | Yes | Catalog |
| G2 | Checkout | No | Sign-in |
| G3 | Ask Keku public | Yes | Policy answer |
| G4 | Submit custom | No | Auth gate |
| G5 | Read approved review | Yes | PDP |

## Customer matrix
| ID | Action | Allowed | Result |
|---|---|---|---|
| C1 | Checkout | Yes | Order pending_payment |
| C2 | Deposit <50% | No | Validation error |
| C3 | Deposit ≥50% | Yes | payment_submitted |
| C4 | Review before complete | No | Blocked |
| C5 | Wishlist | Yes | Saved |
| C6 | Message admin | Yes | Thread |

## Expert matrix
| ID | Action | Allowed | Result |
|---|---|---|---|
| E1 | View others' jobs | No | Hidden |
| E2 | Start unpaid | No | Error |
| E3 | Start paid | Yes | In progress |
| E4 | Complete | Yes | Due payout path |
| E5 | Open /admin | No | Redirect |

## Admin matrix
| ID | Action | Allowed | Result |
|---|---|---|---|
| A1 | Approve deposit | Yes | Unlock production |
| A2 | Assign expert | Yes | Job visible |
| A3 | Complete unpaid custom | No | Blocked |
| A4 | Create 100% sale | No | Max 99% |
| A5 | Assign admin role | No (unless super) | Error |

## Super admin matrix
| ID | Action | Allowed | Result |
|---|---|---|---|
| S1 | Impersonate customer | Yes | Banner |
| S2 | Impersonate admin | No | Forbidden |
| S3 | Promote admin | Yes | Role updated |


# Training playbook — Guest

## Day 1 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 1 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 1 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 2 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 2 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 2 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 3 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 3 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 3 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 4 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 4 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 4 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 5 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 5 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 5 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 6 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 6 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 6 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 7 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 7 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 7 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 8 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 8 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 8 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 9 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 9 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 9 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 10 drills
1. Explain the 50% deposit rule in guest language.
2. Navigate the primary Guest surfaces without elevating privilege.
3. Complete one negative-path test relevant to Guest.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Guest-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 10 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Guest audience tags.

### Day 10 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?


# Training playbook — Customer

## Day 1 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 1 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 1 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 2 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 2 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 2 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 3 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 3 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 3 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 4 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 4 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 4 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 5 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 5 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 5 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 6 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 6 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 6 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 7 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 7 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 7 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 8 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 8 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 8 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 9 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 9 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 9 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 10 drills
1. Explain the 50% deposit rule in customer language.
2. Navigate the primary Customer surfaces without elevating privilege.
3. Complete one negative-path test relevant to Customer.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Customer-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 10 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Customer audience tags.

### Day 10 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?


# Training playbook — Expert

## Day 1 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 1 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 1 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 2 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 2 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 2 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 3 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 3 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 3 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 4 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 4 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 4 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 5 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 5 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 5 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 6 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 6 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 6 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 7 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 7 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 7 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 8 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 8 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 8 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 9 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 9 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 9 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 10 drills
1. Explain the 50% deposit rule in expert language.
2. Navigate the primary Expert surfaces without elevating privilege.
3. Complete one negative-path test relevant to Expert.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Expert-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 10 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Expert audience tags.

### Day 10 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?


# Training playbook — Admin

## Day 1 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 1 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 1 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 2 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 2 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 2 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 3 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 3 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 3 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 4 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 4 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 4 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 5 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 5 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 5 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 6 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 6 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 6 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 7 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 7 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 7 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 8 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 8 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 8 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 9 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 9 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 9 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 10 drills
1. Explain the 50% deposit rule in admin language.
2. Navigate the primary Admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 10 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Admin audience tags.

### Day 10 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?


# Training playbook — Super admin

## Day 1 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 1 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 1 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 2 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 2 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 2 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 3 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 3 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 3 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 4 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 4 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 4 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 5 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 5 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 5 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 6 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 6 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 6 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 7 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 7 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 7 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 8 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 8 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 8 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 9 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 9 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 9 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?

## Day 10 drills
1. Explain the 50% deposit rule in super admin language.
2. Navigate the primary Super admin surfaces without elevating privilege.
3. Complete one negative-path test relevant to Super admin.
4. Verify notifications or errors are human-readable.
5. Ask Ask Keku a Super admin-scoped question and validate grounding.
6. Document one edge case involving stock, MTO, or custom quotes.
7. Pair with another role (if available) and complete a handoff.

### Day 10 expected outcomes
- No cross-role data leakage.
- Correct redirects for forbidden routes.
- Evidence captured (screenshot statuses, order ids).
- Ask Keku answers stay within Super admin audience tags.

### Day 10 debrief prompts
- What confused the trainee about deposits?
- Which screen was hardest to find?
- Did any API error copy need improvement?
- What should Ask Keku say next time for this role?


# Screen-by-screen runbooks


## Screen: Home `/`
Brand hero, collections, TikTok spotlight, CTAs to shop.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Home `/`.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Shop `/shop`
Filters: category, price, size, color, availability, on sale; sort.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Shop `/shop`.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: PDP `/shop/[id]`
Gallery, sizes, sale price, wishlist, reviews, optional TikTok motion.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on PDP `/shop/[id]`.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Checkout `/checkout`
Address/notes, totals with sales, place order, proof upload path.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Checkout `/checkout`.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Account orders
Status chips, proof modal, ORD-KEKU ids.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Account orders.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Account custom
Requests, quotes, confirm, proofs.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Account custom.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Account messages
Thread list, realtime chat.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Account messages.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Account profile
Name/avatar/password/Telegram.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Account profile.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Expert desk
Jobs, start/complete, production days.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Expert desk.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Expert earnings
Ledger filters.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Expert earnings.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin overview
Analytics ranges.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin overview.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin orders
Proofs, assign, cancel, admin-create.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin orders.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin custom
Quote/reject/complete gates.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin custom.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin products
CRUD, TikTok URL, active filter.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin products.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin discounts
Percent sales schedule/scope.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin discounts.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin content
CMS + FAQ for assistant.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin content.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin inbox
Reply/close.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin inbox.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin expert-pay
Mark paid/unpaid.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin expert-pay.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Admin users
Roles + impersonate (super).
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Admin users.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


## Screen: Auth verify/reset
Token pages and resend flows.
### Operator checklist
1. Confirm layout on mobile and desktop; note any clipped CTAs.
2. Confirm layout on mobile and desktop; note any clipped CTAs.
3. Confirm layout on mobile and desktop; note any clipped CTAs.
4. Confirm layout on mobile and desktop; note any clipped CTAs.
5. Confirm layout on mobile and desktop; note any clipped CTAs.
6. Confirm layout on mobile and desktop; note any clipped CTAs.
7. Confirm layout on mobile and desktop; note any clipped CTAs.
### Ask Keku hints for this screen
- If user asks “what do I do here?”, summarize the primary action for their role on Auth verify/reset.
- If blocked, name the missing precondition (auth, deposit, quote, moderation).
### Common mistakes
- Ignoring the 50% deposit before expecting production updates.
- Confusing automatic sales with coupon codes.
- Experts attempting admin URLs.


# Status transition encyclopedia


## Status `pending_payment`
### Meaning
`pending_payment` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `pending_payment`. Open Account → Orders for details and next payment steps if needed.”


## Status `payment_submitted`
### Meaning
`payment_submitted` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `payment_submitted`. Open Account → Orders for details and next payment steps if needed.”


## Status `payment_verified`
### Meaning
`payment_verified` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `payment_verified`. Open Account → Orders for details and next payment steps if needed.”


## Status `in_progress`
### Meaning
`in_progress` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `in_progress`. Open Account → Orders for details and next payment steps if needed.”


## Status `delivered`
### Meaning
`delivered` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `delivered`. Open Account → Orders for details and next payment steps if needed.”


## Status `completed`
### Meaning
`completed` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `completed`. Open Account → Orders for details and next payment steps if needed.”


## Status `cancelled`
### Meaning
`cancelled` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `cancelled`. Open Account → Orders for details and next payment steps if needed.”


## Status `pending_review`
### Meaning
`pending_review` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `pending_review`. Open Account → Orders for details and next payment steps if needed.”


## Status `approved`
### Meaning
`approved` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `approved`. Open Account → Orders for details and next payment steps if needed.”


## Status `rejected`
### Meaning
`rejected` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `rejected`. Open Account → Orders for details and next payment steps if needed.”


## Status `awaiting_payment`
### Meaning
`awaiting_payment` is a lifecycle marker on standard or custom orders. Actors should treat UI badges as source of truth and not invent parallel meanings.
### Who cares
- Customers: track in Account.
- Experts: care when deposit unlocks Start.
- Admins: drive transitions via proofs/status tools.
### Typical previous states
- Depends on transition map enforced server-side; illegal jumps return errors.
### Typical next states
- Follow happy-path scripts in earlier chapters; reject paths return earlier states.
### Notifications
- Status changes often emit in-app (and Telegram/email when configured).
### Ask Keku phrasing
- “Your order is `awaiting_payment`. Open Account → Orders for details and next payment steps if needed.”


# Glossary (extended)


## ETB

Ethiopian Birr — display currency for prices and proofs.
### Usage in conversations
When a user mentions “ETB”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## MTO

Made-to-order — shoppable with zero finite stock reservation.
### Usage in conversations
When a user mentions “MTO”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## PDP

Product detail page at /shop/[id].
### Usage in conversations
When a user mentions “PDP”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## BFF

Next.js backend-for-frontend cookie auth layer.
### Usage in conversations
When a user mentions “BFF”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## RAG

Retrieval-augmented generation used by Ask Keku.
### Usage in conversations
When a user mentions “RAG”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## KnowledgeChunk

Indexed text + embedding row for assistant retrieval.
### Usage in conversations
When a user mentions “KnowledgeChunk”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## ORD-KEKU

Customer-facing order id prefix in the UI.
### Usage in conversations
When a user mentions “ORD-KEKU”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## FIFO

Queue ordering concept for expert workload estimates.
### Usage in conversations
When a user mentions “FIFO”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Placeholder email

offline.kekucraft.local addresses that never receive mail.
### Usage in conversations
When a user mentions “Placeholder email”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Impersonation

Super-admin support mode acting as another user.
### Usage in conversations
When a user mentions “Impersonation”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Automatic sale

Percent discount without coupon codes.
### Usage in conversations
When a user mentions “Automatic sale”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Deposit floor

50% of total/quote required before production.
### Usage in conversations
When a user mentions “Deposit floor”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Proof

Screenshot/receipt upload evidencing offline payment.
### Usage in conversations
When a user mentions “Proof”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Custom commission

Bespoke crochet request with quote confirmation.
### Usage in conversations
When a user mentions “Custom commission”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Studio Desk

Admin console under /admin.
### Usage in conversations
When a user mentions “Studio Desk”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Expert desk

Artisan console under /expert.
### Usage in conversations
When a user mentions “Expert desk”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Seed users

Pre-verified demo accounts from seed_users.
### Usage in conversations
When a user mentions “Seed users”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Resend

Transactional email provider for verify/reset.
### Usage in conversations
When a user mentions “Resend”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Telegram link

Optional chat_id binding for push alerts.
### Usage in conversations
When a user mentions “Telegram link”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


## Channels

Django Channels WebSocket layer for messaging.
### Usage in conversations
When a user mentions “Channels”, define it briefly, then relate it to their role’s next action.
### Related screens
- See route atlas and role deep dives earlier in this document.


# One-hundred support macros


## Support macro 001 — How do deposits work?
### Intent
User is asking: How do deposits work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 002 — Why was my payment proof rejected?
### Intent
User is asking: Why was my payment proof rejected?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 003 — When will my piece be ready?
### Intent
User is asking: When will my piece be ready?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 004 — Can I cancel?
### Intent
User is asking: Can I cancel?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 005 — How do custom orders work?
### Intent
User is asking: How do custom orders work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 006 — Where do I upload the remaining balance?
### Intent
User is asking: Where do I upload the remaining balance?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 007 — Why can’t the expert start?
### Intent
User is asking: Why can’t the expert start?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 008 — How do sales work?
### Intent
User is asking: How do sales work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 009 — How do I reset my password?
### Intent
User is asking: How do I reset my password?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 010 — How do I verify email?
### Intent
User is asking: How do I verify email?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 011 — How do I link Telegram?
### Intent
User is asking: How do I link Telegram?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 012 — Where are my messages?
### Intent
User is asking: Where are my messages?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 013 — How do I leave a review?
### Intent
User is asking: How do I leave a review?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 014 — What is MTO?
### Intent
User is asking: What is MTO?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 015 — How do I become an expert user?
### Intent
User is asking: How do I become an expert user?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 016 — How does expert pay work?
### Intent
User is asking: How does expert pay work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 017 — How do I assign an expert?
### Intent
User is asking: How do I assign an expert?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 018 — How do I create an offline order?
### Intent
User is asking: How do I create an offline order?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 019 — How do I impersonate?
### Intent
User is asking: How do I impersonate?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 020 — Why don’t I see admin?
### Intent
User is asking: Why don’t I see admin?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 021 — How do deposits work?
### Intent
User is asking: How do deposits work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 022 — Why was my payment proof rejected?
### Intent
User is asking: Why was my payment proof rejected?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 023 — When will my piece be ready?
### Intent
User is asking: When will my piece be ready?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 024 — Can I cancel?
### Intent
User is asking: Can I cancel?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 025 — How do custom orders work?
### Intent
User is asking: How do custom orders work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 026 — Where do I upload the remaining balance?
### Intent
User is asking: Where do I upload the remaining balance?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 027 — Why can’t the expert start?
### Intent
User is asking: Why can’t the expert start?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 028 — How do sales work?
### Intent
User is asking: How do sales work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 029 — How do I reset my password?
### Intent
User is asking: How do I reset my password?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 030 — How do I verify email?
### Intent
User is asking: How do I verify email?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 031 — How do I link Telegram?
### Intent
User is asking: How do I link Telegram?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 032 — Where are my messages?
### Intent
User is asking: Where are my messages?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 033 — How do I leave a review?
### Intent
User is asking: How do I leave a review?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 034 — What is MTO?
### Intent
User is asking: What is MTO?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 035 — How do I become an expert user?
### Intent
User is asking: How do I become an expert user?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 036 — How does expert pay work?
### Intent
User is asking: How does expert pay work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 037 — How do I assign an expert?
### Intent
User is asking: How do I assign an expert?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 038 — How do I create an offline order?
### Intent
User is asking: How do I create an offline order?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 039 — How do I impersonate?
### Intent
User is asking: How do I impersonate?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 040 — Why don’t I see admin?
### Intent
User is asking: Why don’t I see admin?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 041 — How do deposits work?
### Intent
User is asking: How do deposits work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 042 — Why was my payment proof rejected?
### Intent
User is asking: Why was my payment proof rejected?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 043 — When will my piece be ready?
### Intent
User is asking: When will my piece be ready?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 044 — Can I cancel?
### Intent
User is asking: Can I cancel?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 045 — How do custom orders work?
### Intent
User is asking: How do custom orders work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 046 — Where do I upload the remaining balance?
### Intent
User is asking: Where do I upload the remaining balance?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 047 — Why can’t the expert start?
### Intent
User is asking: Why can’t the expert start?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 048 — How do sales work?
### Intent
User is asking: How do sales work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 049 — How do I reset my password?
### Intent
User is asking: How do I reset my password?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 050 — How do I verify email?
### Intent
User is asking: How do I verify email?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 051 — How do I link Telegram?
### Intent
User is asking: How do I link Telegram?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 052 — Where are my messages?
### Intent
User is asking: Where are my messages?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 053 — How do I leave a review?
### Intent
User is asking: How do I leave a review?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 054 — What is MTO?
### Intent
User is asking: What is MTO?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 055 — How do I become an expert user?
### Intent
User is asking: How do I become an expert user?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 056 — How does expert pay work?
### Intent
User is asking: How does expert pay work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 057 — How do I assign an expert?
### Intent
User is asking: How do I assign an expert?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 058 — How do I create an offline order?
### Intent
User is asking: How do I create an offline order?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 059 — How do I impersonate?
### Intent
User is asking: How do I impersonate?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 060 — Why don’t I see admin?
### Intent
User is asking: Why don’t I see admin?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 061 — How do deposits work?
### Intent
User is asking: How do deposits work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 062 — Why was my payment proof rejected?
### Intent
User is asking: Why was my payment proof rejected?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 063 — When will my piece be ready?
### Intent
User is asking: When will my piece be ready?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 064 — Can I cancel?
### Intent
User is asking: Can I cancel?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 065 — How do custom orders work?
### Intent
User is asking: How do custom orders work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 066 — Where do I upload the remaining balance?
### Intent
User is asking: Where do I upload the remaining balance?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 067 — Why can’t the expert start?
### Intent
User is asking: Why can’t the expert start?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 068 — How do sales work?
### Intent
User is asking: How do sales work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 069 — How do I reset my password?
### Intent
User is asking: How do I reset my password?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 070 — How do I verify email?
### Intent
User is asking: How do I verify email?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 071 — How do I link Telegram?
### Intent
User is asking: How do I link Telegram?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 072 — Where are my messages?
### Intent
User is asking: Where are my messages?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 073 — How do I leave a review?
### Intent
User is asking: How do I leave a review?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 074 — What is MTO?
### Intent
User is asking: What is MTO?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 075 — How do I become an expert user?
### Intent
User is asking: How do I become an expert user?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 076 — How does expert pay work?
### Intent
User is asking: How does expert pay work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 077 — How do I assign an expert?
### Intent
User is asking: How do I assign an expert?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 078 — How do I create an offline order?
### Intent
User is asking: How do I create an offline order?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 079 — How do I impersonate?
### Intent
User is asking: How do I impersonate?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 080 — Why don’t I see admin?
### Intent
User is asking: Why don’t I see admin?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 081 — How do deposits work?
### Intent
User is asking: How do deposits work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 082 — Why was my payment proof rejected?
### Intent
User is asking: Why was my payment proof rejected?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 083 — When will my piece be ready?
### Intent
User is asking: When will my piece be ready?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 084 — Can I cancel?
### Intent
User is asking: Can I cancel?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 085 — How do custom orders work?
### Intent
User is asking: How do custom orders work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 086 — Where do I upload the remaining balance?
### Intent
User is asking: Where do I upload the remaining balance?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 087 — Why can’t the expert start?
### Intent
User is asking: Why can’t the expert start?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 088 — How do sales work?
### Intent
User is asking: How do sales work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 089 — How do I reset my password?
### Intent
User is asking: How do I reset my password?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 090 — How do I verify email?
### Intent
User is asking: How do I verify email?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 091 — How do I link Telegram?
### Intent
User is asking: How do I link Telegram?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 092 — Where are my messages?
### Intent
User is asking: Where are my messages?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 093 — How do I leave a review?
### Intent
User is asking: How do I leave a review?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 094 — What is MTO?
### Intent
User is asking: What is MTO?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 095 — How do I become an expert user?
### Intent
User is asking: How do I become an expert user?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 096 — How does expert pay work?
### Intent
User is asking: How does expert pay work?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 097 — How do I assign an expert?
### Intent
User is asking: How do I assign an expert?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 098 — How do I create an offline order?
### Intent
User is asking: How do I create an offline order?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 099 — How do I impersonate?
### Intent
User is asking: How do I impersonate?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.


## Support macro 100 — Why don’t I see admin?
### Intent
User is asking: Why don’t I see admin?
### Suggested answer skeleton
1. Acknowledge. 2. State the governing rule (deposit/stock/role). 3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.
### Role variants
- Guest: explain publicly and invite sign-in if needed.
- Customer: deepen with account paths.
- Expert: focus on Start/Complete gates.
- Admin: focus on desk tools and verification.
### Escalate when
- Payment disputes with unclear screenshots need human admin review.
