# Demo video recorder

Records the product demo, one clip per feature, into `videos/vN/` (N auto-increments;
earlier versions are never overwritten). Each folder holds `NN-feature.mp4` clips,
`full.mp4` (all clips joined) and `README.txt` (what was recorded, any failures).

```
npm install && npx playwright install chromium     # once
docker compose exec backend python manage.py seed_demo_mail   # dummy client mail (once)
node record.mjs                  # full take → videos/vN/
SCENES=06,09 node record.mjs     # only some scenes
DRAFT=1 node record.mjs          # rehearsal → videos/_draft/ (overwritten)
```

Scenes 06 (HDFC import + auto-match) and 08 (GSTR-2B import) write to the database.
On a second take the statement shows as duplicates and the rows are already matched.

`overlay.js` adds the title cards, captions and a visible cursor, and blurs or hides
real Gmail data (the dashboard mailbox card and inbox threads with no linked party).
`assets/HDFC_Acct_Statement_Nov2026.xls` is a binary HDFC NetBanking-style statement,
built by `tools/make_hdfc_statement.py` (`uvx --with xlwt python tools/make_hdfc_statement.py out.xls`).
