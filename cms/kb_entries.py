"""
Role-tagged knowledge base entries for Keku Craft.

Each entry becomes:
- A section in docs/KEKU_CRAFT_FEATURES_AND_SCENARIOS.md
- A KnowledgeChunk (source_type=cms, source_id=kb:<id>) via seed_rag_knowledge

audience tags: public | customer | expert | admin | super_admin | all
"""

from __future__ import annotations

# Audience constants
PUBLIC = "public"
CUSTOMER = "customer"
EXPERT = "expert"
ADMIN = "admin"
SUPER = "super_admin"
ALL = "all"

KB_ENTRIES: list[dict] = []


def _e(
	id: str,
	title: str,
	content: str,
	*,
	audience: list[str],
	category: str,
	scenarios: list[str] | None = None,
):
	KB_ENTRIES.append(
		{
			"id": id,
			"title": title,
			"content": content.strip(),
			"audience": audience,
			"category": category,
			"scenarios": scenarios or [],
		}
	)


# ---------------------------------------------------------------------------
# Platform foundations
# ---------------------------------------------------------------------------
_e(
	"platform-overview",
	"What is Keku Craft?",
	"""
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
""",
	audience=[ALL, PUBLIC, CUSTOMER, EXPERT, ADMIN, SUPER],
	category="platform",
	scenarios=[
		"Visitor lands on home and opens Shop.",
		"Customer places an order and uploads a Telebirr deposit screenshot.",
		"Admin approves deposit and assigns an expert.",
		"Expert starts and completes the job; admin marks expert fee paid.",
	],
)

_e(
	"business-deposit-rule",
	"The 50% deposit rule",
	"""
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
""",
	audience=[PUBLIC, CUSTOMER, EXPERT, ADMIN, SUPER],
	category="payments",
	scenarios=[
		"Customer tries to upload a deposit of 40% → rejected.",
		"Customer uploads 50%+ → status payment_submitted → admin approves → production unlocked.",
		"Expert tries Start on unpaid assignment → blocked until deposit approved.",
	],
)

_e(
	"business-stock-mto",
	"Stock reservation and made-to-order (MTO)",
	"""
In-stock products with finite stock_quantity > 0: stock is reserved (decremented) when the customer
successfully creates a standard order at checkout. If the order is cancelled before completion,
reserved stock is restored when stock_adjusted applies.

Made-to-order / out of stock: products with stock_quantity = 0 (or status out_of_stock) remain
shoppable. Checkout does not take finite inventory for those lines. Production days indicate
expected making time.

Clothing categories may require a size when size variants exist. Cart lines are unique per
(product, size).
""",
	audience=[PUBLIC, CUSTOMER, ADMIN, SUPER],
	category="catalog",
	scenarios=[
		"Buy 2 in-stock scarves → stock drops by 2 at order create.",
		"Admin cancels order → stock restored.",
		"Add MTO cardigan with stock 0 → order still places; no finite stock taken.",
	],
)

_e(
	"business-automatic-sales",
	"Automatic percent sales (no coupon codes)",
	"""
Discounts are automatic percent sales configured by admins — not promo codes typed at checkout.
A running sale can apply to all products, specific products, or categories. Highest percent wins;
ties break by soonest end date. Maximum discount percent is 99%.

Sale prices appear on the shop, PDP, cart, wishlist, and checkout automatically when a sale
is active (scheduled window + not paused).
""",
	audience=[PUBLIC, CUSTOMER, ADMIN, SUPER],
	category="discounts",
	scenarios=[
		"Admin schedules 20% off cardigans for a weekend → PDP shows sale price.",
		"Customer checks out during sale → line items snapshot discounted unit price.",
	],
)

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
_e(
	"auth-signup-verify",
	"Customer signup and email verification",
	"""
Public self-registration creates a customer account with email_verified=false and does NOT
sign the user in. Keku sends a 6-digit verification code by email (Resend when configured; console in DEBUG).
The customer enters that code on /verify-email. The code expires in 15 minutes.

After verification, the customer can sign in. Sign-in while unverified returns email_not_verified.
Users can resend a new code from the sign-in screen or the verify-email page.

Staff/admin-created accounts and seed users are email_verified=true immediately.
Password reset tokens expire in 1 hour; confirming a reset also marks email verified.
""",
	audience=[PUBLIC, CUSTOMER, ADMIN, SUPER],
	category="auth",
	scenarios=[
		"Register → enter the 6-digit code → Sign in succeeds.",
		"Unverified user tries Sign in → blocked with Resend CTA.",
		"Forgot password → email link → set new password → Sign in.",
	],
)

