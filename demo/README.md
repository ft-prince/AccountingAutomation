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
REJOIN=v2 node record.mjs        # rebuild v2/full.mp4 from its clips
```

Scenes 06 (HDFC import + auto-match) and 08 (GSTR-2B import) write to the database.
A retake re-imports rows already in the database as duplicates; extend
`tools/make_hdfc_statement.py` with new rows first so auto-match has something to show.

`overlay.js` adds the title cards, captions and a visible cursor. Screens are recorded
as-is, with nothing masked; the connected mailbox and its real threads appear on screen.
Clips cross-fade into each other in `full.mp4`. To fix one clip: `DRAFT=1 SCENES=09 node record.mjs`,
copy it into `videos/vN/`, then `REJOIN=vN node record.mjs`.
`assets/HDFC_Acct_Statement_Nov2026.xls` is a binary HDFC NetBanking-style statement,
built by `tools/make_hdfc_statement.py` (`uvx --with xlwt python tools/make_hdfc_statement.py out.xls`).
