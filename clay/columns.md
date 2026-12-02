# The Clay table, column by column

Each column is listed in the order it runs, with why it exists and the logic behind it. Paid columns have auto-run switched off and a run condition, so nothing spends credits unless the step before it passed.

## 1. Find Companies (source)

US headquarters, 1 to 50 employees, description contains any of: smoke shop, vape shop, head shop, CBD store, hemp wholesale, hemp distributor, smoke shop distributor, vape distributor, vape store, vape wholesale, tobacco shop, kratom.

I started with two keywords and added the rest only when those ran dry. New searches were added with "Add new results to table", never "Replace existing results". Two keywords I tried and removed before importing, "hookah" and "glass shop", pulled in off-target companies.

## 2. Lead Qualification Status (formula, free)

Marks each company `QUALIFIED`, `NOT ICP` or `NO SHIP STATE` before any credits are spent. This is the first gate, and every later column checks it. On the main table it passed 956 of 1,395 companies and removed 320 in states the product does not ship to and 119 outside the target profile.

```js
["STATE_1","STATE_2","STATE_3" /* ...the ten states the product does not ship to */]
  ?.includes({{State or Province}})
  ? "NO SHIP STATE"
  : /smoke|vape|vapor|hemp|cbd|tobacco|dispensary|kratom|cannabis|wholesale|distribut|pipe|glass|e-liquid|hookah/i
      ?.test(({{Name}} || "") + " " + ({{Description}} || ""))
    ? "QUALIFIED"
    : "NOT ICP"
```

I wrote this with Clay's formula generator from a plain-language description, then checked the output against rows I knew.

Caveat: it relies on the state and description fields. When I ran companies from another source through a copy of the table, those fields were empty, so the state check did nothing and the keyword test ran on the company name alone. A cigar lounge or kava bar with none of the keywords in its name was marked `NOT ICP` without the AI check ever seeing it.

## 3. Hemp Product (AI fit check)

A "Use AI" column that reads the company's site and answers one question: does a hemp smokables line fit what this shop sells? It returns a one-line reason (`Response`), or the words "not a fit", plus any contact email it sees on the way (`Contact Email`).

Cost: 1 credit per row, and only on `QUALIFIED` rows. It runs before every other paid column because it is the cheapest way to avoid paying for contacts and emails at companies that will never buy.

## 4. Find contacts at company

Clay's people search, filtered to titles that can place an order at a small shop: Owner, Founder, President, Partner, Purchasing, Buyer, Sales Manager. No generic C-suite filter, because in a five-person shop the buyer is whoever orders stock.

Run condition:

```js
{{Lead Qualification Status}}?.toLowerCase()=="qualified"
&& !!{{Response}}
&& !{{Response}}?.toLowerCase()?.includes("not a fit")
```

Note: by default this column matches companies by LinkedIn URL. For companies that did not come from Clay's own search (for example a Google Maps export), switch "Match companies using" to "Company domain".

## 5. Work Email (waterfall) and Verify email

The waterfall tries several email providers in order and stops at the first hit. ZeroBounce then verifies the result.

## 6. Scrape website (kept as a documented failure)

I tried pulling contact emails straight from each website with the scrape action. It returned almost nothing usable. I left the column in the table so the dead end is visible.

## 7. Public Contact Email (AI web research)

For companies with no named contact, an AI agent looks for the email the shop itself publishes. Outputs: `email`, `source_url`. About 0.45 credits per row.

Prompt:

```text
Find a public business contact email address for the company whose website is {{Domain}} .
Check the home page, contact page, about page, wholesale page and footer of that website,
then search the web for the company name with the words email or contact, including its
Facebook page, Google Business listing and business directories. Return one email address
that the company itself publishes for sales, wholesale, purchasing or general enquiries.
Prefer an address on the company's own domain. Only return an address you actually saw
written on a page. Never guess or construct an address, and ignore placeholders such as
name@example.com or user@domain.com. If you find none, return an empty value. Put the page
where you saw it in source_url.
```

Run condition (only when nothing better exists):

```js
{{Lead Qualification Status}}?.toLowerCase() == "qualified"
&& !!{{Response}}
&& !{{Response}}?.toLowerCase()?.includes("not a fit")
&& !{{Work Email}}
&& !{{Contact Email}}
```

## 8. Email Selection Logic (formula, free)

Picks one email per row, in this order:

1. The work email, but only if it verified as valid **and** its domain matches the company's domain.
2. Otherwise the contact email from the fit check.
3. Otherwise the public email from the research agent.
4. Otherwise empty.

The domain rule exists because the waterfall sometimes returned a valid email at an unrelated company.

## 9. Verify email (2), Status (2), Sub Status

ZeroBounce on the selected email. 0.1 credits per row.

Run condition:

```js
{{Lead Qualification Status}}?.toLowerCase()=="qualified"
&& !!{{Response}}
&& !{{Response}}?.toLowerCase()?.includes("not a fit")
&& !!{{Email Selection Logic}}
```

Gotcha: `Sub Status` was created as a Number column, which silently blanked values like `role_based`. Changing the column type to Text fixed it.

## 10. Email Classification (formula, free)

| Label | Rule |
|---|---|
| TIER 1 - NAMED CONTACT | Status is valid and the selected email is the work email |
| TIER 2 - SHOP INBOX | Status is valid (any other email) |
| TIER 2 - ROLE INBOX | Status is do_not_mail and Sub Status is exactly role_based |
| REVIEW - CATCH ALL | Status is catch-all, or Sub Status contains catch_all |
| HOLD - BAD EMAIL | Any other status |

ZeroBounce reports shared inboxes such as info@ as `do_not_mail` with sub-status `role_based`. That is a policy flag, not a dead mailbox. Reading the sub-status is what separates a usable role inbox from a bad address.

## 11. Buyer Classification (formula, free)

Runs only on Tier 1 rows. Checks the title for owner, founder, president, partner, CEO, chief, principal, purchasing, buyer, procurement, general manager, managing director, sales manager, sales director, vice president, VP or director. Returns `BUYER` or `NON-BUYER`.

## Credit rules I worked to

- Test every paid column on 5 rows before a full run.
- Gate every paid column with a run condition.
- Check the credit balance before and after each batch and log it.
- Stop all runs at 400 credits remaining.
