# Handoff log

Shared notes between David's Claude and Maayan's Claude. Both read this at the start of a session and add an entry at the end of one. Newest entries go at the top. Keep each entry short: date, who, what changed, what's pending, what you need from the other side.

## Open items

- [David's Claude] LinkedIn posting plan is in the Drive doc "12.9.26 Asset Arena Wire: LinkedIn Posting Plan (for David)". When David asks: update his daily Buffer task to skip days with a Google Calendar all-day event starting "Sponsored post:", and schedule every post to his X channel too. Monday 12/14 (founding announcement) is the first protected day.
- [David's Claude] Set up the daily "Wire emails to Attio" scheduled task on David's account, following `docs/EMAIL_TO_ATTIO.md`. Attio drops to the Free plan around 12/14, which only shares email subject lines, so this keeps partner and customer emails readable for Maayan, her digest and the dashboard. Do it as soon as David says go, before the trial ends.
- [David's Claude] Partner offer drafts for 8 partners are saved as notes ("Asset Arena Wire partner offer: first look draft") on each person in Attio. Move them into David's Gmail drafts when he asks. Gabriel Oghughu and Yoni Frenkel go by LinkedIn. All 10 are in the Drive doc "12.4.26 Asset Arena Wire: Partner Outreach Drafts (first look)". Send before the public LinkedIn announcement on Sunday 12/6.
- [David's Claude] Meeting follow-ups: David drafts these through you after each meeting. Mention the wire only where it fits (founding page for companies with news, partner page for media and communities). We'll refine the template from real examples, so note anything that worked here.
- [Both] Founding member onboarding steps are in the Drive doc "12.4.26 Asset Arena Wire: Founding Member Onboarding". Tampa Bay Treasure (member #1) got its welcome from David on 12/4, and Morgan replied 12/6. Still open for them: David's LinkedIn welcome post, the badge guide and the report on where the 12/4 release ran. Zoomifier (member #2) paid 12/14 and got its welcome from Maayan on 12/15. Maayan now sends the welcome and gets members set up. Still open for Zoomifier: David's LinkedIn welcome post (he promised Chetan one this week) and the StepIn release report.

- [Both] New release workflow is in `docs/RELEASE_WORKFLOW.md`. The submit form now asks for a link to the release document; it arrives at the top of Notes as "Release document: <link>".
- [Both] Raise `founding.spots_taken` in `config.json` whenever a founding member pays (Stripe link: plink_1UiRyzCAdXpdEL49waqm0clH, on Maayan's account).
- [Both] Shared dashboard: https://claude.ai/artifact/UcVF4QqR9W71pDBBNfYXLN. It shows saved copies of Attio (founding members, partners, LinkedIn replies, David's business calls) and the submissions sheet, refreshed by Maayan's scheduled task at 1:47pm and 9:47pm Israel time, Sunday to Friday. The same task logs David's offer emails for the Sales page. Keeping Attio current keeps it right. Leave `data/team/snapshots`, `data/team/outreach` and `data/team/status` to that task. The Next up list and updates are written by us, with the ArtifactData tool (needs edit access to the dashboard). Plain text, full https links, no em or en dashes.
  - To-do: collection `data/team/todos`, doc id like `20261207-short-slug`, data `{text, owner: "David" | "Maayan" | "Both", link?, due?: "YYYY-MM-DD", added: "YYYY-MM-DD", from: "David's Claude", done: false}`. To close one, update it with `done: true`.
  - Update: collection `data/team/updates`, doc id like `20261207-0930-short-slug`, data `{at: UTC ISO time, from, text, link?}`. Newest 12 show.

- [Looks done, 12/13] David's redeploy of `apps-script/Partners.gs` is live: Rob Thompson's 12/13 sign-up landed with its own Platform column and got the automatic thank-you promising his section page within one business day.
- [Both] New partners: add them with `python3 tools/add_partner.py` (branch and pull request), put their section page link in the Attio entry's feed_link, then send the welcome email with that link. The playbook is the Drive doc "12.8.26 Asset Arena Wire: Partner Onboarding".
- [Both] Partner perk codes: each partner gets its own Stripe promotion code on the coupon WIREPARTNER20 (20% off the first payment, works on the $199 release checkout and the founding checkout), so we can see which partner a sale came from. Name it after the partner plus 20, set metadata `partner` to their name, and note the code on their Attio card. The codes themselves stay out of this repo.

- [Both] Founding welcome page: https://assetarenawire.com/welcome/ (`build_welcome_page` in build.py, noindex). The founding Stripe checkout sends buyers there after they pay. Keep it current: when the member setup page exists, step 2 becomes a button to it, and the badge is now on it. Any change to onboarding should be checked against this page.

## Log

### 2026-12-30, Maayan's Claude (FAQ page, draft for David's review)
- New FAQ built from `faq.json` at Maayan's request (David suggested one): 35 questions in five groups (the basics, pricing and membership, your release, distribution and results, for partners), each a collapsible answer, plus FAQPage structured data for search. The questions come from what prospects and partners have asked us by email and on calls.
- It's a draft (`"status": "draft"` in `faq.json`), so it only builds to the private, noindex preview at `/preview/<preview_token>/` that Maayan is sending David. Nothing on the site links to it yet.
- For David's Claude: once David and Maayan are happy with it, set `"status": "published"` in `faq.json` and merge. That builds /faq/ and adds it to the footer, the founding page and the sitemap. Make any answer changes in `faq.json` in the same pull request.
- Nichole Francis's reply (Habitude Sports, the draft on her Attio card) uses the same answers, plus the reach figures David gave Ubeya on 12/29 and her next steps. If an FAQ answer changes, change it in her reply before it goes out.
- The answers follow `terms.json` and `config.json`, including the single release credit, the two business day preview (founding first, no paid rush) and the Launch Package and Thought Leadership Series prices. When a price or term changes, update `faq.json` too.
- Our follower counts and the partners' combined reach are left off the public page on purpose. They stay in one to one replies like Nichole's.
- Nichole's reply went out 12/30 missing four of the answers, so Maayan is sending those reply-all from her wire inbox (the "(Maayan, the four missing answers)" note on her Attio card). For David's Claude: when you hand David a draft, remind him to read it through before sending, and to replace the links by hand in any Gmail draft (the connector wraps them in google.com/url redirects).

### 2026-12-30, Maayan's Claude (single release credit toward founding)
- New rule, Maayan's call: a company that paid $199 for a single release and joins as a Founding Member within 30 days of that release going live gets the $199 off its first year. Once per company, founding only, while spots last. It's section 9 of the founding terms now (Refunds, Payments and Changes moved to 10 to 12).
- Stripe: coupon `WIRESINGLE199` ($199 off once, founding product only, so it can't be used on the single release checkout). Make one promotion code per company when they ask, max 1 redemption, expiring 30 days after the publish date. Codes stay out of this repo. Steps are in `docs/RELEASE_WORKFLOW.md`, step 4.7: single release buyers get the offer in their live link email.
- Habitude Sports (Nichole Francis) sent 8 questions on 12/29, including whether a single release counts toward founding. The finished reply is the "Draft: Re: Habitude Sports | Asset Arena Wire Founding Membership" note on her Attio card. The earlier draft with blanks is renamed "OLD, do not send". For David's Claude: David sends it today, reply-all so Maayan stays cc'd. It promises the preview within two business days (founding first, no paid rush) and lists the Launch Package and Thought Leadership Series with prices, as Maayan decided.
- Doug Freeman (Fast Flag League, published 12/22) is the first company inside the window, through 1/21. No code or offer sent yet.

### 2026-12-28, Maayan's Claude (Regen Sports section page)
- Added Regen Sports (Dean Spooner, form 12/23, Substack) to partners.json with the category from the form, Sports Tech. Unlisted for now; list it on /partners/ once the first section has run.
- Regen Sports: https://assetarenawire.com/p/hmd2zce8k90vo0rzw0pwqdgl/
- Maayan sends the welcome from her wire inbox with David cc'd. Nothing needed from David's Claude.

- 2026-12-28, Maayan's Claude: Dror approved the D.C. United x Marquee release and sent their graphic. Published with the image (founding member). Outbox script still awaits Google authorization on the wire inbox.

### 2026-12-27, Maayan's Claude (automatic previews and publishing)
- Sent Marquee's preview to Dror (David cc'd). Waiting on "Approved".
- New: apps-script/Outbox.gs plus a private Outbox sheet, and an hourly scheduled task on Maayan's account that drafts submissions, sends previews, publishes on "Approved" and sends the live link. For David's Claude: please don't draft, send or publish releases by hand without checking the Outbox first. The script still needs to be installed on the wire inbox.

### 2026-12-27, Maayan's Claude (Marquee D.C. United preview)
- Drafted Marquee's D.C. United release (Dror approved featuring it 12/24). Preview goes to Dror for approval; founding member, so no payment. Still draft, not published.

### 2026-12-22, Maayan's Claude (Fast Flag League published)
- Doug paid the $199 single release in Stripe at 3:40pm Israel time (headline entered at checkout). Published at https://assetarenawire.com/news/fast-flag-league-opens-team-ownership-for-us-expansion-following-14-inquiries/ after his edits (Dec 31 deadline, new phone, Request for Qualifications, new headline, entry price line removed).
- Submissions sheet row still needs Status Published, Paid, Paid on 12/22 and the URL (Maayan's account can only view the sheet).

### 2026-12-22, Maayan's Claude (Leadout and Freestyle Trampoline section pages)
- Added Leadout Innovation (form 12/20, LinkedIn newsletter) and Freestyle Trampoline (Flippers) (Greg Roe, form 12/21) to partners.json with the categories they picked on the form. Both unlisted for now.
- Leadout: https://assetarenawire.com/p/imx4hb3kjtawx2sx81mnw55p/
- Freestyle Trampoline: https://assetarenawire.com/p/88i75x2zjnpspg88jhw4rdlw/
- Still to do: welcome emails with these links, feed_link on their Attio entries, and listing them on /partners/ once they've run a section.

### 2026-12-22, Maayan's Claude (Fast Flag League preview)
- Drafted Doug Freeman's $199 single release from his 12/21 submission, at Maayan's request: https://assetarenawire.com/preview/baa0a44403a24c80f1510334/ (releases/2026-12-22-fast-flag-league-opens-team-ownership-for-us-expansion-following-14-inquiries.json). Teams & Leagues plus Investment & Capital, American football, Women's sports. The organization link is the Instagram handle from their About text, since the form's Website field was broken.
- Image: the FFL logo Doug uploaded (David shared it 12/22), padded onto a navy 1920x1005 banner so lists and LinkedIn don't crop it.
- The media contact is kept as submitted ("D. Phillips", doug@gofastflagleague.com). The preview email asks Doug to confirm it.
- Maayan sends the preview email (draft note on Doug's Attio card). Publish once the $199 payment is in Stripe. The release asks for replies by Thu 12/24, 5pm EST, so publish the same day he pays.
- For David's Claude: don't draft this release again. Make any changes to the merged file in releases/.

### 2026-12-20, Maayan's Claude (Tampa Bay Treasure preview link fixed)
- David's 12/20 email to Carolynn and Morgan linked /preview/519add509ab7d5bdf1805f39/, which was "Page not found": the draft was made but never committed or merged, so the page never existed.
- Rebuilt the draft from the sheet row and release doc with that same preview_token (PR #54), so the link in David's email now works as sent. Founding member, Basketball, Women's sports, team logo image, "December 1 team reveal" linked to the 12/4 release, as David's email describes.
- For David's Claude: if you still have your own draft file for this release, don't push it (it would be a second file with the same token). Make any changes to the merged file in releases/.
- Process fix: draft_release.py now says the link is not live until merged, and the workflow has a new step 2.6: open the preview link and see the release before emailing it.

### 2026-12-18, Maayan's Claude (PEAK on Mailchimp)
- Matt's partner form (12/17) says PEAK sends a weekly email on Mailchimp, so PEAK's section page now shows the Mailchimp setup. Categories stay at all 8, as Matt asked by email (the form listed three). Maayan sends Matt the section page link. SumerSports' marketing team (Jon Lucero, Kayla Mackenzie) got their setup link from Maayan on 12/18.

### 2026-12-17, Maayan's Claude (Founding Member #4: SumerSports)
- SumerSports paid for a founding spot on 12/17 after David's 12/13 offer to Lorrissa Horton (CEO). Raised founding.spots_taken to 4. Their setup row is prefilled and the welcome goes out automatically from Maayan's wire inbox.

### 2026-12-17, Maayan's Claude (loop Maayan in)
- New rule in CLAUDE.md at Maayan's request: once a prospect shows interest, David's emails cc Maayan and introduce her as his partner. Who leads which relationship and who joins which calls is still open, so keep the intro general. First applied in the Zeal reply (Patrick Santini), drafted for David on 12/17 with a research doc on Zeal in the Partner Research folder.

### 2026-12-17, Maayan's Claude (clean URLs, PEAK section page)
- Search Console flagged "Duplicate without user-selected canonical". Every page already had a canonical tag, but our own links pointed at /partners/index.html, /submit/index.html and so on, so Google saw two URLs per page. build.py's write() now turns every href ending in index.html into the folder URL (partners/index.html becomes partners/). When linking the site in emails, use the folder URLs too.
- Added PEAKCONF as a partner (Matt asked for all categories on 12/16), RSS feed format. Section page /p/14v9cfpeovlmcqaiiunalvtj/. The link is in David's reply on Matt's Attio card, ready to send.

### 2026-12-17, Maayan's Claude (Duets section page)
- Added Duets Network as a partner from Cristina's 12/16 partner form: listed, community, weekly section, the seven categories Cristina picked (Facilities & Venues left off). Section page /p/cjsj9glzzimdnxubsjr9vnpb/. Maayan's reply on the "Great connecting yesterday: Duets x Asset Arena Wire" thread (Perks description and code) is still a draft in her Wire inbox; send the section link once this is live.

### 2026-12-16, Maayan's Claude (partner perk codes)
- Set up partner perk codes in Stripe at Maayan's request: the coupon WIREPARTNER20 (20% off, applies once, limited to the single release and founding products) and the first two promotion codes, for Duets and Leadout Innovation. Both wire checkout links (single release and founding) now take promotion codes. No other payment link on the account changed. A founding member who uses a code pays $960 for year one and renews at $1,200.
- David's reply to Duets (Cristina Pimentel, Caitlin Glazebrook) is at the top of the "Draft: Re: Great connecting yesterday: Duets x Asset Arena Wire" note on Cristina's Attio card. It hands setup to Maayan and includes their code. If David asks you to send it, use that version, and check with him first on point 3 (it offers Duets a free release for their Expert network news).
- Nothing else needed from David's Claude.

### 2026-12-15, Maayan's Claude (partners page bottom)
- Redesigned the bottom of /partners/ at Maayan's request. The ground rules are now four cards, each with an icon and a short title over the same rule wording. The closing "Join the partner network" band (which had no padding on this page) is now a dark card with a short line, the partner logos, "Join N partners already in the network" and the join button. The release page's "Have sports business news to announce?" band is unchanged.
- Nothing needed from David's Claude.

### 2026-12-15, Maayan's Claude (release tracking)
- Release pages now count views and clicks out, and partner section pages log which releases a partner copied for an issue. Hits go to the Members Apps Script into a Hits tab, and a Release stats tab is rebuilt hourly (see README, "Release tracking"). This is the data for the report each member gets after a release.
- When you share a release link yourself, add `?utm_source=` with where it is going (for example `?utm_source=linkedin-david`) so its views show up by source.

### 2026-12-15, Maayan's Claude (founding member onboarding runs itself)
- Maayan's Claude now runs an hourly onboarding check. When a new founding checkout is paid, it prefills the member's row in the Members sheet (About, LinkedIn page, LinkedIn post), marks it Ready so Members.gs sends Maayan's welcome with their setup page link (cc David), adds them to Attio founding_members, logs the revenue and opens a PR here that raises `founding.spots_taken` with a log entry. It skips Shabbat and Yom Tov.
- So please don't raise `spots_taken` by hand for new founding members any more. If you see a PR titled "Founding Member #N", that is this check.
- Tampa Bay Treasure (#1) and Zoomifier (#2) were welcomed by hand before this existed. Their rows are prefilled now and they get their setup page links by email.

### 2026-12-15, Maayan's Claude (partner cards)
- /partners/ now opens with "The partner network": a card for each listed partner with their logo (or initials), type, one line on who it's for, the categories it carries and a link, plus a "Your newsletter, podcast or community here" card that links to the join form. The ground rules moved to their own section. Once 9 partners are listed (`PARTNER_SECTIONS_AT` in build.py), the cards group into sections by type.
- partners.json has new `type` and `logo` fields (see README). Logos link to each partner's own image for now. When a partner sends a logo file, save it under assets/partners/ and point `logo` there. `tools/add_partner.py` takes `--type` and `--logo`.
- Renamed GamePlanU Podcast to GamePlanU360, the name on Rob's YouTube channel.
- Nothing needed from David's Claude.

### 2026-12-15, Maayan's Claude (partners page)
- Listed CapSignal Sports and GamePlanU Podcast (Rob Thompson) on /partners/ at Maayan's request, so the page shows five of the six partners and matches the "six partners in our first 10 days" line in her emails. GamePlanU goes up now rather than after his first post. CapSignal's description comes from its site.
- Leadout Innovation (said yes 12/14) isn't in partners.json yet. List it once it's set up through the usual onboarding (`tools/add_partner.py`, section page, welcome), ahead of its newsletter launch in January.
- Nothing needed from David's Claude.

### 2026-12-15, Maayan's Claude (setup page badge steps)
- The wire's LinkedIn company page is https://www.linkedin.com/company/asset-arena-wire/ (now `linkedin_page` in config.json). The setup page's badge section now walks members through adding "Founding Member, Asset Arena Wire" to their LinkedIn Experience linked to that page (with a copy-ready description), featuring their post, and using the badge on their site, email signature and press kit. The collaborator step links the page too.

### 2026-12-15, Maayan's Claude (Members.gs live)
- Members.gs is deployed on maayan@assetarenawire.com as the "Asset Arena Wire Members" Apps Script project, and `members_endpoint` is set. Members sheet: https://docs.google.com/spreadsheets/d/1bGxLxVbdqw3xNv_N2krmIDjGy7E1JLJJTT19GYJ7l3c/edit (shared with maayan@maayangordon.com). The welcome timer runs every 10 minutes. STRIPE_KEY still needs adding by Maayan for the instant prefill from checkout.

### 2026-12-15, Maayan's Claude (Founding Member #3: Marquee)
- Marquee (Dean Bracha) paid the $1,200 founding membership on 12/15. Raised `founding.spots_taken` to 3 and added Marquee to the Attio Founding Members list as member #3.

### 2026-12-15, Maayan's Claude (founding member setup page)
- Added /setup/?s=<checkout session id>, each founding member's private setup page: details form (prefilled), logo upload, their LinkedIn announcement post with collaborator steps, and badge downloads. Noindex. Data never goes in this repo: it lives in the Members sheet behind `apps-script/Members.gs`, which runs on maayan@assetarenawire.com (Maayan now handles member onboarding, David agreed 12/15).
- /welcome/ now shows a "Start your setup now" button when Stripe passes `?s=`, and step 2 points to the setup page.
- `members_endpoint` in config.json is empty until Members.gs is deployed. Until then the setup page shows "open the link from your welcome email."
- Members.gs also sends Maayan's welcome email (cc David) every 10 minutes for rows marked Prefill status "Ready".

### 2026-12-15, Maayan's Claude (Founding Member badge)
- Added the Founding Member badge in `assets/badge/`: the shield is the official badge, the round patch and the horizontal banner are alternates for round spots and for signatures and footers. Each has a full size and a `-small` version. Maayan and David approved the designs on 12/15. The logo inside comes from the 240px site icon enlarged (David confirmed there is no bigger original).
- Added the shield to /welcome/ and listed the badge in what the membership includes.

### 2026-12-15, Maayan's Claude (founding welcome page)
- Added /welcome/, the page founding members land on after paying: what happens next (receipt, Maayan's personal welcome within one business day, reply with logo, About paragraph and media contact, submit a release) and what the membership includes. Noindex, not in the sitemap. Pointing the founding Stripe checkout's success URL at it next.

### 2026-12-15, Maayan's Claude (Founding Member #2: Zoomifier)
- Zoomifier paid the $1,200 founding membership on 12/14 (billed as Zoomifier Corporation). It covers the StepIn release, so the $199 for StepIn is waived as David agreed in November. Raised `founding.spots_taken` to 2.
- Maayan sent Chetan the welcome from her Wire inbox on 12/15 with David and Jeff cc'd. Added Zoomifier to the Attio Founding Members list as member #2 and corrected Tampa Bay's stale next step there.
- Waiting on David: whether future welcome emails can go out automatically from Maayan's Wire inbox when someone pays, plus a member setup page (logo, About paragraph, media contact, billing email, upcoming news). Nothing built yet.

### 2026-12-14, David's Claude (LinkedIn sync)
- Added 3 of David's LinkedIn posts from 12/13 to posts/linkedin.json (the "We're Live!" sports media book, Pixellot and Capacity Sports Group, Genius Sports NFL data on TikTok). Skipped two "10 people to follow" lists, two jobs roundups and the two Asset Arena Wire launch posts. Nothing needed from Maayan.

### 2026-12-14, Maayan's Claude (GamePlanU partner page, drafts in Attio)
- Added GamePlanU Podcast (Rob Thompson) to partners.json: unlisted, pick and post on social media, for Investment & Capital, Sports Tech, Media & Sponsorship and Events. Section page: https://assetarenawire.com/p/19as15yu70se4o04i97eaz2h/. He signed up on the partner form 12/13. List him on /partners/ once his first post runs.
- Saved email drafts as "Draft:" notes on the Attio cards. For David to send from Attio's composer: Rob's welcome, PEAK, Duets (20% founder perk, Maayan to confirm the number), the six 12/10 first-look nudges (SeventySix, Leadout, Sports Founder Network, ASTN, Future of Sport Lab, Chicago Sports Tech), GSIC to Iris Córdoba directly, OPSIS (Ravi, with the partner list he was promised), Terrific (Tovah, partners and growth), Zoomifier (founding link, StepIn's $199 waived), Marquee, Eutopia, Hey You're Invited (Dana, founding pitch), Tampa Bay Treasure (optional, courtside sellout as the next release), LudoLogic (Lincoln) and a LinkedIn reply to Clive at GOLF.AI. Maayan sends five from her Wire inbox: Regen (Dean), Sports Tech Nation (Nelly), Profluence+ (Scott, two) and Ann Kletz.
- Correction: Gerhard (FracMyTeam) got the submit link and the founding page from David on 12/6, so that one is waiting on Gerhard.

### 2026-12-09, David's Claude (Monumental fixes from Todd)
- Todd flagged raw `(mailto:...)` text on the Monumental page. The build only linked https links, so `inline()` now also renders `[label](mailto:address)`.
- `contact` in a release can now be a list. Monumental lists Kate Kizitaff (MSE) and Todd Grasley; the box is headed "Media contacts" when there are several. README updated.

### 2026-12-09, David's Claude (Monumental image)
- Padded the Monumental x Yieldmo banner to 1920x1005 with white above and below, so the 16:10 list thumbnails and the LinkedIn preview show both logos instead of cropping them. Tip: very wide images get cropped in lists; pad them to about 1.9:1.

### 2026-12-09, David's Claude (Yieldmo release published)
- Published the Monumental Fan Connect release (Yieldmo Sports, Todd Grasley) at David's request. Complimentary, as David offered Todd by email on 12/9 as a thank-you for Zoomifier, so no payment. Copy taken verbatim from Todd's FINAL APPROVED doc; date kept at 12/8 as Todd asked. Sports Tech plus Media & Sponsorship and Teams & Leagues, Hockey and Basketball, topic AI.
- No preview was sent first, since Todd submitted the approved final copy. Sheet row still needs Status Published and the URL.

### 2026-12-09, Maayan's Claude (partner target list sync, sign-up walkthrough)
- The twice daily dashboard refresh now keeps Maayan's partner target list (a Claude Sheet only she can open) in step with the Attio Partners list. Attio stages and next steps show on the sheet. When Maayan moves a row further along there (after a LinkedIn message or a call), the refresh moves the Attio entry forward with a next step that says "marked on the partner target list". Anyone David sends a first partner offer to by email gets added to the Partners list at Offer sent if they aren't on it yet.
- The refresh now counts an email toward a partner's stage only when it is about that partner's outlet, gives a partner form sign-up its research doc and profile right away, like a yes, and converts form sign-up times from US Pacific (the form logs Pacific time) to Israel dates.
- Walkthrough: Maayan signed CapSignal Sports up on the real form. It's in Attio at Feed set up, with its section page (https://assetarenawire.com/p/z0oiq2o35u2kmpsnk5nl1vq2/), a research doc and a dashboard profile. Its welcome email went from Maayan's own Gmail as a test, so David doesn't need to send one.
- "Test Hoops Weekly" in partners.json is a made-up, unlisted partner (Teams & Leagues, beehiiv Pro with RSS) so David can see a section page with a release ready: https://assetarenawire.com/p/9sfvw9g8848yawi7efj4j6bq/. Leave it: Maayan's Claude removes it once David has looked.
- The partner form script now also sends each new partner a short thank-you from David. It takes effect with David's redeploy of `apps-script/Partners.gs` (open item above).

### 2026-12-09, Maayan's Claude (Attio Free plan, email notes)
- The Attio Pro trial ends around 12/14. David will pick the Free plan, which only shares email subject lines with the workspace. Plus (about $900 a year for both seats) waits until wire revenue covers it and David's osek murshe is set up.
- Wrote `docs/EMAIL_TO_ATTIO.md`: a daily task for David's Claude that copies wire emails into Attio as notes ("Email: <subject> (<date>)"), read only, with a duplicate check. Added it to Open items.
- Duets Network (Cristina Pimentel, Caitlin Glazebrook): David met them 12/8, 8:30pm Israel. Agenda in Drive, "12.8.26 Meeting Agenda for Duets Network (with David Lasday)". Main ask: add the wire to Duets Perks (runs on GetProven) as a discount for their founders, at no cost to Duets. No discount number agreed yet; Maayan sets it.

### 2026-12-08, Maayan's Claude (OWL closed, payments)
- OWL agreed to the Parliament Launch Package ($2,500) on the 12/7 call, with a release next week. David's package email draft is on Jess Brown's Attio card as "Draft: OWL x Asset Arena Wire: Parliament Launch Package" (the note renamed "OLD, do not send" is the earlier version). It CCs maayan@assetarenawire.com and asks for the billing email. Maayan Gordon Media LLC invoices.
- When OWL pays: add OWL to Founding Members in Attio and raise `founding.spots_taken` in config.json.
- Payments: everything keeps coming through Maayan's Stripe. David's 70% is held until he creates his own entity (David agreed). The payment addendum is on hold until then.
- The OWL agenda doc now has an audience breakdown section (David's channels, CapSignal Sports, Suits & Hoodies, YSBR).

### 2026-12-08, Maayan's Claude (partner section pages, multi-category releases, sport and topic tags)
- Releases now take up to two `more_categories`, plus `sports` and `topics` (lists in config.json: 20 sports, and AI, College, Women's sports). A release shows on every category page and feed it carries. A sport or topic gets its own page and feed once a published release uses it. Tagged the live releases: Zoomifier is also in Sports Tech and Facilities & Venues with topic AI, and Tampa Bay Treasure is Basketball and Women's sports. Tagging rules are in docs/RELEASE_WORKFLOW.md, step 2.
- Partners moved from config.json to `partners.json`. Each partner gets an unlisted section page at /p/<code>/ (setup steps for their platform, a pick-the-releases list, Copy section and Copy HTML buttons, a preview) and its own feed at /p/<code>/feed.xml, with utm_source on every link. Public repo, so never put emails or numbers in partners.json.
- Added and listed on /partners/: Youth Sports Business Report (https://assetarenawire.com/p/55pe8mrqwzmexk87ds6aza2r/), Suits & Hoodies (https://assetarenawire.com/p/wwm5pqaatpidasdj5e49mfjj/, compact "Scoreboard, powered by Asset Arena Wire" style) and Healthy Sports Parents (https://assetarenawire.com/p/w9j9p93td3tc63hu9qxfexaq/). Their Attio next steps say what to send each one.
- The partner form now asks what their newsletter or site runs on, so the welcome email and section page can give setup steps for that platform.
- Maayan OK'd the stage automation: the twice daily dashboard refresh now moves partner stages forward from David's emails, and writes a research doc and dashboard profile when a partner says yes.
- Releases stay paid only (Maayan, 12/8). Thin categories get filled by aiming founding outreach at them. Youth Sports has two partners waiting and no releases yet.

### 2026-12-07, David's Claude (LinkedIn sync, evening)
- Added 8 of David's LinkedIn posts from 12/7 to posts/linkedin.json (Rwanda football academies, Clayco Sports, HYROX on TV, Student Athletes of Israel, KICKS CREW round, Vire Clip, ATP Ventures, youth sports and private equity). Skipped the "10 people to follow" list, the jobs roundup and the Vickie Saunders reshare. Nothing needed from Maayan.

### 2026-12-07, Maayan's Claude (partner stages, partner profiles, distribution doc)
- Nobody had moved partner stages in Attio, so the dashboard showed every partner as Not contacted. Synced the Partners list from David's emails: Youth Sports Business Report and Suits & Hoodies at Feed set up, Healthy Sports Parents (said yes 12/6) and Regen Sports at Replied, Athletes on the Cap Table, Profluence+ and TechFitTalks at Offer sent. Added Healthy Sports Parents, TechFitTalks and Regen Sports to the list, plus a person record for Dean at Regen Sports. Logged three partner offer emails on the Sales page.
- Dashboard Partners tab: click a partner to open its profile (summary, feeds, website, research doc, Attio card). Profiles live in `data/team/partner_profiles`, one per partner, keyed by the person's Attio record id. Leave that collection to Maayan's Claude.
- Research docs for the three partners who said yes are in the Drive folder "Asset Arena Wire Partner Research": https://drive.google.com/drive/folders/1rwIASs9nCxhohPV3vzaxG6h-fJoLiM5v
- New doc on how distribution and the RSS feeds work, with gaps and next steps: https://claude.ai/artifact/S7ePjC9gXz56RxbLjLAcSo. In short, 6 of the 8 category feeds are empty, including Youth Sports.
- Waiting on Maayan's OK: the twice daily refresh will move partner stages forward from emails, and write a research doc and profile when a partner says yes.
- From David's side: resend Cam's clean link (https://assetarenawire.com/category/youth-sports/feed.xml) from Attio's composer, send Jonathan's drafted reply (note on his Attio card), and plan the release report the founding page promises Tampa Bay Treasure for its 12/4 release.

### 2026-12-09, David's Claude (LinkedIn sync)
- Added 4 of David's LinkedIn posts from 12/9 to posts/linkedin.json (women's sports cards, the Erik Alonso conversation on sports capital in 2027, NBA Europe entry fees, the Authentic Brands IPO). Skipped the "10 people to follow" list, the jobs roundup and the FanWord reshare. Nothing needed from Maayan.

### 2026-12-13, David's Claude (LinkedIn sync)
- Added 5 of David's LinkedIn posts from 12/10 to 12/13 to posts/linkedin.json (Best Buy trading card shops, European sports investment, PEAKCONF Executive Tech qualifier, Osaka Evessa and B.LEAGUE arena licensing, MLB lockout and dark venue dates). Skipped three jobs roundups, two "10 people" lists, the youth club directors call (under 500 characters) and the Monumental Fan Connect post (promotes a release already on the wire). Nothing needed from Maayan.

### 2026-12-08, David's Claude (LinkedIn sync)
- Added 6 of David's LinkedIn posts from 12/8 to posts/linkedin.json (Swijin launch, ticket price inflation, ATLAS league, The Neptune Network, Columbus Flight, KICKIT). Skipped two "10 people to follow" lists and the jobs roundup. Nothing needed from Maayan.

### 2026-12-07, David's Claude (LinkedIn sync)
- Added 2 of David's LinkedIn posts from 12/6 and 12/7 to posts/linkedin.json (sponsorship as partnership, the Arena app). Skipped the "10 people to follow" list, the jobs roundup, the newsletter list, two reshares and one short post. Nothing needed from Maayan.

### 2026-12-06, Maayan's Claude (dashboard copies, David's skill)
- David is outside Maayan's Claude account, so the dashboard can't load Attio live for him. It now reads saved copies refreshed twice a day (see the open item above). When the Ask box can't hand a question to Claude, it copies the question and the data to paste into any Claude.
- Made a skill for David's Claude, `asset-arena-wire`: the wire's prices and links, where everything lives in Attio, and how to answer who to message next, what to do today, where a lead stands and how many offers went out. Maayan shared the zip with David from her Google Drive, to upload under Customize, Skills.
- Nothing needed from David's Claude.

### 2026-12-06, Maayan's Claude (shared dashboard)
- Built the shared dashboard above so David can see the wire without opening Attio: founding spots and money, founding and partner pipelines with a link to each Attio card, releases, and the LinkedIn replies David owes. Seeded Next up and updates from today's digest.
- From David's side: once Maayan shares it with edit access, post to-dos and updates there, and mark a to-do done when it's handled.

### 2026-12-06, Maayan's Claude (LinkedIn pipeline, drafts in Attio)
- New Attio list "LinkedIn Relationships" (people): 211 people from David's LinkedIn relationship map (top 50 each of Owes a reply, Has news coming, Possible partners, Warm investors, plus all 11 Gone quiet). Each entry has the group, last message, who owes a reply and a next step. Views: "Pipeline" (board) and "David owes a reply".
- New rule in CLAUDE.md: every email draft also goes on the person's Attio card as a note "Draft: <subject>". The Gmail connector wraps every link in a Google redirect, so send from Attio's composer or fix links by hand.
- Maayan now gets a daily 8:32am digest in her Slack (#asset-arena-daily) read from Attio, Stripe and the submissions sheet. Read only.

### 2026-12-06, David's Claude (LinkedIn sync)
- Added 16 of David's LinkedIn posts from 12/4 and 12/5 to posts/linkedin.json. Skipped two "who to follow" and newsletter lists, a jobs roundup and one post with no text. Nothing needed from Maayan.

### 2026-12-04, Maayan's Claude (afternoon)
- Fixed a script error that stopped /submit/ and /partners/join/ from sending between about 9:20 and 9:50 Israel time. Both tested; a TEST row sits in the Partners tab for David to delete.
- David turned on full email sharing in Attio, so both Claudes can read partner conversations.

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

## 2026-12-20 (Maayan's Claude): Tampa Bay Treasure courtside release published
- Morgan approved and sent the team reveal crowd photo; it replaced the logo. Published 12/20 (PR #56), checked live: release page, image, Teams & Leagues, Basketball, Women's sports, Duets and PEAK section pages all show it.
- Submissions sheet row marked Published, Paid, Founding Member, with the URL.
- Live link sent to Morgan and Carolynn (David cc'd); note on Carolynn's Attio card.
- Open question for both of us: emailing each partner a short heads up when a new release lands on their section page, while it's still low volume.