_e(
	"auth-session-cookies",
	"How sessions work (cookie BFF)",
	"""
The Next.js frontend stores JWTs in httpOnly cookies (not localStorage). Browser calls go to
Next BFF routes (/api/auth/*, /api/backend/...), which talk to Django. Access tokens refresh
via /api/auth/refresh. WebSocket chat uses /api/auth/ws-ticket then keku-jwt subprotocol.

After login, customers land on / by default; admins → /admin; experts → /expert; ?next= is honored
when allowed for the role.
""",
	audience=[PUBLIC, CUSTOMER, EXPERT, ADMIN, SUPER],
	category="auth",
)

# ---------------------------------------------------------------------------
# Guest / public
# ---------------------------------------------------------------------------
_e(
	"guest-browse",
	"What guests can do without signing in",
	"""
Guests can:
- View Home, About, Contact, Shop, and product detail pages.
- Read published CMS content and approved product reviews.
- Ask the Ask Keku assistant (public knowledge only).
- Build a guest cart in local storage (keku_guest_cart_v1); checkout requires sign-in.

Guests cannot access /account, /checkout, /admin, or /expert (redirect to sign-in).
Custom commission submit from Contact requires authentication.
""",
	audience=[PUBLIC, CUSTOMER],
	category="guest",
	scenarios=[
		"Browse shop filters (category, price, color, size, on sale) as guest.",
		"Open PDP with TikTok video when product has social_links.tiktok.",
		"Add to guest cart → go to checkout → prompted to sign in → cart merges after login.",
	],
)

# ---------------------------------------------------------------------------
# Customer journeys
# ---------------------------------------------------------------------------
_e(
	"customer-account-tabs",
	"Customer account areas",
	"""
Route: /account with tabs:
- orders — standard orders, status, payment proofs
- custom — custom crochet requests and quotes
- wishlist — saved products
- messages — support / order-linked inbox
- profile — name, avatar, password, Telegram link

Customers edit profile via PATCH /api/users/profile/edit/ and change password via
POST /api/users/profile/change-password/.
""",
	audience=[CUSTOMER, ADMIN],
	category="customer",
)

_e(
	"customer-checkout-happy-path",
	"Customer standard order happy path",
	"""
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
""",
	audience=[CUSTOMER, ADMIN, EXPERT],
	category="customer",
	scenarios=[
		"Mixed cart (in-stock + MTO) checkout succeeds.",
		"Deposit 49% rejected; 50% accepted.",
		"After completion, review form appears on PDP for that product.",
	],
)

_e(
	"customer-custom-order-path",
	"Customer custom crochet commission path",
	"""
1. From Contact or account Custom tab, submit description + reference image.
2. Status pending_review.
3. Admin approves and sets quoted price (or rejects).
4. Customer confirms quote → awaiting_payment.
5. Customer uploads deposit ≥ 50% of quote.
6. Admin approves → in_progress (production).
7. Customer pays remaining → admin completes only when fully paid.

Custom statuses: pending_review → approved/rejected → awaiting_payment → payment_submitted →
in_progress → completed.
""",
	audience=[CUSTOMER, ADMIN],
	category="customer",
)

_e(
	"customer-messaging",
	"Customer messaging",
	"""
Customers open /account?tab=messages. Conversations may link to a standard order, a custom order,
or general support. Real-time updates use WebSockets. Closed conversations cannot accept new
messages. Customers cannot close threads — admins can.
""",
	audience=[CUSTOMER, ADMIN],
	category="messaging",
)

_e(
	"customer-telegram",
	"Linking Telegram for alerts",
	"""
In account Profile, customers fetch a Telegram deep link (GET /api/notifications/telegram/link/).
Opening https://t.me/<bot>?start=<token> and tapping Start links the chat. Linked customers
receive Telegram copies of order placement, payment, order status, item making/finished,
custom quote, and message alerts. The same alerts appear in the in-app notification menu.
DELETE the link to disconnect.
""",
	audience=[CUSTOMER],
	category="notifications",
)

_e(
	"customer-wishlist-reviews",
	"Wishlist and reviews for customers",
	"""
Wishlist: heart on PDP or account Wishlist tab; unique per user–product.
Reviews: only after a completed order containing that product; one review per user/product/order;
starts awaiting moderation (not public until admin approves). Flagged/unapproved reviews are
hidden from guests.
""",
	audience=[CUSTOMER, ADMIN, PUBLIC],
	category="customer",
)

# ---------------------------------------------------------------------------
# Expert
# ---------------------------------------------------------------------------
_e(
	"expert-desk",
	"Expert desk responsibilities",
	"""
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
""",
	audience=[EXPERT, ADMIN, SUPER],
	category="expert",
	scenarios=[
		"Unpaid assignment → Start fails with clear message.",
		"After deposit approve → Start works → Complete → appears in earnings as due.",
	],
)

