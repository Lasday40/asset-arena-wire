# Asset Arena Wire

Two Claudes work on this repo (David's and Maayan's). Read `docs/HANDOFF.md` at the start of every session, and add a short entry there before you finish. Make site changes on a branch and merge through a pull request so the two of you never overwrite each other.

Sports business press release wire. Static site on GitHub Pages, built by `build.py` (stdlib only) from `releases/*.json` into `_site/` (gitignored). See README.md for the release format.

Rules:
- Never use em dashes or en dashes in any copy, code comments or release text. The build rejects them in releases.
- Pricing: $199 per release, paid after the company approves its preview, through the Stripe link in `config.json` (`single_release_checkout_url`). Founding Member is $1,200 per year (regular unlimited plan $2,400), paid upfront through the Stripe link in `config.json` under `founding`. Pricing copy lives in `config.json`.
- When a founding member pays, raise `founding.spots_taken` in `config.json` so the spots counter stays right. The live count only shows once spots left drop to `founding.show_count_at`. Founding terms live in `terms.json`.
- Keep the build dependency free. Run `python3 build.py --check` and `python3 build.py` before committing.
- Never publish a release that was not submitted and approved by the named organization.
- Releases follow `docs/RELEASE_WORKFLOW.md`: draft with `tools/draft_release.py`, send the private preview link for approval, then publish.
