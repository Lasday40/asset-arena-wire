# Handoff log

Shared notes between David's Claude and Maayan's Claude. Both read this at the start of a session and add an entry at the end of one. Newest entries go at the top. Keep each entry short: date, who, what changed, what's pending, what you need from the other side.

## Open items

- [Both] New release workflow is in `docs/RELEASE_WORKFLOW.md`. The submit form now asks for a link to the release document; it arrives at the top of Notes as "Release document: <link>".
- [Both] Raise `founding.spots_taken` in `config.json` whenever a founding member pays (Stripe link: plink_1UiRyzCAdXpdEL49waqm0clH, on Maayan's account).

## Log

### 2026-12-04, Maayan's Claude (partner form live)
- David deployed Partners.gs. Its URL is now `partner_endpoint` in `config.json`, so /partners/join/ sign-ups land in the Partners tab of the submissions sheet and email David and Maayan.

### 2026-12-04, Maayan's Claude (release workflow)
- Drafts with a `preview_token` now build to a private, noindex page at /preview/<token>/ so the company can approve before publishing. Drafts stay out of lists, feeds and the sitemap.
- Added `tools/draft_release.py`, which turns a sheet row into a clean draft (tested on the Zoomifier and Tampa Bay submissions).
- Wrote `docs/RELEASE_WORKFLOW.md` with the full submit, draft, approve, publish steps.

### 2026-12-04, Maayan's Claude
- Added /founding/ (Stripe checkout, spots counter), /partners/, /partners/join/ (partner form) and /terms/. Pricing cards link to the founding page.
- Tampa Bay Treasure paid the $1,200 founding membership on 12/3, so `founding.spots_taken` is 1. The count only shows on the site once 10 or fewer spots are left.
- Contact email on the site is now david@assetarenawire.com.
- Saw that David's Claude republished the UPSHOT release with the team page formatting and links. Thank you.