_e(
	"expert-payouts",
	"Expert payout statuses",
	"""
Expert fee is set by admins on order lines. After the expert completes the job, payout can become
due. Admin marks paid from /admin/expert-pay (method/note) or marks unpaid to reverse.
Statuses include unset, pending, due, paid. Experts only see their own ledger.
""",
	audience=[EXPERT, ADMIN, SUPER],
	category="expert",
)

# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
_e(
	"admin-overview",
	"Admin Studio Desk overview",
	"""
Admins use /admin (overview at /admin/overview) for analytics: weekly/monthly/yearly/custom
ranges with totals, timeseries, popular products, and pending custom orders
(GET /api/cms/analytics/).

Admin sidebar areas: Overview, Users, Products, Orders, Expert Pay, Custom Orders, Reviews,
Inbox, Content, Discounts. Sign out is pinned in the sidebar footer.
""",
	audience=[ADMIN, SUPER],
	category="admin",
)

_e(
	"admin-orders-proofs",
	"Admin order and payment proof handling",
	"""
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
""",
	audience=[ADMIN, SUPER],
	category="admin",
	scenarios=[
		"Reject blurry proof → customer re-uploads.",
		"Approve deposit → assign expert → expert can Start.",
		"Cancel unpaid order → stock restored for inventory lines.",
	],
)

_e(
	"admin-custom-moderation",
	"Admin custom order moderation",
	"""
On /admin/custom-orders: approve with quote, reject, review proofs, update status.
Complete is blocked if remaining balance > 0. In progress requires deposit floor.
""",
	audience=[ADMIN, SUPER],
	category="admin",
)

_e(
	"admin-catalog",
	"Admin products and categories",
	"""
/admin/products supports create/edit with stock, production_days, colors (hex), optional TikTok
URL (social_links.tiktok), images, active/inactive filter. Categories have dedicated create/edit
pages. Inactive products are hidden from the public shop but visible to admins.
""",
	audience=[ADMIN, SUPER],
	category="admin",
)

_e(
	"admin-discounts-cms-inbox",
	"Admin discounts, CMS, reviews, inbox",
	"""
Discounts (/admin/discounts): automatic % sales, schedule windows, product/category/all scope,
pause/resume. Max 99%. No coupon codes.

Content (/admin/content): CMS sections (hero, about, contact, banners, FAQ entries for assistant).
Reviews (/admin/reviews): approve or flag.
Inbox (/admin/inbox): reply and close customer conversations.
""",
	audience=[ADMIN, SUPER],
	category="admin",
)

_e(
	"admin-users",
	"Admin user management",
	"""
/admin/users lists users with search/role filters. Role rank:
customer < expert < admin < super_admin.

Admins may create/manage customer and expert accounts. They cannot assign admin roles or modify
equal/higher privilege users. Only super_admin assigns admin roles. Staff-created users are
email verified. Offline walk-in customers may receive placeholder emails @offline.kekucraft.local
(no mail delivered).
""",
	audience=[ADMIN, SUPER],
	category="admin",
)

# ---------------------------------------------------------------------------
# Super admin
# ---------------------------------------------------------------------------
_e(
	"super-impersonation",
	"Super admin impersonation",
	"""
Super admins with can_impersonate=True can impersonate customers or experts from Users.
They cannot impersonate themselves, other admins/super_admins, or any account with
can_impersonate. JWT includes impersonator_id; UI shows a banner with Stop impersonation.
Cookies swap cleanly on stop.
""",
	audience=[SUPER, ADMIN],
	category="super_admin",
	scenarios=[
		"Impersonate customer → place test order path → Stop → back to super admin.",
		"Attempt to impersonate admin → blocked.",
	],
)

# ---------------------------------------------------------------------------
# Assistant / RAG meta (for signed-in behavior notes)
# ---------------------------------------------------------------------------
_e(
	"assistant-behavior-public",
	"Ask Keku behavior for guests",
	"""
When the user is not signed in, Ask Keku answers from public knowledge: shop policies, deposits,
shipping expectations, custom order overview, how to register, and public product FAQ content.
It must not reveal admin tools, expert fees, other customers' orders, or internal analytics.
""",
	audience=[PUBLIC, ALL],
	category="assistant",
)

