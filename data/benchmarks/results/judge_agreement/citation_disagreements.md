# Citation disagreements and labellers

Analysis of the filled `sheet.csv` against `key.json` and the judge's saved assertions.

- Rows where the judge said the citation does not support the statement and the human said it
  does: **25**. In **25 of 25** the cited passages back some of the item's
  assertions but not all (40 of 105 assertions lack a cited passage); in none is the citation
  wholly wrong. The judge fails the whole item when one assertion is backed only by an uncited
  neighbouring passage; humans judged the statement as a whole.
- Labellers: L001-L025 Nandhini (verdict agreement with the judge
  16/25), L026-L050 Srividhya
  (17/25).
- `ps` in the submitted `sheet.xlsx` was read as `partially_supported` (the notes on those rows
  confirm it); `sheet.csv` holds the normalised labels.
