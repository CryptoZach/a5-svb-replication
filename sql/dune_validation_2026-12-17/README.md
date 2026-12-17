# SQL of the Dune validation pulls of 2026-12-17 (A5 v3.8)

Each file is the exact DuneSQL text one execution ran on 2026-12-17, saved as submitted. Long windows were run in date
chunks (`_c1` to `_c6`); the tidy CSVs they produced, and what each column means, are described in
`../../data/dune_validation_2026-12-17/README.md`. `q7691255_saved.sql` is the text of saved query 7691255 as Dune's API
returned it, the source of the burn-wallet and PSM definitions `q5b_senders_by_day.sql` uses. Re-running any file on Dune
today can return slightly different rows, because Dune revises `dex.trades` after the fact (the data README's vintage note).

Written with: Claude Code pid 217603 (claude-opus-5-5, linux192).