_e(
	"assistant-behavior-customer",
	"Ask Keku behavior for signed-in customers",
	"""
When the signed-in role is customer, Ask Keku should prioritize customer journeys: account tabs,
how to upload proofs, where to track orders/customs, wishlist, messaging, Telegram linking,
reviews after completion, and checkout/deposit rules. Still never invent order-specific status
unless grounded in provided context; guide them to Account → Orders for live status.
""",
	audience=[CUSTOMER, ALL],
	category="assistant",
)

_e(
	"assistant-behavior-expert",
	"Ask Keku behavior for signed-in experts",
	"""
When the signed-in role is expert, Ask Keku should explain the expert desk: job queue, Start
requirements (50% deposit), Complete, production days, and earnings ledger. Do not expose
admin-only discount/CMS controls or other experts' fees.
""",
	audience=[EXPERT, ALL],
	category="assistant",
)

_e(
	"assistant-behavior-admin",
	"Ask Keku behavior for signed-in admins",
	"""
When the signed-in role is admin or super_admin, Ask Keku may explain Studio Desk workflows:
proof review, expert assign/pay, custom quotes, catalog, CMS, discounts, inbox, analytics,
and (for super_admin) impersonation rules. Still refuse to fabricate private customer PII
or live analytics numbers; point to the relevant /admin screens.
""",
	audience=[ADMIN, SUPER, ALL],
	category="assistant",
)

# ---------------------------------------------------------------------------
# Notifications events
# ---------------------------------------------------------------------------
_e(
	"notifications-events",
	"In-app notification events",
	"""
Typical events: order_placed, payment_proof_uploaded, payment_verified, payment_rejected,
order_status_updated, item_production_started, item_production_completed,
custom_order_created/approved/rejected, custom payment events including rejection,
custom_order_status_updated, new_message. Linked Telegram chats receive the same customer
alerts. Users mark one or all as read from the notification menu.
""",
	audience=[CUSTOMER, ADMIN, SUPER],
	category="notifications",
)

# ---------------------------------------------------------------------------
# Route cheat sheets
# ---------------------------------------------------------------------------
_e(
	"routes-public",
	"Public frontend routes",
	"""
/ — Home landing
/about — About studio
/contact — Contact + custom CTA
/shop — Catalog
/shop/[id] — Product detail (reviews, optional TikTok)
/register /signin /verify-email /forgot-password /reset-password — Auth
""",
	audience=[PUBLIC, CUSTOMER, ALL],
	category="routes",
)

_e(
	"routes-customer",
	"Customer frontend routes",
	"""
/checkout — Place standard order
/account?tab=orders|custom|wishlist|messages|profile — Account shell
""",
	audience=[CUSTOMER, ALL],
	category="routes",
)

_e(
	"routes-expert",
	"Expert frontend routes",
	"""
/expert — Job queue (start/complete)
/expert/earnings — Payout ledger
""",
	audience=[EXPERT, ADMIN, SUPER, ALL],
	category="routes",
)

_e(
	"routes-admin",
	"Admin frontend routes",
	"""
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
""",
	audience=[ADMIN, SUPER, ALL],
	category="routes",
)

_e(
	"seed-accounts",
	"Seeded demo accounts",
	"""
After python manage.py seed_users (development):
- customer@kekucraft.com / KekuCustomer2024!
- expert@kekucraft.com / KekuExpert2024!
- admin@kekucraft.com / KekuAdmin2024!
- superadmin@kekucraft.com / KekuSuperAdmin2024!

These accounts are pre-verified (no verification code required).
""",
	audience=[ADMIN, SUPER, EXPERT, CUSTOMER, ALL],
	category="ops",
)


def entries_for_audience(role: str | None) -> list[dict]:
	"""Filter KB entries visible to a role (None = public/guest)."""
	if not role:
		tags = {PUBLIC, ALL}
	elif role == SUPER:
		tags = {PUBLIC, CUSTOMER, EXPERT, ADMIN, SUPER, ALL}
	elif role == ADMIN:
		tags = {PUBLIC, CUSTOMER, EXPERT, ADMIN, ALL}
	elif role == EXPERT:
		tags = {PUBLIC, EXPERT, ALL}
	elif role == CUSTOMER:
		tags = {PUBLIC, CUSTOMER, ALL}
	else:
		tags = {PUBLIC, ALL}
	return [e for e in KB_ENTRIES if tags.intersection(e["audience"])]


def chunk_text(entry: dict) -> str:
	parts = [
		f"Title: {entry['title']}",
		f"Category: {entry['category']}",
		f"Audience: {', '.join(entry['audience'])}",
		"",
		entry["content"],
	]
	if entry.get("scenarios"):
		parts.append("")
		parts.append("Scenarios:")
		for i, s in enumerate(entry["scenarios"], 1):
			parts.append(f"{i}. {s}")
	return "\n".join(parts)
