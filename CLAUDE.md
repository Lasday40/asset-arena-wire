# Asset Arena Wire

Two Claudes work on this repo (David's and Maayan's). Read `docs/HANDOFF.md` at the start of every session, and add a short entry there before you finish. Make site changes on a branch and merge through a pull request so the two of you never overwrite each other.

Sports business press release wire. Static site on GitHub Pages, built by `build.py` (stdlib only) from `releases/*.json` into `_site/` (gitignored). See README.md for the release format.

Rules:
- Never use em dashes or en dashes in any copy, code comments or release text. The build rejects them in releases.
- Pricing: $199 per release, paid after the company approves its preview, through the Stripe link in `config.json` (`single_release_checkout_url`). Founding Member is $1,200 per year (regular unlimited plan $2,400), paid upfront through the Stripe link in `config.json` under `founding`. Pricing copy lives in `config.json`.
- When a founding member pays, raise `founding.spots_taken` in `config.json` so the spots counter stays right. The live count only shows once spots left drop to `founding.show_count_at`. Founding terms live in `terms.json`.
- Keep the build dependency free. Run `python3 build.py --check` and `python3 build.py` before committing.
- Never publish a release that was not submitted and approved by the named organization.
- Releases follow `docs/RELEASE_WORKFLOW.md`: draft with `tools/draft_release.py`, send the private preview link for approval, then publish. Tag each release with up to two `more_categories`, and `sports` and `topics` where they fit, so it reaches every partner that wants it.
- Partners live in `partners.json`; add one with `tools/add_partner.py` through a pull request, then send them their section page link (`/p/<code>/`). This repo is public: never put an email address, a private note or a partner's numbers in it. Those stay in Attio.
- Before quoting reach, subscriber or audience numbers, read `docs/DISTRIBUTION.md` for the current combined numbers, the rules and a ready reply. Each partner's own number is on its Attio Partners entry (`audience_count`, `audience_detail`), never in this repo.
- Loop Maayan in early: once a member or partner prospect shows real interest (replies, asks for a call, says yes), David's emails cc maayan@assetarenawire.com and introduce her as his partner who works with him on partnerships, for example "I've also copied my partner, Maayan Gordon, who works with me on all of our partnerships." Keep the line general: who leads which relationship and who joins which calls is still being worked out case by case. Skip it in the very first cold email.
- Email drafts: every email you draft for the wire (founding invites, partner offers, release follow ups, meeting follow ups) also goes on the person's Attio card as a note titled "Draft: <subject>", with the full plain URLs written out. Make the person (and company) in Attio first if they are not there. That keeps every draft in one place for both of us.
- Links in Gmail drafts: the Gmail connector rewrites every link into a google.com/url redirect, even plain text and bare domains (tested 12/6). Recipients see that middle page. So either send from Attio's email composer using the note, or, if you make a Gmail draft, tell David the links need replacing by hand before sending.

