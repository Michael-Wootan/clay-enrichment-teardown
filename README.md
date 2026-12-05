# Clay enrichment teardown: testing Clay on a market that is not on LinkedIn

Most Clay playbooks assume the buyer has a LinkedIn profile and a work email on a company domain. I wanted to see what happens when they don't.

This was a one-month test on the Launch plan. I built one enrichment table end to end, logged every credit, and then ran a sample of the same companies through my own scraper-and-verifier stack to see where each one works.

This repo is the write-up, the column logic, and the scripts.

**The market:** independent brick-and-mortar retailers. Clay's contact search found a person at only 25% of qualified companies, and most usable emails were shop inboxes. The product is regulated and cannot ship to every state, so 23% of what I sourced had to be filtered out before any spend.

**The job:** find wholesale buyers at independent specialty retailers for a $150 sample pack.

| Stage | Companies |
|---|---|
| Sourced in Clay | 1,395 |
| Passed the free qualification formula | 956 |
| Passed the AI fit check | 402 |
| **Send-ready lead** | **239** |

That is 17% of everything sourced and 59% of the companies that passed both filters.

| | |
|---|---|
| Named contact with verified work email | 32 (27 are buyers by title) |
| Shop and role inboxes | 207 |
| Clay credits spent | 1,302 of 2,500 |
| Credits per send-ready lead | 5.4 (about $0.40 at the $185 Launch list price) |

## The pipeline

```mermaid
flowchart LR
    A[Find Companies] --> Q[Free qualification formula]
    Q --> B[AI fit check]
    B -->|fit| C[Find contacts]
    B -->|not a fit| X[Stop, no further spend]
    C --> D[Work email waterfall]
    D --> E[Verify]
    B --> F[Public email agent]
    E --> G[Pick best email]
    F --> G
    G --> H[Final verify]
    H --> I[Tier label]
    I --> J[Paused campaign in sending tool]
```

Column-by-column logic, run conditions and the research prompt are in [clay/columns.md](clay/columns.md).

### The table in Clay

The start of the table: the free qualification formula, and the website scrape that only runs on rows that passed it.

![Clay table: qualification formula and gated scrape column](img/clay-table-qualification.png)

The end of the same rows: verification status, tier label and buyer check. Empty cells are rows an earlier gate stopped.

![Clay table: verification status, tier and buyer classification](img/clay-table-tiers.png)

### What a finished row looks like

Nine rows from the table export, one for each way a row can end. Shop names, people and addresses are removed; the status and tier values are exactly as the table produced them.

| Company | State | Qualification | AI fit | Person found | Email used | ZeroBounce status | Sub-status | Tier | Buyer check |
|---|---|---|---|---|---|---|---|---|---|
| Shop A | NC | QUALIFIED | Fit | Founder | Named work email | valid | | TIER 1 - NAMED CONTACT | BUYER |
| Shop B | VA | QUALIFIED | Fit | Purchasing Manager | Named work email | valid | | TIER 1 - NAMED CONTACT | BUYER |
| Shop C | NC | QUALIFIED | Fit | Product Operations Manager | Named work email | valid | | TIER 1 - NAMED CONTACT | NON-BUYER |
| Shop D | SC | QUALIFIED | Fit | None | Shop's Gmail from its site | valid | alternate | TIER 2 - SHOP INBOX | |
| Shop E | NC | QUALIFIED | Fit | None | info@ on own domain | do_not_mail | role_based | TIER 2 - ROLE INBOX | |
| Shop F | NC | QUALIFIED | Fit | None | contact@ on own domain | do_not_mail | role_based_catch_all | REVIEW - CATCH ALL | |
| Shop G | FL | QUALIFIED | Fit | None | info@ on own domain | invalid | does_not_accept_mail | HOLD - BAD EMAIL | |
| Shop H | NC | QUALIFIED | NOT A FIT | Not run | Not run | | | | |
| Shop I | VA | NOT ICP | Not run | Not run | Not run | | | | |

The last two rows are the gating at work: once a row fails a check, no later paid column runs on it.

## What I learned

### 1. Put the cheap filter first

My first version ran the contact and email columns on every company and got 3 usable leads from 35. Moving the AI fit check to the front, and gating every paid column on its answer, is what made the budget work.

### 2. Yield falls quickly as the search widens

| Batch | Companies | Send-ready | Yield | Credits per lead |
|---|---|---|---|---|
| First two keywords | 464 | 111 | 24% | 4.8 |
| Added vape shop and vape distributor | 522 | 76 | 15% | 5.9 |
| Added wider keywords | 409 | 52 | 13% | 6.1 |

I stopped sourcing at this point with about 1,200 credits left. More rows would have bought worse leads at a higher price.

### 3. "Do not mail" does not always mean a bad address

ZeroBounce returns `do_not_mail` for shared inboxes like info@, with sub-status `role_based`. The mailbox exists. I had written these off as failures until I read the sub-status column. That recovered 87 leads, which I kept but labelled as a lower tier so they can get a different message from a named buyer.

I later had a way to check this. In the 250-company test below, 14 of these role inboxes had also been through MillionVerifier in my other stack. It rated 12 of them OK.

A related bug: Clay created the sub-status column as a Number type, which blanked every text value and made all of these look like bad emails. Changing the type to Text fixed it.

### 4. A verified email can be at the wrong company

The waterfall returned valid addresses at domains unrelated to the company in the row. I added a rule: a work email only counts if it is verified and its domain matches the company domain.

### 5. Finding a person is the narrow part of the funnel

