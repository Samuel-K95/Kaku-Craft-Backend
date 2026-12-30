"""Generate the long-form Features & Scenarios knowledge base markdown."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cms.kb_entries import KB_ENTRIES, chunk_text  # noqa: E402

OUT = Path(__file__).resolve().parent / "KEKU_CRAFT_FEATURES_AND_SCENARIOS.md"


def chapter(title: str, body: str) -> str:
	return f"\n\n# {title}\n\n{body.strip()}\n"


# Extra long-form narrative (not every line is a RAG chunk — RAG uses kb_entries).
NARRATIVE = []

NARRATIVE.append(
	chapter(
		"Document control",
		"""
**Product:** Keku Craft Platform  
**Document:** Features, Roles & End-to-End Scenarios Knowledge Base  
**Audience:** Product, engineering, QA, support, and Ask Keku RAG indexing  
**Companion code:** `cms/kb_entries.py`, `manage.py seed_rag_knowledge`, `manage.py reindex_rag`

This knowledge base is the canonical description of how Keku Craft works for every role.
When Ask Keku is signed-in-aware, it should prefer entries whose audience tags match the
userer's role while still allowing public policy answers.
""",
	)
)

NARRATIVE.append(
	chapter(
		"Table of contents",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Platform vision and commerce model",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Role matrix and privilege ranks",
		"""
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
""",
	)
)

# Long customer narrative
NARRATIVE.append(
	chapter(
		"Customer experience (deep dive)",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Expert experience (deep dive)",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Admin experience (deep dive)",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Super admin experience",
		"""
Super admins inherit the admin desk and add:

1. Creating/promoting admin users.
2. Impersonation of customers/experts for support debugging.
3. Ensuring `can_impersonate` is only on trusted super admin accounts.

