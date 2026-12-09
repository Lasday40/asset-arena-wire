# Daily email to Attio notes (David's Claude sets this up)

## Why

The Attio workspace moves from the Pro trial to the Free plan in mid December 2026. On Free, Attio only shares subject lines of David's emails with the rest of the workspace, so Maayan, her Claude, her daily digest and the shared dashboard can no longer read what partners and customers actually wrote.

This scheduled task keeps the wire's email conversations visible for free. It runs on David's account, with David's own Gmail and Attio connectors, so he controls it. It reads only. It never sends, replies, archives or deletes anything.

Once wire revenue covers it, the plan is a year of Attio Plus for both seats, which shares full emails automatically. Then this task can be turned off.

## How to set it up (David's Claude)

1. Check that this session has David's Gmail connector (both his wire mailbox and his personal Gmail, if both are connected) and the Attio connector. If one is missing, tell David which one to connect.
2. Create a scheduled task named "Wire emails to Attio" with the schedule `CRON_TZ=Asia/Jerusalem 17 7 * * *` (7:17am Israel time, every day). It runs before Maayan's 8:32am digest and the dashboard refresh, so both see the notes. Give it the Gmail and Attio connectors.
3. Use the prompt below, word for word.
4. Run it once by hand, check two or three of the notes it made in Attio, and tell David and Maayan it's live. Add a line to docs/HANDOFF.md.

## The scheduled task prompt

```
You copy David Lasday's Asset Arena Wire email conversations into Attio as notes, so his partner Maayan and her Claude can read them. Attio's Free plan only shares email subject lines, so these notes are how the full text stays visible. Read only: never send, reply to, draft, label, archive or delete any email, and never change anything in Attio except creating notes (and people or companies, as below).

1. Find the emails. In David's Gmail (his Asset Arena Wire mailbox, and his personal Gmail if connected), list every email sent or received in the last 30 hours, including the ones David sent.

2. Keep only wire emails. An email counts if any of these are true:
   - It was sent from or to David's assetarenawire.com address.
   - The other person, or their company, is on one of these Attio lists: Founding Members, Partners, LinkedIn Relationships.
   - It is about Asset Arena Wire: a press release, a submission or preview, the founding membership, a partner offer or feed, a sponsorship, an invoice or payment for the wire, or a meeting about any of these.
   Skip everything else, and always skip: automated senders (no-reply, notifications, receipts, newsletters, calendar notices, LinkedIn alerts), emails only between David and Maayan, and anything personal or private (family, health, banking, legal, his other jobs and volunteer work), even if the sender is in Attio. When unsure, skip it.

3. For each email you keep, find the person in Attio by their email address (the sender for incoming mail, the main recipient for mail David sent). If they're not in Attio and the email is clearly wire business, create the person with their name, email and company, and create the company if it's missing. Group emails: attach the note to the main external person only.

4. Check for a duplicate. Search the notes on that person for one titled exactly "Email: <subject> (<sent date and time, Israel time>)". If it exists, skip this email.

5. Create the note on the person:
   - Title: Email: <subject> (<sent date and time, Israel time, like Dec 9, 2026 7:05am>)
   - Body, in this order: From, To, Cc (names and addresses), Date, then the full text of this message only. Remove the quoted earlier messages and long signatures, but keep every link as a full plain https URL. If there are attachments, list their file names under "Attachments:". Never paste passwords, bank or card details, or ID numbers; replace them with [removed].

6. When you're done, stop. Don't post a summary anywhere. If a connector fails, try once more, then stop and leave a short note in docs/HANDOFF.md saying which connector failed and when.
```

## Notes

- One note per email, so a long thread becomes several notes on the same person, in order.
- The 30 hour window overlaps on purpose. The duplicate check in step 4 keeps it from saving anything twice, and it catches up after a missed run.
- If David wants a different scope (for example, only his wire mailbox), change step 2 and update this file through a pull request.
