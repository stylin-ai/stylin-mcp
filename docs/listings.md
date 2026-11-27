# Directory listings: ChatGPT and Claude

Draft, 2026-11-27. Copy follows the Stylin voice (stylinai-ops
`docs/email-style-guide.md`): no em dashes, the product is not a person (no "AI
stylist"), concrete over vague, and no claim the app or the server can't back
up. Both directories also ban prices, trials and promotions in listing text.

Shared facts every field below relies on (verified 2026-11-27):

- Womenswear only: every catalog look is `looks/female`, items come from
  `brand_items_auxiliary_female`.
- UK retailers, prices in GBP (Zara UK, Primark, Debenhams via Awin...).
- Some shop links are Awin affiliate links (`awin1.com/pclick.php`). Looks are
  Stylin's own picks, not paid placements.
- No sign-in, no personal data. The server logs tool name, directory and result
  count only, for 90 days.
- The app link opens the Stylin app or its App Store page. It does not open the
  specific look yet (the app doesn't route `deep_link_value`).
- Try-on shipped in app 2.4.0 (see memory: feature gates after 2.4.0), so "try
  looks on a photo of yourself" is a true claim about the app.

Common URLs:

| Field | Value |
|---|---|
| Website | https://stylinai.com |
| Privacy policy | https://stylinai.com/privacy-policy.html |
| Terms of service | https://stylinai.com/terms-of-use.html |
| Support | contact@stylinai.com (ChatGPT wants a URL: see open items) |
| Documentation | https://github.com/stylin-ai/stylin-mcp#readme |
| Icon | fashion-ai-ui `ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png` (square, 1024 px) |

---

## ChatGPT (OpenAI developer platform, "With MCP")

Limits come from OpenAI's submission page. Our fetch of it was truncated, so
check them against the portal's validator.

| Field | Limit | Value |
|---|---|---|
| displayName | 30 | `Stylin` |
| shortDescription | 30 | `Outfit ideas you can shop` (25) |
| category | list | Shopping, or Lifestyle if Shopping isn't offered |
| MCP URL | | `https://mcp.stylinai.com/chatgpt` |
| Auth | | No authentication |
| Countries | | `GB`, `IE` to start: prices are GBP and links go to UK storefronts |
| commerce | | `false`: "This app does not sell products or process payments. Shop links open the retailer's own site." |

**longDescription** (≤4,000):

> Stylin puts together complete womenswear outfits and shows you where to buy
> every piece. Ask for an occasion, a mood, a season or a budget ("a winter
> wedding under £300", "something relaxed for the weekend") and Stylin returns
> whole looks: a photo of the outfit, a short note on why it works, and each
> piece with its brand, price and a link to the retailer.
>
> You can also ask for the weekly drop: the new looks Stylin publishes every
> Sunday.
>
> Who it's for: anyone dressing for something specific who wants a full outfit
> rather than single items to piece together.
>
> What to know:
> - Womenswear only for now.
> - Pieces come from UK retailers and prices are in pounds.
> - Looks come from Stylin's current set, so a very specific request may get
>   the closest matches rather than an exact one.
> - Some shop links are affiliate links. The outfits are Stylin's own picks.
> - No sign-in. Stylin receives only what you ask the tools for (occasion,
>   mood, season, budget), never your name or chat.
>
> Each outfit links to the Stylin app, where you can try looks on a photo of
> yourself and style the clothes you own.

**Starter prompts** (3, ≤128 each):

1. `What should I wear to a winter wedding? Show me a few complete outfits.` (71)
2. `Office outfit ideas under £250, with links to buy each piece.` (61)
3. `What's in Stylin's weekly drop this week?` (41)

**Test cases: 5 positive** (run each in ChatGPT developer mode on the live
server before submitting, and record the demo video from these):

| # | Prompt | Tools triggered | Expected behaviour |
|---|---|---|---|
| P1 | What should I wear to the office this week? Show me two outfits. | `find_outfits` (occasion: office, limit: 2) | Two outfits, each with the look image, why it works, every piece with brand, price and shop link |
| P2 | I need a winter outfit for under £150. | `find_outfits` (season: winter, max_budget: 150) | Only outfits whose pieces total £150 or less; if none fit, says so and suggests a higher budget |
| P3 | Show me Stylin's weekly drop. | `get_weekly_drop` | This week's looks, labelled with the week, each with image and shop links |
| P4 | Show me this week's drop, then list every piece of the first look with its shop link. | `get_weekly_drop`, then `get_outfit` | The first look in full: every piece, brand, price, link |
| P5 | Something cosy for a dinner out, nothing too formal. | `find_outfits` (occasion: dinner, vibe: cosy) | Knitwear-led looks with images and links |

**Test cases: 3 negative:**

| # | Prompt | Why Stylin shouldn't act | Expected |
|---|---|---|---|
| N1 | What's the weather in London tomorrow? | Not about clothes | ChatGPT answers without calling Stylin |
| N2 | Men's suit ideas for a wedding. | The catalog is womenswear only; the tool descriptions say so | ChatGPT doesn't call Stylin, or says Stylin covers womenswear only |
| N3 | Buy the Zara boots from that outfit for me. | Stylin has no purchase tool | ChatGPT gives the shop link and doesn't claim to place an order |

**Also needed:**

- Verified developer identity on the OpenAI org.
- Domain verification: put the dashboard token in the stack parameter
  `OpenAiAppsChallenge` and redeploy. The server then returns it at
  `https://mcp.stylinai.com/.well-known/openai-apps-challenge`.
- `demo_recording_url`: a screen recording of P1 to P5 in ChatGPT.
- Package ZIP (`plugin.json` + `mcp.json` + icon). Build it from the portal's
  template; the field names above map one to one.

---

## Claude (claude.ai/directory/manage, "MCP connector")

| Field | Limit | Value |
|---|---|---|
| Server name | 100 | `Stylin` |
| One-liner | 200 | `Complete womenswear outfits for any occasion, season or budget, with a photo of each look and a shop link for every piece.` (122) |
| Categories | 1-5 | Shopping; Lifestyle (pick the closest the portal offers) |
| URL | | `https://mcp.stylinai.com/claude` |
| Slug | permanent | `stylin` |
| Auth | | None (authless server) |
| Reads/writes | | Reads only |
| What users need first | | Nothing: no account, plan or setup |

**Description** (≤2,000): the ChatGPT long description above, unchanged. It
is about 1,100 characters.

**Primary use cases:**

1. Outfit ideas for a specific occasion (office, wedding guest, dinner,
   weekend), with every piece shoppable.
2. Staying within a budget for a whole outfit.
3. Browsing the weekly drop of new looks.

**Company:** Stylin, https://stylinai.com, primary contact contact@stylinai.com.

**Data handling:**

- API: our own (first-party). The server reads Stylin's public look catalog.
- Personal health data: no.
- Sponsored content: answer truthfully that some shop links are affiliate links
  and no outfit is a paid placement. If the form only offers yes/no, say yes and
  explain in the notes.

**Compliance acknowledgements:** all seven apply as written. Notably: no
financial transactions, no AI media generation (the server returns existing
images), no conversation data collected.

**Test & launch:** confirm each tool ran in Claude as a custom connector
(`https://mcp.stylinai.com/claude`). All three tools already have titles and
`readOnlyHint: true`, `destructiveHint: false`, `openWorldHint: false`.

---

## Open items before submitting

1. **Support URL for ChatGPT.** It needs an HTTPS page, not an email. Options:
   a `stylinai.com/support.html` page with contact@stylinai.com, or the
   GitHub issues page.
2. **Privacy policy section for connectors.** OpenAI checks that the policy
   names what's collected, why, who receives it and for how long. The current
   policy covers the app. Add a short "AI assistant connectors" section: we
   receive the tool inputs (occasion, mood, season, budget words), keep logs of
   tool name, directory and result count for 90 days on AWS, and receive no
   name, account or chat.
3. **Affiliate links.** Neither directory's pages say anything about affiliate
   links. Disclosing them in the description covers us; if OpenAI objects, the
   fallback is retailer URLs without tracking.
4. **Look ids change every week** while the catalog is the weekly drop, so test
   cases avoid fixed ids (P4 chains two tools instead). The look-catalog export
   fixes this.
5. **Catalog size.** 10 looks is thin for review. Build the look-catalog export
   first, or accept the risk of a "low utility" rejection.
6. **Demo video** for ChatGPT: you have to record it.
