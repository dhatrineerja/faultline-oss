# Faultline front end: fonts, colours, cards and pages

*The menu and pages were reorganised on 26 December 2026 around who visits and why: see [usability-plan.md](usability-plan.md). The colours and fonts below still apply.*

Status: plan only (15 December 2026). Nothing in `dashboard/` has been restyled yet. Palette source: the owner's inspiration image (Vanilla Cream, Buttercream, Powder Blue, Walnut Brown).

## 1. Look and feel in one line

Warm paper, brown ink, cool blue for data. Calm and readable, nothing alarming: the site talks about packages that "need support", never about people, so the colours avoid warning-red everywhere except one muted brick tone used for low scores.

## 2. Fonts (modern geometric)

| Role | Font | Weights | Why |
| --- | --- | --- | --- |
| Headings, card titles, big numbers, nav, buttons, chart titles | **Poppins** | 600 (headings), 500 (labels) | The geometric face in the inspiration image; strong round shapes work for short text |
| Body text, tables, chart labels, form fields | **DM Sans** | 400 body, 500 table headers, 700 for bold | Geometric but lower contrast and more legible at 14 to 16 px; has tabular figures for number columns |
| Code, package names in running text, formula | **JetBrains Mono** (fallback: system mono) | 400 | Distinguishes package names such as `a2a-sdk` from prose |

Rules:
- Load fonts from our own files (the `@fontsource` packages), not from Google's servers, so visitors' browsers make no third-party requests.
- Numbers in tables and cards use `font-variant-numeric: tabular-nums` so columns line up.
- Fallback stack: `"DM Sans", "Segoe UI", system-ui, sans-serif` and `"Poppins", "Segoe UI", system-ui, sans-serif`.

Type scale (desktop / mobile):

| Element | Font | Size and weight | Colour |
| --- | --- | --- | --- |
| Page title (H1) | Poppins | 36 / 28 px, 600, line height 1.15 | Ink |
| Section heading (H2) | Poppins | 24 / 20 px, 600 | Ink |
| Card title (H3) | Poppins | 18 px, 500 | Ink |
| Big number (stat card) | Poppins | 44 / 34 px, 600 | Walnut |
| Stat label | DM Sans | 14 px, 500, uppercase, letter spacing .06em | Muted |
| Body | DM Sans | 16 px, 400, line height 1.55 | Ink |
| Table header | DM Sans | 13 px, 500, uppercase | Muted |
| Table cell | DM Sans | 15 px, 400 | Ink |
| Caption, source line, footnote | DM Sans | 13 px | Muted |
| Nav link | Poppins | 15 px, 500 | Walnut; Deep blue on hover |
| Button | Poppins | 15 px, 500 | Vanilla text on Walnut |

## 3. Colour tokens

The four inspiration colours are kept exactly. The extra tones are derived from them and exist because the four alone cannot give readable small text or a data scale. Contrast ratios were measured (WCAG AA needs 4.5 for body text, 3 for large text and graphics).

| Token | Hex | Where it is used | Contrast notes |
| --- | --- | --- | --- |
| **Vanilla Cream** | `#FFF8E2` | Page background | Walnut on it: 8.4 |
| **Buttercream** | `#FFEFB9` | Highlight band, selected row, active tab, callout background | Walnut on it: 7.8 |
| **Powder Blue** | `#BCD1DE` | Card header strips, stat cards, chart fills, table zebra, tags | Walnut on it: 5.7. Never used as text on cream (1.5) |
| **Walnut Brown** | `#5E442E` | Primary text for headings and nav, buttons, footer background | Vanilla on it: 8.4 |
| Ink (derived) | `#3A2A1B` | Body text | On cream 13.0 |
| Muted (derived) | `#7A6350` | Labels, captions, table headers | On cream 5.3 |
| Panel (derived) | `#FFFBEE` | Card body background (lighter than the page so cards lift) | n/a |
| Line (derived) | `#E6DCC0` | Borders, table rules (decorative only) | n/a |
| Deep blue (derived) | `#3F6E8C` | Links, chart lines, the "healthy" end of the score scale | On cream 5.2 |
| Brick (derived) | `#A8452E` | The "needs support" end of the score scale, error states | On cream 5.6 |
| Moss (derived) | `#5F7A4B` | "Passing" or "OK" text on the status page | On cream 4.5 |

Rules:
- Text is always Ink, Walnut, Muted, Deep blue or Brick. Buttercream, Powder Blue and gold-type colours are never text colours.
- Status is never shown by colour alone: every colour-coded value also has a word or icon (for example "Scored", "Dormant").
- One light theme at launch. The dark-mode switcher is turned off (`appearance.switcher: false`); a Walnut-based dark theme can be added later.

## 4. Colour per element

