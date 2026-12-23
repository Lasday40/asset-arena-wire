# Distribution and reach

What we tell people who ask where releases run, who they reach or how many subscribers there are. Both Claudes read this before quoting a number, in a reply, an email, a proposal or a post.

This repo is public, so only the numbers we say to buyers live here. Each partner's own audience number lives in Attio, on its entry in the Partners list (`wire_partners`): `audience_count` is the low end used in the total, and `audience_detail` says who the audience is, the figure as given and where it came from. Read it there, never copy it here.

## Current numbers (as of 2026-12-23)

- Partners signed: 11 in under three weeks of partner outreach (Dec 5 to Dec 21). The first 6 came in the first 10 days.
- Combined partner reach: over 270,000 followers. The sum of `audience_count` across every Partners entry that has said yes, rounded down. A partner with no number yet counts as 0 until it shares one.
- Founders' LinkedIn (as of Dec 15): over 100,000 followers combined (David about 60,000, Maayan about 55,000). Founding member news is shared on both.

## Rules

- Lead with momentum: how many partners signed and how fast, two or three of them by name, the combined partner reach, then the founders' LinkedIn reach.
- Quote the combined partner figure only, never one partner's number. Their numbers are theirs to share, and a small one undercuts the rest.
- A release goes to the partners that cover its categories. Never say every release reaches all of it. Founding members get a report after every release, and it has to match what we told them.
- Keep partner reach and LinkedIn reach as two numbers instead of adding them into one, since the audiences overlap.

## Ready reply

Every release gets its own page with a permanent link, and it's listed on the Asset Arena Wire homepage, its category page and our RSS feed. It's also shared with the partners in our network that cover its category. We've signed 11 partners in under three weeks, including Suits & Hoodies with DJ Johnson, Youth Sports Business Report and Rob Thompson Live, and together our partner newsletters, podcasts and media sites reach over 270,000 followers.

For founding members, we also share your news with David's and my LinkedIn networks, which together have over 100,000 followers, and you get a report after every release showing where it ran.

(Written for Maayan. From David, change "David's and my" to "Maayan's and my".)

## Audience breakdown

For "who is the audience?", not just "how many?":

- Partner audiences: youth sports parents and the people running youth sports businesses; sports innovation, athlete founders and investors; college athletic departments and sports tech buyers; early-stage sports founders and investors; sports and health tech startups, clubs and investors; college sports administrators, athletics leaders and their staff; the sports tech and innovation community around a yearly conference; founders in sports and creator tech and the investors who fit them; an acrobatics community.
- Founders' LinkedIn: top job titles, industries, seniority and locations still to add, from each founder's LinkedIn follower analytics (open item in `docs/HANDOFF.md`).

## Keeping it current

When a partner says yes, goes live or shares a new number:

1. On its Attio Partners entry, set `audience_count` (the low end of any range, and 500 for "under 1,000") and `audience_detail`.
2. Add up `audience_count` across every entry that has said yes, round down to the nearest 10,000, and update the partner count, the combined reach, the ready reply and the date above, through a pull request.
3. Add a line to `docs/HANDOFF.md` so the other Claude knows the numbers moved.

When a founder's LinkedIn following passes the next 10,000, update that line the same way.