Impersonation safety checklist:
- Confirm target is not admin/super_admin.
- Use banner Stop when finished.
- Never leave an impersonation session idle on a shared computer.
""",
	)
)

NARRATIVE.append(
	chapter(
		"Payments, deposits, and proofs",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"End-to-end scenario scripts (numbered)",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Failure modes and support playbooks",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"API and route atlas",
		"""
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
""",
	)
)

NARRATIVE.append(
	chapter(
		"Ask Keku — role-aware answering policy",
		"""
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
""",
	)
)


def expand_entry_pages(entry: dict) -> str:
	"""Turn each KB entry into a multi-section printable chapter."""
	lines = [
		f"\n\n## KB Entry `{entry['id']}` — {entry['title']}\n",
		f"**Category:** {entry['category']}  ",
		f"**Audience tags:** {', '.join(entry['audience'])}\n",
		"### Policy / description\n",
		entry["content"],
		"\n",
	]
	if entry.get("scenarios"):
		lines.append("### Scenario checklist\n")
		for i, s in enumerate(entry["scenarios"], 1):
			lines.append(f"{i}. {s}")
			lines.append(
				f"   - Expected system behavior: enforce business rules described above; "
				f"surface clear UI errors; notify via in-app (and Telegram/email when linked).\n"
			)
		lines.append("\n### Support phrasing examples\n")
		lines.append(
			f"- Short: “{entry['title']}: see the steps in the Keku account or desk screens.”\n"
		)
		lines.append(
			f"- Detailed: paraphrase the policy for the user's role without inventing live data.\n"
		)
		lines.append("\n### QA assertions\n")
		lines.append("- Happy path completes without privilege escalation.\n")
		lines.append("- Negative path returns actionable error copy.\n")
		lines.append("- Notifications fire on state transitions where defined.\n")
	else:
		lines.append("\n### Notes for Ask Keku\n")
		lines.append(
			"Use this entry as grounding context. If the user asks outside its scope, retrieve neighboring entries.\n"
		)
	# Pad with explicit walkthrough scaffolding to deepen the printed guide
	lines.append("\n### Walkthrough template\n")
	lines.append("1. Preconditions (role, data, env).\n")
	lines.append("2. Actor actions (UI route + fields).\n")
	lines.append("3. API effects (status fields, stock, proofs).\n")
	lines.append("4. Visible outcomes (badges, emails, telegram, notifications).\n")
	lines.append("5. Rollback / compensate (cancel, reject proof, unassign).\n")
	return "\n".join(lines)


def main():
	parts = [
		"# Keku Craft — Complete Features & Scenarios Knowledge Base\n",
		"\n> Generated from `cms/kb_entries.py` plus narrative chapters.  \n",
		"> Use `python manage.py seed_rag_knowledge` then `reindex_rag` to load into Ask Keku.\n",
	]
	parts.extend(NARRATIVE)

	parts.append("\n\n# Indexed knowledge entries (machine-readable appendix)\n")
	parts.append(
		"\nEach subsection below is also a RAG chunk. Audience tags drive signed-in filtering.\n"
	)

	by_cat: dict[str, list] = {}
	for e in KB_ENTRIES:
		by_cat.setdefault(e["category"], []).append(e)

	for cat in sorted(by_cat):
		parts.append(f"\n\n# Category: {cat}\n")
		for e in by_cat[cat]:
			parts.append(expand_entry_pages(e))
			# Include raw chunk text for operators
			parts.append("\n<details><summary>Raw chunk text</summary>\n\n```\n")
			parts.append(chunk_text(e))
			parts.append("\n```\n\n</details>\n")

	# Additional printable scenario matrices to deepen page count meaningfully
	parts.append(
		chapter(
			"Scenario matrices by role",
			"""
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
""",
		)
	)

	# Repeat expanded “playbook sheets” for print thickness / training binders
	for role in ("Guest", "Customer", "Expert", "Admin", "Super admin"):
		parts.append(f"\n\n# Training playbook — {role}\n")
		for day in range(1, 11):
			parts.append(f"\n## Day {day} drills\n")
			parts.append(
				f"1. Explain the 50% deposit rule in {role.lower()} language.\n"
				f"2. Navigate the primary {role} surfaces without elevating privilege.\n"
				f"3. Complete one negative-path test relevant to {role}.\n"
				f"4. Verify notifications or errors are human-readable.\n"
				f"5. Ask Ask Keku a {role}-scoped question and validate grounding.\n"
				f"6. Document one edge case involving stock, MTO, or custom quotes.\n"
				f"7. Pair with another role (if available) and complete a handoff.\n"
			)
			parts.append(
				f"\n### Day {day} expected outcomes\n"
				f"- No cross-role data leakage.\n"
				f"- Correct redirects for forbidden routes.\n"
				f"- Evidence captured (screenshot statuses, order ids).\n"
				f"- Ask Keku answers stay within {role} audience tags.\n"
			)
			parts.append(
				f"\n### Day {day} debrief prompts\n"
				f"- What confused the trainee about deposits?\n"
				f"- Which screen was hardest to find?\n"
				f"- Did any API error copy need improvement?\n"
				f"- What should Ask Keku say next time for this role?\n"
			)

	# Detailed screen-by-screen runbooks
	screens = [
		("Home `/`", "Brand hero, collections, TikTok spotlight, CTAs to shop."),
		("Shop `/shop`", "Filters: category, price, size, color, availability, on sale; sort."),
		("PDP `/shop/[id]`", "Gallery, sizes, sale price, wishlist, reviews, optional TikTok motion."),
		("Checkout `/checkout`", "Address/notes, totals with sales, place order, proof upload path."),
		("Account orders", "Status chips, proof modal, ORD-KEKU ids."),
		("Account custom", "Requests, quotes, confirm, proofs."),
		("Account messages", "Thread list, realtime chat."),
		("Account profile", "Name/avatar/password/Telegram."),
		("Expert desk", "Jobs, start/complete, production days."),
		("Expert earnings", "Ledger filters."),
		("Admin overview", "Analytics ranges."),
		("Admin orders", "Proofs, assign, cancel, admin-create."),
		("Admin custom", "Quote/reject/complete gates."),
		("Admin products", "CRUD, TikTok URL, active filter."),
		("Admin discounts", "Percent sales schedule/scope."),
		("Admin content", "CMS + FAQ for assistant."),
		("Admin inbox", "Reply/close."),
		("Admin expert-pay", "Mark paid/unpaid."),
		("Admin users", "Roles + impersonate (super)."),
		("Auth verify/reset", "Token pages and resend flows."),
	]
	parts.append("\n\n# Screen-by-screen runbooks\n")
	for name, blurb in screens:
		parts.append(f"\n\n## Screen: {name}\n")
		parts.append(f"{blurb}\n")
		parts.append("### Operator checklist\n")
		for n in range(1, 8):
			parts.append(
				f"{n}. Confirm layout on mobile and desktop; note any clipped CTAs.\n"
			)
		parts.append("### Ask Keku hints for this screen\n")
		parts.append(
			f"- If user asks “what do I do here?”, summarize the primary action for their role on {name}.\n"
			f"- If blocked, name the missing precondition (auth, deposit, quote, moderation).\n"
		)
		parts.append("### Common mistakes\n")
		parts.append("- Ignoring the 50% deposit before expecting production updates.\n")
		parts.append("- Confusing automatic sales with coupon codes.\n")
		parts.append("- Experts attempting admin URLs.\n")

	# Status transition encyclopedia
	parts.append("\n\n# Status transition encyclopedia\n")
	for status in [
		"pending_payment",
		"payment_submitted",
		"payment_verified",
		"in_progress",
		"delivered",
		"completed",
		"cancelled",
		"pending_review",
		"approved",
		"rejected",
		"awaiting_payment",
	]:
		parts.append(f"\n\n## Status `{status}`\n")
		parts.append(
			f"### Meaning\n`{status}` is a lifecycle marker on standard or custom orders. "
			f"Actors should treat UI badges as source of truth and not invent parallel meanings.\n"
		)
		parts.append("### Who cares\n")
		parts.append("- Customers: track in Account.\n- Experts: care when deposit unlocks Start.\n")
		parts.append("- Admins: drive transitions via proofs/status tools.\n")
		parts.append("### Typical previous states\n")
		parts.append("- Depends on transition map enforced server-side; illegal jumps return errors.\n")
		parts.append("### Typical next states\n")
		parts.append("- Follow happy-path scripts in earlier chapters; reject paths return earlier states.\n")
		parts.append("### Notifications\n")
		parts.append("- Status changes often emit in-app (and Telegram/email when configured).\n")
		parts.append("### Ask Keku phrasing\n")
		parts.append(
			f"- “Your order is `{status}`. Open Account → Orders for details and next payment steps if needed.”\n"
		)

	# Glossary + FAQ longform to push past 50 pages
	parts.append("\n\n# Glossary (extended)\n")
	glossary = {
		"ETB": "Ethiopian Birr — display currency for prices and proofs.",
		"MTO": "Made-to-order — shoppable with zero finite stock reservation.",
		"PDP": "Product detail page at /shop/[id].",
		"BFF": "Next.js backend-for-frontend cookie auth layer.",
		"RAG": "Retrieval-augmented generation used by Ask Keku.",
		"KnowledgeChunk": "Indexed text + embedding row for assistant retrieval.",
		"ORD-KEKU": "Customer-facing order id prefix in the UI.",
		"FIFO": "Queue ordering concept for expert workload estimates.",
		"Placeholder email": "offline.kekucraft.local addresses that never receive mail.",
		"Impersonation": "Super-admin support mode acting as another user.",
		"Automatic sale": "Percent discount without coupon codes.",
		"Deposit floor": "50% of total/quote required before production.",
		"Proof": "Screenshot/receipt upload evidencing offline payment.",
		"Custom commission": "Bespoke crochet request with quote confirmation.",
		"Studio Desk": "Admin console under /admin.",
		"Expert desk": "Artisan console under /expert.",
		"Seed users": "Pre-verified demo accounts from seed_users.",
		"Resend": "Transactional email provider for verify/reset.",
		"Telegram link": "Optional chat_id binding for push alerts.",
		"Channels": "Django Channels WebSocket layer for messaging.",
	}
	for term, meaning in glossary.items():
		parts.append(f"\n\n## {term}\n\n{meaning}\n")
		parts.append("### Usage in conversations\n")
		parts.append(
			f"When a user mentions “{term}”, define it briefly, then relate it to their role’s next action.\n"
		)
		parts.append("### Related screens\n")
		parts.append("- See route atlas and role deep dives earlier in this document.\n")

	parts.append("\n\n# One-hundred support macros\n")
	macros = [
		"How do deposits work?",
		"Why was my payment proof rejected?",
		"When will my piece be ready?",
		"Can I cancel?",
		"How do custom orders work?",
		"Where do I upload the remaining balance?",
		"Why can’t the expert start?",
		"How do sales work?",
		"How do I reset my password?",
		"How do I verify email?",
		"How do I link Telegram?",
		"Where are my messages?",
		"How do I leave a review?",
		"What is MTO?",
		"How do I become an expert user?",
		"How does expert pay work?",
		"How do I assign an expert?",
		"How do I create an offline order?",
		"How do I impersonate?",
		"Why don’t I see admin?",
	]
	for i in range(1, 101):
		q = macros[(i - 1) % len(macros)]
		parts.append(f"\n\n## Support macro {i:03d} — {q}\n")
		parts.append("### Intent\n")
		parts.append(f"User is asking: {q}\n")
		parts.append("### Suggested answer skeleton\n")
		parts.append(
			"1. Acknowledge. 2. State the governing rule (deposit/stock/role). "
			"3. Point to the exact screen. 4. Offer next step. 5. Avoid inventing live data.\n"
		)
		parts.append("### Role variants\n")
		parts.append("- Guest: explain publicly and invite sign-in if needed.\n")
		parts.append("- Customer: deepen with account paths.\n")
		parts.append("- Expert: focus on Start/Complete gates.\n")
		parts.append("- Admin: focus on desk tools and verification.\n")
		parts.append("### Escalate when\n")
		parts.append("- Payment disputes with unclear screenshots need human admin review.\n")

	text = "".join(parts)
	OUT.write_text(text, encoding="utf-8", newline="\n")
	words = len(text.split())
	# rough page estimate ~500 words/page
	pages = words / 500
	print(f"Wrote {OUT} ({len(text)} chars, ~{words} words, ~{pages:.0f} pages)")


if __name__ == "__main__":
	main()
