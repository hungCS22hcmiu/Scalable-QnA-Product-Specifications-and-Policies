# `ui/` — the demo page

**Describes:** the 29 Nov 2026 rewrite ("QnA Product Platform"). **Files:** `ui/src/` (`main.jsx`, `api.js`, `layout/`,
`pages/`, `components/`, `lib/`, `brand/`, `illustrations/`, `styles/`), `ui/public/favicon.svg`. React 19, React Router
7, Vite 6, `@fontsource-variable/inter` and `lucide-react`.

## 1. Purpose

A page for the live demo that looks like a small online store while keeping the cache **observable**. It serves **no
thesis claim**; it makes the claims visible. It is never on a measured path. Two things are easy here that were hard
before: checking an answer by eye (the product page shows the specifications and policies the answer came from) and
showing invalidation live (the admin page edits one chunk and shows how many cached answers were purged).

## 2. Boundaries

- **Node is a build-time tool only.** `make ui` builds `ui/dist/`, and the **gateway serves it** (`UI_DIR`), so no Node
  process competes for memory at demo time, and the page has the same origin as `/ask` (no CORS).
- **Works offline.** The Inter font is bundled; the build has no CDN link. The illustrations and the logo are drawn for
  this project.
- It calls `/products`, `/products/{doc_id}`, `/stats`, `/ask` and `/admin/api/*`. Nothing was added to `/ask`.

## 3. Pages and files

A **hash router** (it survives copy, paste and reload in many tabs, which is how the demo is driven). Routes: `/`,
`/c/:category`, `/p/:docId`, `/admin`, `/log`.

**Shell** (`layout/`). Every page sits in it: a top bar (logo, category menu, search over product titles, the
**configuration badge**, an Admin link) and the **cache console**. The console is required by the demo contract on every
page: it polls `/stats` **once a second** and shows **generations avoided**, the **hit rate**, and the counts of
requests, model runs, Tier-1 hits, Tier-2 hits, generated answers, coalesced requests and busy (503) refusals. On wide
screens it is a right panel; on narrow ones, a bottom drawer. The badge reads `config` from `/stats`, for example
"Config 5 · support on · MIXED on"; configuration 3 with the product scope shows "3′". `lib/stats.jsx` holds the one poll.

**Home.** A hero, a strip of featured products (it scrolls by itself, stops on hover, and is off when the browser asks
for reduced motion), nine category tiles with counts, and all products with category filter chips.

**Category.** Breadcrumb, an illustration banner, the products.

**Product.** Two columns: the main column and the cache console on the right (under the main column below 900 px).
The main column, top to bottom: a compact header, then **the chat**, full width and tall (the message area is at least
60 vh and scrolls inside the card; the input stays at the bottom). Each answer shows an outcome badge (Tier 1 hit,
Tier 2 hit, Generated, Busy), the gateway's `latency_ms` and the browser's own `wallMs` side by side, a one-line **Why**,
and **Grounded in** chips. A "Details" fold holds similarity, overlap, lane, namespace and rule. A 503 shows "Busy —
refused instead of queued" and a Retry button. Below the chat are two dropdowns (`components/Disclosure.jsx`, closed
by default, controlled by the page): **Product specifications** (the chunks) and **Policy documents** (the category's
return and warranty documents, told apart by the doc-ID prefix). Every chunk has `id={chunk_id}`. Clicking a chip opens
the dropdown that holds the chunk, scrolls to it and highlights it; hovering a chip highlights the chunk if its
dropdown is already open. The chat header has an "Open session log" link that opens `#/log` in a new tab.

**Right rail.** On the product page the right column holds the product card (illustration, category, title, doc-ID with copy) above the cache console, wider (360-400 px) and sticky as one unit; Shell exposes the slot through `lib/rail.jsx` and the page portals into it. Below 1100 px the card moves to the top of the main column.

**Chat look.** A messaging layout: the user's questions are blue bubbles on the right with a time; answers are white bubbles on the left with a bot avatar, a typing indicator while waiting, and auto-scroll only when the reader is already near the bottom.