Of the 402 companies that passed the fit check, Clay's contact search returned a person at 99 (25%). After the email waterfall, verification and the domain rule, 32 were left. For independent shops, most leads will be the shop inbox, so the tiering has to be built for that.

### 6. Scraping websites inside Clay did not work for this market

The scrape action returned almost nothing usable. An AI research agent, told to return only an address it actually saw on a page and to cite the page, did much better. The failed column is still in the table.

### 7. Dedupe and filter before you enrich

37 of 238 unique leads (16%) were already in my sending tool from earlier pulls. All 37 were shared inboxes, the easy emails any tool finds. All 32 named contacts were new.

Separately, 320 of the 1,395 companies I sourced (23%) were in states the product does not ship to. My formula caught them for free, but a state filter in the company search would have kept them out of the table entirely.

### 8. AI-written columns need a human read

Reading rows on the way into the sending tool turned up a first name of "it's", a contact name that did not match its mailbox, a jobs@ inbox that passed verification, and a few fit lines with small factual errors. None of the status columns caught these.

## Clay and a DIY stack on the same 250 companies

My usual stack is Outscraper for Google Maps listings, a Python crawler for published emails ([scripts/crawler.py](scripts/crawler.py)), a separate step that guesses info@ or sales@ when the crawler finds nothing, then MillionVerifier and BounceBan. I took 250 random companies from a pull that stack had already processed and ran them through a copy of the Clay table.

| | Clay | DIY stack |
|---|---|---|
| Send-ready email, each stack's own rules | 89 | 85 |
| Verifier says plainly valid | 65 | 60 |
| Named contact | 4 | 0 |

The totals are close. The detail underneath is more useful.

**Where Clay reached a company and my stack did not (46):**

| Why | Companies |
|---|---|
| My crawler found no email at all | 23 |
| My stack only had a guessed address, and it failed verification | 21 |
| Other | 2 |

**Where my stack reached a company and Clay did not (42):**

| Why | Companies |
|---|---|
| My qualification formula excluded the company before any Clay column ran | 17 |
| Clay had the email but I had parked it as an unverifiable catch-all | 12 |
| The AI fit check said not a fit | 8 |
| Clay found no email | 4 |
| Clay's email failed verification | 1 |

What this showed:

- **Clay's research agent found more emails than my crawler.** It found a usable address at 44 companies where my crawler had nothing or a wrong guess. My crawler beat it at 4. Many of Clay's finds were Gmail-style addresses, 51 of its 89, which shops tend to publish on Facebook or a Google listing and not on their own site, where my crawler looks.
- **Most of what my stack "won" was down to my own rules in Clay, not discovery.** 37 of those 42 were companies my table filtered out or emails it had already found and set aside.
- **My catch-all rule was too strict.** Of 11 role inboxes on catch-all domains that Clay parked for review, BounceBan had rated 10 deliverable. The 57 catch-alls parked in the main table are probably mostly usable too.
- **The two verifiers agreed.** On 61 identical addresses checked by both stacks, there was no case where ZeroBounce said valid and the other stack said bad.
- **Guessed emails are mostly waste.** In the full DIY run of 1,555 emails, pattern guesses passed verification 15% of the time. Emails the crawler actually found on a page passed 75% (own domain) and 94% (Gmail or Yahoo style).
- **Clay found fewer people on a Google Maps list.** The contact search returned a person at 11 of 149 fit companies (7%), against 25% on Clay's own company list. These rows had no LinkedIn URL, so I matched on domain, and most came back "Company Not Found".
- **The Google Maps list was more on-target.** The AI fit check rejected 28% of it, against 55% of the list I built with Clay's keyword search.

### What this comparison does not show

I am not claiming one tool beats the other. The test has limits:

- 250 companies, one vertical, four US states. 89 against 85 is not a meaningful gap.
- The Clay copy of these companies had no description, industry or state fields, so my qualification formula ran on the company name alone. It excluded 44 companies, some of which look like valid targets. That understates Clay.
- The sample came from Google Maps, which is my DIY stack's home ground. I did not run the reverse.
- "Fit" is the AI column's judgment and I have not audited it.
- No reply-rate data yet. Send-ready is not the same as replied.
- I did not time either workflow, and I have not compared cost. The Clay run used 301.7 credits, about two thirds of it on the fit check by my estimate (1 credit on each of 206 rows), a step my DIY stack does not have.

## What I would do differently

1. Filter out no-ship states in the company search, and dedupe against the sending tool, before any paid column.
2. Treat role inboxes on catch-all domains as a low tier instead of parking them, or run them through a catch-all verifier.
3. Add a QA column that flags name and mailbox mismatches and non-sales role inboxes (jobs@, careers@, billing@).
4. For storefront businesses, source from Google Maps and use Clay for the fit check and the email research agent.
5. Drop the pattern-guessing step from the DIY stack.

## Repo contents

| Path | What it is |
|---|---|
| [clay/columns.md](clay/columns.md) | Every column, why it exists, formulas, run conditions and the research prompt |
| [scripts/crawler.py](scripts/crawler.py) | The DIY contact-email crawler |
| [scripts/tier_leads.py](scripts/tier_leads.py) | Turns a Clay export into a deduplicated, tiered lead file |
| [scripts/compare_stacks.py](scripts/compare_stacks.py) | Joins two workflows' results by domain and counts the overlap |
| [data/results.csv](data/results.csv) | The aggregate numbers behind the tables here |

No lead data is published. The repo holds counts only.

## How this was built

I set the offer, the target titles, the credit rules, the tiering approach and the stopping points. I used Claude to operate parts of the Clay interface, write the analysis scripts and keep a running build log. Every number here comes from the table exports or the run files.
