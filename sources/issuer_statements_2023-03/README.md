# Issuer statements behind Table A5, March 2023 (A5 v3.8 capture)

Captured 2026-12-17 with the program's in-house headed browser (`scripts/cz_acquire_headed.py url <URL> --meta --text
--links --json`: a fresh throwaway Chrome profile, no cookies or logins) for the v3.8 revision (take-in row S2:005:47).
Each capture is the rendered page text (`<name>.txt`), the acquirer's full JSON record with the page title and links
(`<name>.acquire.json`), and a sidecar (`<name>.txt.fetched_at`) with the fetch time, URL, byte count and sha256 of the
`.txt`. The rendered text is the source of record here; no raw HTML was saved, so a quotation below gives its
character offset in the `.txt`.

| File | Publisher and dateline | URL | What the paper relies on (verbatim) |
|---|---|---|---|
| `gemini_theblock.txt` | The Block, "Gemini had no customer funds, GUSD at Signature Bank", March 13, 2023, 10:04 AM EDT (14:04 UTC) | https://www.theblock.co/post/219292/gemini-had-no-customer-funds-gusd-at-signature-bank | offset 3376: "Gemini said it currently has no money deposited at Signature Bank. All customer funds are held at JPMorgan, Goldman Sachs and State Street Bank."; offset 3753: "Some GUSD reserves are also at Fidelity." |
| `trueusd_dlnews.txt` | DL News, "Stablecoin with 40% of its reserves in Signature defies bank crisis fallout", 14 March 2023 at 11:53 (no zone stated) | https://www.dlnews.com/articles/regulation/trueusd-signature-bank-reserves-stablecoin-svb-usdc/ | offset 1820: "TrueUSD's website showed that almost $800 million, or 40% of TUSD's total bank balances, was in deposits at Signature Bank as of Monday." (Monday was March 13, 2023) |

Neither capture names the legal entity or the account type behind the balances; they say "customer funds", "GUSD
reserves" and "deposits". The DL News text does not use the word "attestation"; Table A5's description of TrueUSD's
figure as its real-time attestation rests on the 2026-06-10 issuer table's reading of the article's screenshot, which
a text capture does not hold.

Not captured on 2026-12-17 (each attempt is recorded under the program's evidence folder
`handoff/evidence/a5_v38_followthrough_2026-12-17/captures/`): the Wayback Machine refused connections from the
capturing host (linux192), and CoinDesk answered HTTP 429 from a security checkpoint, so the issuers' own statements
(Paxos, Gemini, Tether, Circle), the CoinDesk, Cointelegraph, Decrypt, U.Today and CryptoSlate articles cited in
`data/issuer_exposure_2026-06-10.json`, and TrueUSD's attestation page remain uncaptured here.

Written with: Claude Code pid 217603 (claude-opus-5-5, linux192); captures by its Sonnet subagent.
