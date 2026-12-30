# Release workflow

How a submission becomes a published release. Either Claude can run it when asked to "draft the new submissions" or "publish the approved releases".

## 1. Submission comes in
A company submits on /submit/. The Apps Script adds a row to the "Asset Arena Wire Submissions" sheet (Status: Pending) and emails David.

## 2. Draft it
1. Read the new row from the sheet (Google Sheets connector, sheet ID 1ult7sPwjQpgynWqjk26yEU_Flys8TmLpR5NsgKDOjGg, first tab). Save it as a JSON object keyed by the column names.
2. If Notes starts with "Release document: <link>", open that link (Google Drive connector for Google Docs, or fetch the page) and use its text and links as the Body. That's the best source, since pasted text loses links.
3. Run `python3 tools/draft_release.py row.json` (add `--date YYYY-MM-DD` for a set release date). It strips the header boilerplate (FOR IMMEDIATE RELEASE, media contact block, repeated headline), pulls the dateline, rejoins wrapped lines, keeps bullets, splits the About sections, replaces dashes and links bare URLs. It writes `releases/<date>-<slug>.json` with status `draft` and a private `preview_token`, and prints the preview link.
4. Read the draft and fix what the script can't:
   - Links. Pasted text loses them. Check the company's own site or newsroom for the same announcement and add the real links as `[text](https://...)`.
   - Any `LINK` placeholders or media assets the script flagged. Ask the company for the real links.
   - Category: the main one, matching `config.json`. It sets the release's label and page.
   - `more_categories`: up to two more categories the news clearly fits, so it reaches every feed and partner that wants it. Example: a youth facility opening is `Facilities & Venues` plus `Youth Sports`; a sports tech product for teams is `Teams & Leagues` plus `Sports Tech`. Don't stretch: a partner gets every release in its categories.
   - `sports`: only when the news is about one sport (or two or three named ones), from the `sports` list in `config.json`, for example `["Basketball"]`. Leave it out for news that covers every sport.
   - `topics`: themes that cut across categories, from the `topics` list in `config.json` (AI, College, Women's sports). Add a new sport or topic to `config.json` the first time a release needs it.
   - `tags`: free keywords that ride along in the feeds, for example `["seed round"]`.
   - Image: if the Image column has a Drive link, save the file to `releases/images/` and add the `image` block (see README).
5. Commit on a branch named `draft-<slug>`, open a pull request titled "Draft: <headline>", and merge it, in the same session that drafted it. Drafts never appear in lists, feeds or the sitemap. They only build to `https://assetarenawire.com/preview/<preview_token>/`, which is marked noindex. A draft that is not merged exists only in that session and is lost when it ends.
6. Wait about a minute for the deploy, then open the preview link and check the release shows (not "Page not found"). Use a browser: WebFetch can't read preview pages because they are blocked to crawlers.

## 3. Send the preview for approval
Only send a preview link you opened yourself in step 2.6. The script prints the link before the page exists, so a link from the script alone can be a 404 (this happened with Tampa Bay Treasure's courtside release on 12/20).

Email the media contact from the wire inbox (or David's), with the preview link:

> Hi [name], your release is ready for review: [preview link]
> Reply "Approved" and it goes live, or send any changes and we'll update it. It goes out to our category feeds and partner newsletters as soon as it's published.

Set the sheet Status to "Approved" only once they say yes.

## 4. Publish
1. Founding members publish on approval. Single releases ($199) publish once paid: with the approval, send the single release payment link (`single_release_checkout_url` in `config.json`, https://buy.stripe.com/9B68wO21heWzavx6Oj7g404) and ask them to enter the release headline at checkout. Payments land in Maayan's Stripe as "Asset Arena Wire Single Release". Check Stripe for the payment before publishing.
2. In the release file, set `status` to `published` and `date` to the publish date. Keep the slug.
3. Commit on a branch, open a pull request "Publish: <headline>", merge. The deploy takes about a minute.
4. Check the live page at `https://assetarenawire.com/news/<slug>/`.
5. Update the sheet row: Status "Published", Published URL, Paid on (if paid).
6. Send the company the live link, the feeds it went into (every category, sport and topic it carries), and a note that partners can pick it up.
7. Single releases only: in that same email, offer the founding upgrade. If they join as a Founding Member within 30 days of the publish date, the $199 comes off their first year (founding terms, section 9, https://assetarenawire.com/terms/). Give the exact last day and ask them to reply for their code. When they do, make the code in Stripe: a promotion code on the coupon `WIRESINGLE199` ($199 off once, founding product only), named after the company plus 199 (for example `FASTFLAG199`), max 1 redemption, expiring at the end of day 30 after the publish date, with metadata `company` and `published`. Send it with the founding link (https://buy.stripe.com/fZucN46hx9CffPR7Sn7g403) and note the code on their Attio card, never in this repo. Within those 30 days, also send them the short report founding members get (where it ran, views and clicks), since it's the best case for upgrading.

## 5. Log it
Add a line to `docs/HANDOFF.md`: what was drafted, sent for approval or published.
