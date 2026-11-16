# Terms — the `v2` policy terms (plan step 3.1)

Main session, 2026-11-15. One stating line per term, quoted; never more of a page (W1). The documents are written
from the **term table** at the end, never with these pages in context. Counts only from PQA: maker words, no
question or record text.

## The rule (fixed before any page was fetched)

`v1`'s rule (`docs/work/2026-10-20-policy-documents/evidence/sources.md`), unchanged:
- **Returns:** one retailer per department, for both sides of any split. Best Buy for a department of electronics,
  Target otherwise (design §3.4: "Target or Best Buy, as `v1`").
- **Warranty:** the return retailer if it publishes its own warranty for the department (Best Buy and Target do not);
  otherwise the maker most common among the department's 25 selected products. The maker is the Brand field, or else
  the first word of the title (`check_policies.maker_of`), case-folded; title words that are not a maker name are
  skipped (the author, 2026-10-21); ties are broken alphabetically. Counted per department. Paid protection plans
  are never used.
- **One term per document** (W6). If the maker's terms differ between the two leaves, the first leaf's term is used
  (the author agreed, 2026-11-15; `v1`'s electronics took the TV term over the headphone one).
- A department with no primary source for either term **fails** (design §3.3), and the next candidate is tried.

The makers come from the **dry draw**: `select_pqa`'s seeded draw on the pinned `v2` interim, the same draw step 4.1
writes (`evidence/scripts/dry_select.py`). Script: `evidence/scripts/makers_v2.py`.

## Makers (first six passing departments)

| Department | Top makers (count of 25) | Maker by the rule |
| :--- | :--- | :--- |
| wearables | "smart" 4, "fitness" 2 (not makers); then 19 makers at 1 each | 321OU (alphabetical first at 1) |
| cameras | Vivitar 2; then 1 each (Nikon, Pentax, Samsung, Sigma, ...) | Vivitar |
| mattresses | Zoma 5, Zinus 4, Linenspa 2 | Zoma |
| gaming | Nintendo 3, Sony Interactive Entertainment LLC 3 | Nintendo (tie, alphabetical) |
| apparel | Odema 3, adidas originals 2, ... | Odema |
| tablets | Microsoft 5, Apple 3, Amazon 3 | Microsoft |

## Failed at the terms step (2026-11-15)

- **wearables:** no warranty from 321OU found anywhere (search 2026-11-15: product listings only).
- **apparel:** no warranty from Odema found anywhere (search 2026-11-15: no page names the brand).

The author agreed (2026-11-15) to follow the rule: both are dropped, and the next candidates in §3.3's order,
`home-security` then `monitors`, are probed (plan Phase 11). An amendment ("the next maker with a page") was
offered and declined: in both departments every other maker holds one product, so the pick would be arbitrary.

## Returns (fetched 2026-11-15)

| Department | Term | URL | Stating line |
| :--- | :--- | :--- | :--- |
| cameras, gaming, tablets (and home-security, monitors if they pass) | 15 days | bestbuy.com, *Return & Exchange Policy* (`pcmcat260800050014`, read with `&intl=nosplash`; "Effective date: October 30, 2026") | The standard table's row "Most products \| 15 days \| 60 days" (columns: Standard \| members) |
| mattresses | 90 days | target.com, *What's the return policy?* (`/help/article/000061980`) | "Most unopened items sold by Target in new condition and returned within 90 days will receive a refund or exchange." |

Not used, by W7 (second conditions) or the one-term rule:
- Best Buy's holiday table (purchases Oct 30 to Dec 31 returnable until Jan. 15, 2027) and the member column (60 days).
- Best Buy "Activatable devices" (cellular tablets and wearables): 14 days and $45. A second condition (cellular).
- Best Buy's 15 % restocking fee on opened digital cameras, camera lenses, action cameras and projectors. A percent is
  not a `terms` form, so the two sides would carry the same term: by `v1`'s fallback, **no packaging split** for
  cameras (or monitors' projector leaf).
- Best Buy: opened video games "can only be exchanged for an identical item". This holds for `games`, not for
  `consoles` (the first leaf), so by the one-term rule **no packaging split** for gaming.
- Target: "Items that are opened or damaged or do not have a receipt may be denied a refund or exchange." Not a
  concrete term ("may"), so **no packaging split** for mattresses.

## Warranty (fetched 2026-11-15)

| Department | Term | URL | Stating line |
| :--- | :--- | :--- | :--- |
| cameras | 1 year | vivitar.com, *Warranty Information* (`/pages/warranty-information`) | "All our products carry a 1 year warranty from the date of purchase, no matter where it was purchased." |
| mattresses, domestic | 10 years | zomasleep.com, *Warranty Information* (`/warranty`) | "Zoma mattresses and hybrids come with a full replacement warranty for a period of TEN (10) years." |
| mattresses, international | not covered | same page | "Zoma's mattress warranty is only valid for customers within the U.S. and Canada." |
| gaming, domestic | 12 months | en-americas-support.nintendo.com, answer `15577` | "Nintendo systems carry a standard 12-month warranty" |
| gaming, international | not covered | same site, *Complete Warranty Text*, answer `50404` | "This warranty is only valid in the United States and Canada." |
| tablets | 1 year | Microsoft, *Manufacturer's Limited Hardware Warranty & Agreement*, US, purchases on or after 2024-10-01 (`download.microsoft.com/.../HW-WARR-EN-NA(05-25)v.1.pdf`, linked from the US terms page; text read locally with PDFKit) | "this Warranty lasts for one year from the date of original purchase from Microsoft or an authorized reseller" |

Notes:
- **Region splits.** Zoma and Nintendo state opposing terms on the `region` axis, with a primary source for both
  sides, so by `v1`'s rule (as `v1`'s phones) both families split. Their covered region is "the United States and
  Canada", so both documents of each pair say so; the international document names service outside that region.
- **No region split for tablets:** Microsoft says only "Warranty service may be available only in the country where
  you purchased the Microsoft Product", which is not a concrete term (`v1`'s laptops fallback). **None for cameras:**
  Vivitar covers "no matter where it was purchased".
- **Gaming, one term.** Nintendo's answer `15577` gives games and accessories "a three-month warranty", and answer
  `50404` gives them "twelve (12) months". The one-term rule takes the first leaf (`consoles`): 12 months for
  hardware, on both pages.
- **Mattresses, one term.** The `bed_frames` leaf's most common maker is Zinus (4), but the department's maker is Zoma
  (5). Zoma's own foundation has "a 1-year warranty"; the one-term rule takes the first leaf (`mattresses`): 10 years.
- Tablets: Microsoft's US terms page names the scope "Surface, Xbox, Windows 365 Link, PC accessories, HoloLens, and
  Azure Kinect DK in the United States". Two help-page URLs for the Surface FAQ served other content.

## Term table (what the documents are written from)

| `doc_id` | `condition` | `terms` |
| :--- | :--- | :--- |
| `policy-return-cameras` | — | `["15 days"]` |
| `policy-return-gaming` | — | `["15 days"]` |
| `policy-return-tablets` | — | `["15 days"]` |
| `policy-return-mattresses` | — | `["90 days"]` |
| `policy-warranty-cameras` | — | `["1 year"]` |
| `policy-warranty-mattresses-domestic` | region = domestic | `["10 years"]` |
| `policy-warranty-mattresses-international` | region = international | `["not covered"]` |
| `policy-warranty-gaming-domestic` | region = domestic | `["12 months"]` |
| `policy-warranty-gaming-international` | region = international | `["not covered"]` |
| `policy-warranty-tablets` | — | `["1 year"]` |
| `policy-return-monitors` | — | `["15 days"]` |
| `policy-warranty-monitors-domestic` | region = domestic | `["1 year"]` |
| `policy-warranty-monitors-international` | region = international | `["not covered"]` |

### `home-security` and `monitors` (after Phase 11's probe; makers from the new dry draw, 2026-11-15)

The first four departments' maker counts are unchanged by the new draw (re-run).

| Department | Top makers (count of 25) | Maker by the rule | Result |
| :--- | :--- | :--- | :--- |
| home-security | "wireless" 2 (not a maker), HDView 2; then 1 each (Arlo, Wyze Labs, Ezviz, ...) | HDView | **fails**: no primary warranty source |
| monitors | every maker at 1; "2019" is not a maker, then Acer | Acer | passes, weak source |

- **HDView:** no warranty or policy page on `hdview.us` (home page read 2026-11-15; the one product page a search
  named returns 404). The only warranty line found is on an Amazon listing, a marketplace, not the maker.
- **Acer:** `acer.com`'s US warranty pages timed out (three tries). Acer's own file on its image server,
  *Acer Limited Warranty Agreement*, Acer America, US / Canada
  (`images.acer.com/.../Acer_CONS_WTY_DOC_1_YR_MICI_US_CA_MX_LA_46_AD148_008_090514pdf`, text read locally with
  PDFKit), gives "Warranty Length/Type 1 Year Limited: Parts & Labor, Mail In or Carry In" and "This limited warranty
  is valid only in the U.S. and Canada." **Weak source, flagged** (like `v1`'s HP PDF): it covers "Acer branded
  products" in general, not monitors by name, and its file name dates it to 2014. A search summary reports a 3-year
  term for some Acer monitors from a third-party copy; not used.
- **Monitors, region split:** by the same rule as mattresses and gaming: domestic `1 year` (U.S. and Canada),
  international `not covered`.
- **Monitors' content:** the `monitors` leaf mixes computer monitors and baby monitors (by title: 43 and 30 of 77
  eligible; 8 and 5 of the 13 drawn). The selection rule is blind to it, as ADR-011 is; the data card says so.
- Returns: Best Buy, 15 days, for both (above). `video_projectors` carries the 15 % fee: no split (above).

Candidates are now used up (nine, §3.3): five new departments pass (cameras, mattresses, gaming, tablets, monitors).
By design §3.9 the main session stops and the author decides: nine departments, or another candidate.

## Breadth (the author, 2026-11-15)

8 of the 10 departments are consumer electronics (all but furniture and mattresses), and the Best Buy departments
share one return term, 15 days. Accepted as it is: the policy lane's namespace is the policy document, so a shared
term across departments creates no cross-department hit, and changing a retailer after the terms were seen would be
choosing a source for its number. ADR-035 and `data-card.md` say "10 departments, 8 of them consumer electronics".