| Element | Background | Text | Border or accent |
| --- | --- | --- | --- |
| Page | Vanilla | Ink | none |
| Top bar | Vanilla | Walnut (logo and nav) | 1 px Line underneath |
| Hero band (home) | Buttercream | Walnut heading, Ink body | none |
| Stat card | Powder Blue | Walnut number, Muted label | none |
| Content card | Panel | Ink | 1 px Line, 12 px radius |
| Card header strip | Powder Blue | Walnut, Poppins 500 | none |
| Callout ("how to read this") | Buttercream | Ink | 4 px Walnut left edge |
| Table | Panel | Ink | Header row Powder Blue with Walnut text, rules in Line, zebra rows Vanilla |
| Selected or hovered row | Buttercream | Ink | none |
| Link | none | Deep blue, underlined | Walnut on hover |
| Primary button | Walnut | Vanilla | none; hover Ink |
| Secondary button | Powder Blue | Walnut | none |
| Tag: "Scored" | Powder Blue | Walnut | none |
| Tag: "Dormant" | Buttercream | Walnut | none |
| Tag: "Unmapped" or "Insufficient data" | Vanilla | Muted | 1 px Line |
| Tag: "Low confidence" | Vanilla | Walnut | 1 px dashed Walnut |
| Footer | Walnut | Vanilla; links Powder Blue | none |

## 5. Charts

| Chart type | Colours |
| --- | --- |
| Score scale (heat colouring, score bars) | Diverging from Brick (0, needs support) through Buttercream (50) to Deep blue (100, healthy). Colour-blind safe because it varies in lightness and hue |
| Single series (trend line, bar) | Deep blue; grid lines Line; axis text Muted |
| Two series | Deep blue and Walnut |
| Categories (status breakdown) | Powder Blue, Buttercream, Walnut, Muted (four at most; labelled directly, not by legend colour alone) |
| Component bars on a package page | Powder Blue bar on a Line track; the measure name in Ink; the 0 to 100 position written at the bar end |
| Background | Transparent over the card |

## 6. Pages and sections

Site map: the landing page is the home page (`/`), reached by the **Home** tab and the Faultline logo. Top bar, left to right: **Home, Overview, Packages, Needs support, How it works, Data, Status.**

| Page | Purpose | Sections, top to bottom |
| --- | --- | --- |
| **Home (landing story)** `/` | Introduce Faultline with a scroll story: hero with search, then four chapters and a closing call to action |
| **Overview** `/overview/` | Answer "what is this and is it fresh" in 10 seconds | 1. Hero band: one-sentence pitch and a search box. 2. Four stat cards: packages tracked, scored, dormant, scores as of. 3. "Needs support" teaser: five lowest scores as cards. 4. Score distribution chart. 5. Short "how to read a score" callout with a link to How it works |
| **Packages** `/packages` | Find any package | Search and filters (status, confidence), one table, sortable; each row links to the package page |
| **Package** `/packages/<name>` | Everything about one package | 1. Header: name, repo link, tags. 2. Score card (large number, scale marker, confidence, as of). 3. Six component cards in a grid (value, 0 to 100 position, one-line meaning). 4. Flags card (archived, inactive). 5. Callout: what this score does and does not mean. 6. Data and formula version footnote |
| **Needs support** `/needs-support` | The list people come for | Callout explaining the wording; table of the lowest scores with flags; filter by confidence. Wording stays "low recent activity" or "needs support", never about people |
| **How it works** `/about` | Trust and method | 1. Formula in one picture (eight weights as bars; the two graph terms marked "arrive in Stage 4"). 2. Each measure as a card. 3. What the score does not tell you. 4. Confidence labels. 5. Formula versions (changelog) |
| **Data** `/data` | Download and credit | Download buttons (CSV, Parquet, Hugging Face link). Licence card: CC BY 4.0 and the credit line "Package scores by Faultline (Dhatri Neerja), CC BY 4.0." Upstream sources notice. Column dictionary table |
| **Status** `/status` | Show the pipeline is honest about itself | Four stat cards (last refresh, repos waiting, longest gap in 24 h, site built). Latest claims check as a table (C1 to C5 with pass or fail words). Link to the runbook summary |

Card grid rules: 12 px radius, 24 px padding, 24 px gap; 4 columns on wide screens, 2 on tablets, 1 on phones. Maximum text width 70 characters. Every page ends with the footer carrying the credit line and a link to the Data page.

## 7. Implementation notes (for when we build it)

- Evidence open source v40: set the palette and base colours in `dashboard/evidence.config.yaml` (theme colours, colour palettes and colour scales), and the fonts and card styling in a custom stylesheet. The exact place for custom CSS in v40 must be confirmed when we start.
- Build order: tokens and fonts first, then the stat card, content card and table styles, then the Overview page, then the Package page, then the remaining pages.
- Check at the end: contrast of every text and background pair, keyboard focus outlines (Deep blue, 2 px), and a phone-width screenshot of each page.
- The pitch report keeps its own palette until the site is done; then re-skin it with these tokens so the two match.
