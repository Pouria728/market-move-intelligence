# Product definition

This page fixes what the product is for, what it is not, and when it counts as
finished. Every new idea is checked against it.

## Goal

Someone who holds or follows Bitcoin or NVIDIA should understand, in about a
minute, **why the price moved and which news actually mattered** - a job that
today takes an hour of reading and still ends in a guess.

## The job we take over

To answer "why did it move?" on their own, a retail investor has to:

1. read dozens of headlines across several sites,
2. line each headline's time up against the price,
3. check whether the whole market moved at the same moment,
4. follow related companies (rivals, suppliers, customers),
5. and still not know whether this kind of news has mattered before.

The dashboard does all five and says the answer in plain words. What sets it
apart is **honest measurement**: it does not only say "it was this headline",
it shows how often that kind of explanation has been right.

## The three questions

Every screen serves at least one of them:

1. **What is happening** in the real world of this company or asset right now?
2. **Why is the price changing** now?
3. **What did each piece of news actually do** to the price - measured an hour
   and a trading day later, after removing what the market did anyway?

## What we are not

- No buy or sell signals.
- No price charts - TradingView does that better; we complement it.
- No long list of assets - two assets, covered in depth.
- No price predictions - we explain and we measure.

## Rule for new ideas

> Does it answer one of the three questions faster or more correctly for a
> normal reader?

If not, it goes on the "later" list, however interesting it is.

## Definition of done (build phase)

Hosting, uptime and round-the-clock data freshness belong to the release phase
and are left out here.

| Area | Done when | Status |
|---|---|---|
| Value | A first-time visitor answers all three questions in under 60 seconds | Built; not yet tried with real people |
| Honesty | Every number has a time and a source; every AI claim links its headline or says it has none | Done |
| Method | The measuring method is published; the track record is compared with a simple guess | Done |
| Code quality | Automated tests, green CI, complete README | Done |
| Accessibility | Meets WCAG 2.1 AA (keyboard, screen reader, contrast) | Automated scan (axe, WCAG 2.1 AA): 0 issues on all 5 pages, phone and desktop. Keyboard: every stop has a focus ring, every explanation opens. Not yet tried with a real screen reader |
| Speed and technical quality | Lighthouse 90+ on a simulated phone | Desktop 93-99. Phone 77-95 (median 85; varies with load on the test PC). Accessibility, best practices and SEO 100 on both. Layout shift 0.005. Main content on screen in 1.4-2.0 s measured; 2.9 s in Lighthouse's slow-4G estimate |
| Professional and legal | "Not financial advice" notice, privacy page, every data source's terms allow public display | To do |
| Resilience | When a data source fails, the page says plainly what is missing instead of breaking | Mostly done; not tested end to end |
| Validation | 5 real people try it; at least half say it saved them time | To do |

## Road to "ready to release"

1. **Standards check** - Lighthouse and an accessibility scan on every page; fix what they find. *(Done 2026-12-24; see the table.)*
2. **Professional and legal** - disclaimer, privacy page, data-source terms; replace any source that may not be shown publicly.
3. **Failure test** - cut each data source on purpose and check the page stays honest.
4. **Five real users** - each with a concrete task ("say why NVIDIA fell today"); time them, note what they say.
5. **Fix from that feedback** - then the product is ready to release.