**Session log (`#/log`).** Its own page, also linked from the top bar (new tab). A full-width table, newest first:
time, product (links to its page), question, outcome, gateway ms, browser ms, similarity, why, sources. The log is kept
in `localStorage` (key `qna-session-log`, newest 500 entries), so it is shared by all tabs of the browser. The page
listens to the window `storage` event (`lib/sessionLog.js`), so a question asked in the product tab appears at once,
and "Clear log" clears it for every tab. If storage is blocked, the log works from memory for that tab only.

**Admin (`#/admin`).** The search matches a product's doc ID (case-insensitive substring; an exact pasted ID selects it
at once) or its title, and every result row shows the doc ID. A category selector edits a category's policies without
picking a product (it loads the first product of that category and uses its `policies`). The editor has two sections:
"Product specifications — affects only this product" and "Category policies — affects all N products in <category>"
(Return / Warranty, each document with its chunks). Editing a policy chunk shows a warning that it applies to every
product of the category, and the result line reads "Purged K cached answers across <category>".

**The Why line** is built in the browser from fields `/ask` already returns (`lib/why.js`), so `/ask` is unchanged:
`TIER1_HIT` is an exact repeat; `TIER2_HIT` is a similar question with the same document and supporting evidence; `MISS`
with no similarity is "nothing cached yet"; `MISS` with a similarity and no overlap is "nearest question not similar
enough"; `MISS` with a similarity and an overlap is "similar enough, but today's evidence did not support the cached
answer". The overlap only travels with a candidate that reached the similarity band, which is what fixes the cause.

**Admin.** Shows the corpus status (unchanged, or N chunks edited), the epoch and whether this configuration
invalidates. Pick a product, edit one chunk of it or of its category's policies (choose `substantive` or `cosmetic`),
and **Apply edit**: the page shows "Purged N cached answers · epoch E". **Restore** puts one chunk back, **Restore all**
puts every chunk back. A red banner shows while anything is edited. If the admin service is not running, the page says
so.

**`api.js`** keeps every call in one place. `ask()` returns `{ ok, status, body, wallMs }`; **a 503 is not an error**,
it is shown as the gateway working. The admin calls turn the gateway's 503 `admin_unavailable` into the "not running"
message.

## 4. The admin service

`python -m rag.admin` (`rag/src/rag/admin.py`), a small standard-library server on `127.0.0.1:8091`. The gateway forwards
`/admin/api/*` to it when `ADMIN_URL` is set. **`make dev` starts it only when `RUN_ID` is unset**; the service itself
refuses to start when `RUN_ID` is set. Every edit goes through `rag.edit.apply`, the project's safe edit path. The
original text and vector of a chunk are saved to `data/demo-edits/originals.json` (gitignored) **before** the first edit,
and a restore writes those saved bytes back, so the corpus is byte-identical again. "Unchanged" means the digests
computed from Redis equal the freeze's. `make demo-edits-check` fails while any edit is not restored, and `make sweep` and
`make measure` run it first.

## 5. Callers and callees

- **Built by** `make ui`; **served by** the gateway at `/` when `UI_DIR` points at `ui/dist/` (`make dev` sets it).
- **Calls** the gateway's `/products`, `/stats`, `/ask` and `/admin/api/*` ([`httpapi.md`](gateway/httpapi.md)).

## 6. Tests that pin it

None for the page itself. The endpoints it needs are tested in `httpapi/`, `catalog/` and `cmd/gateway/`, and the admin
service in `rag/tests/test_admin.py`.

## 7. Silent failures to watch

- **An empty product list** means the corpus index changed shape, not that there are no products
  ([`catalog.md`](gateway/catalog.md)).
- **A demo edit left in place** changes the frozen corpus. The red banner and `make demo-edits-check` are the guard.
- **The demo scripts still assume `dev-v0`.** `make demo` and `make demo-reset` are pinned to the retired corpus.
