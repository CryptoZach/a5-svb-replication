# SVB and Silvergate timeline sources, March 8 to 12, 2023 (A5 primary-source capture)

Captured 2026-10-27 between 01:40:38Z and 02:07:52Z (UTC) to check the A5 timeline paragraph against primary
records before any manuscript edit. Nothing here is committed, and no existing file was edited.

**Written with:** Claude Code pid 3512681 (claude-opus-5-5, pop-os)

## How the files were captured

- Every file was fetched with `curl` using the User-Agent `Tokenization Systems research (tokenization.systems)`.
  No email address appeared in any User-Agent, header, or URL. `scripts/acquire_evidence.sh` was deliberately not
  used for sec.gov, because it sends a contact email address in its SEC User-Agent.
- SEC EDGAR served HTTP 200 to that User-Agent on every request (18 requests). EDGAR did not refuse.
- Each captured file `<file>` has a sidecar `<file>.fetched_at` giving the UTC fetch time, URL, HTTP status,
  content type, byte count, sha256, and User-Agent.
- `derived_text/` holds machine renderings used only for line and page citation. HTML was rendered with
  `derived_text/html2text.py` (Python standard library `html.parser`, one output line per block element;
  `python3 -I html2text.py <in> <out>`). PDFs were rendered with `pdftotext -layout` (poppler); pages are
  separated by form feeds, so "PDF page N" below is the Nth form-feed page. The captured original is the source
  of record; a derived line number is a locator, not a quotation source.
- Raw scratch captures (including HTTP response headers for every request) remain at
  `~/.local/state/cryptozach/tmp/svb_timeline_3512681/` on pop-os.

## Time-zone basis (every conversion rests on a zone stated in a captured record)

- EDGAR's Atom feeds state offsets explicitly: `2023-03-08T17:16:05-05:00` (SVB 8-K) and
  `2023-03-08T16:30:27-05:00` (Silvergate 8-K). The filing index "Accepted" fields carry the same clock times.
- PR Newswire states `16:06 ET` and, in its JSON-LD, `"datePublished": "2023-03-08T21:06:00Z"`.
- Business Wire (archived) states `04:30 PM Eastern Standard Time` and `datetime="2023-03-08T21:30:00Z"`.
- The FDIC Chairman's testimony states `11:15 a.m., EST` for March 10.
- The Federal Reserve release states `6:15 p.m. EDT` for March 12 (EDT is UTC-4).
- Wayback Machine capture times are UTC (`memento-datetime: ... GMT`).

## Findings

### (a) SVB's announcement of the securities sale, the loss, and the capital raise: Wednesday, March 8, 2023

| Event | Eastern | UTC | Source (file, line or page) |
|---|---|---|---|
| Offerings press release distributed (PR Newswire) | 16:06 EST, Mar 8 | 21:06 UTC, Mar 8 | `prnewswire_svb_offerings_20230308_301766247.html` raw lines 77 and 1293; derived line 427 |
| Form 8-K (Items 7.01, 9.01) accepted by EDGAR | 17:16:05 EST, Mar 8 | 22:16:05 UTC, Mar 8 | `sec_svb_8k_20230308_0001193125-23-064680-index.htm` raw line 81; Atom `sec_svb_8k_filing_list_atom_dateb20230310.xml` raw line 84 |

Verbatim:

- PR Newswire page: "Mar 08, 2023, 16:06 ET" (raw line 1293) and `"datePublished": "2023-03-08T21:06:00Z"` (raw line 77).
- Filing index: "Accepted ... 2023-03-08 17:16:05" (raw line 81). SEC header: `<ACCEPTANCE-DATETIME>20230308171605`
  (`sec_svb_8k_20230308_0001193125-23-064680-index-headers.html`, derived line 4). Atom: `<updated>2023-03-08T17:16:05-05:00</updated>` (raw line 84).
- Exhibit 99.1 (press release), `sec_svb_8k_20230308_ex99-1_d430920dex991.htm` raw lines 26 to 27 (derived 15 to 16):
  "Additionally, earlier today, SVB completed the sale of substantially all of its available for sale securities
  portfolio. SVB sold approximately $21 billion of securities, which will result in an after tax loss of
  approximately $1.8 billion in the first quarter of 2023."
- 8-K Item 7.01, `sec_svb_8k_20230308_d430920d8k.htm` raw line 77 (derived 56): "The AFS portfolio sale, which was
  completed today, will result in an after-tax loss of approximately $1.8 billion in the first quarter."
- Capital raise, Exhibit 99.3 (investor letter), `sec_svb_8k_20230308_ex99-3_d430920dex993.htm` raw lines 34 to 35
  (derived 15 to 16): "commenced an underwritten public offering, seeking to raise approximately $1.75 billion
  between common equity and mandatory convertible preferred shares. As a part of this capital raise, General
  Atlantic, a leading global growth equity fund and longstanding client of SVB, has committed to invest $500
  million on the same economic terms as our common offering for a total raise of $2.25 billion."
- Exhibit 99.2 (mid-quarter update), raw lines 82 to 83 (derived 67 to 68): "AFS Sale Size $21 billion" and
  "Preliminary Estimated $(1.8) billion (after-tax) 1 Realized Loss"; it lists "Securities Sold US Treasuries and
  Agency securities".
- The SVB release texts (Exhibits 99.1 to 99.3) state no clock time; the only stated time is PR Newswire's
  distribution stamp above.
- All SVB filings of March 8 (`sec_svb_all_filings_list_atom_dateb20230313.xml`): the 8-K at 17:16:05 EST is the
  first; the free writing prospectuses follow from 20:34:32 EST (raw line 206) and the 424B2 supplements at 21:51:38 and 21:54:02 EST.
- Fed Board staff paper (FEDS 2025-078), PDF page 3 (printed page 1), derived lines 78 to 79: "That same evening,
  the tech-focused Silicon Valley Bank (SVB) announced an equity raise of about $2 billion".

Exhibit numbering note: per 8-K Item 9.01, Exhibit 99.1 is the "Press Release of SVB Financial Group Announcing
Commencement of Offerings"; the "Strategic Actions / Q1'23 Mid-Quarter Update" is Exhibit 99.2 and the
"Investor Letter" is Exhibit 99.3. All three are captured.

### (b) The roughly 60 percent stock decline: Thursday, March 9, 2023

- FDIC Chairman Gruenberg, Senate Banking testimony, March 27, 2023,
  `fdic_testimony_gruenberg_20230327_spmar2723.html` raw line 1193 (derived line 131): "On the same day that
  Silvergate Bank announced its self-liquidation, SVB announced that it had sold substantially all of its
  available-for-sale securities portfolio at a $1.8 billion after tax loss." ... "The following day, SVB’s share
  price dropped 60 percent." Session (regular or after hours): not stated.
- FDIC Chairman Gruenberg, speech, May 17, 2024, `fdic_speech_gruenberg_20240517_lessons_learned.html` raw line 1184
  (derived line 119): "Then, on Thursday, March 9, shares of SVB fell 60 percent, and it experienced a run by
  uninsured depositors." Session: not stated.
- Fed Board staff paper, Seay and Kimble, FEDS 2025-078, `frb_feds_2025-078_seay_kimble_pricing_tail_risks.pdf`
  PDF page 3 (printed page 1), derived lines 80 to 81: "SVB’s acute need for equity shocked market participants
  and by Thursday close, its stock price dropped more than 60 percent as depositors ran." This dates the decline
  to the Thursday (March 9) close. Its PDF page 1 (derived line 34) notes the analysis is the authors' and does not
  "indicate concurrence by other members of the research staff or the Board of Governors."
- No captured source says the 60 percent fall occurred in after-hours trading.
- Not found in: the Barr report, GAO-23-106736, the Fed OIG material loss review, or the DFPI order (none states
  a stock-price change for March 9).
- Secondary only (local corpus, not official): `research_content/cited_research/tier_2/hernandez_cruz_2024_stablecoin_transparency_svb/hernandez_cruz_2024_stablecoin_transparency_svb.md`
  line 141: "9 March 2023: SVB’s stock falls more than 60% at the stock market opening [59]." (citing Reuters).

### (c) Closure and FDIC receivership: Friday, March 10, 2023

- Closure time, FDIC Chairman's testimony, same file, raw line 1193 (derived line 132): "At 11:15 a.m., EST, on
  March 10, 2023, SVB was closed by the CADFPI, which simultaneously appointed the FDIC as receiver."
  That is 11:15 EST, which is 16:15 UTC.
- GAO-23-106736 Table 8 (corpus, printed page 38) corroborates the clock time without a zone: "SVB was closed by
  the California Department of Financial Protection and Innovation, which appointed FDIC as receiver (11:15 a.m.)."
- FDIC PR-16-2023, `fdic_pr-16-2023_pr23016_live.html` derived lines 108 to 117: "March 10, 2023", "For Immediate
  Release", and "Silicon Valley Bank, Santa Clara, California, was closed today by the California Department of
  Financial Protection and Innovation, which appointed the Federal Deposit Insurance Corporation (FDIC) as
  receiver." It states no clock time.
- DFPI order, tender of appointment, and order of liquidation: each dated March 10, 2023 with no clock time
  (`dfpi_order_taking_possession_svb_20230310.pdf` PDF page 2 "DATED: March 10, 2023"; tender PDF page 1; liquidation
  PDF page 2). The DFPI press release (`dfpi_press_release_svb_20230310.html` derived lines 212 to 214) states
  no clock time; its `article:published_time` value `2023-03-10T08:00:00+00:00` is 00:00 Pacific, a date-only
  CMS value, not an event time.
- Earliest public archive of PR-16-2023: Wayback CDX `wayback_cdx_fdic_pr23016_first3_alltime.json` line 2 and
  `wayback_cdx_fdic_pr23016_20230310.json` line 2 give `20230310164633`; the capture's headers
  (`wayback_20230310164633_fdic_pr23016.http_response_headers.txt`) give `memento-datetime: Fri, 10 Mar 2023
  16:46:33 GMT` (line 29) and the FDIC origin server's `x-archive-orig-date: Fri, 10 Mar 2023 16:46:23 GMT`
  (line 9). The archived page's title is "FDIC: PR-16-2023 3/10/2023" (derived line 1). So the release was public
  by 16:46:23 UTC (11:46:23 EST).
- The FDIC announcement's own clock time: NOT ESTABLISHED. No captured source states it.
- Corpus corroboration of "morning": FDIC, Options for Deposit Insurance Reform (May 1, 2023), printed page 6:
  "The California Department of Financial Protection and Innovation closed the bank on Friday morning, March
  10, and appointed the FDIC as receiver. The FDIC’s announcement on Friday morning of its appointment as receiver
  for SVB indicated that uninsured depositors of SVB would receive an advance dividend". Barr report, printed
  page 24 (the printed line-end hyphen in "Depart- ment" joined): "The California Department of Financial
  Protection and Innovation (CDFPI) closed SVB on the morning of March 10 and appointed the FDIC as receiver."
- SVB's own receivership 8-K (Items 1.03, 8.01) was accepted 2023-03-10 17:23:03 EST, 22:23:03 UTC
  (`sec_svb_8k_20230310_0001193125-23-067777-index.htm` raw line 81; Atom raw line 62). Its text states no time.

### (d) Joint Treasury, Federal Reserve, and FDIC statement: Sunday, March 12, 2023

- `frb_pressrelease_monetary20230312b_joint_statement.htm` raw line 1342 (derived line 293): "For release at 6:15
  p.m. EDT". That is 18:15 EDT, which is 22:15 UTC. The Bank Term Funding Program release carries the same line
  (`frb_pressrelease_monetary20230312a_btfp.htm` raw line 1338, derived line 290).
- GAO-23-106736 Table 9 (corpus, printed page 39), no zone stated: "(6:15 p.m.) Secretary of the Treasury, FDIC,
  and Federal Reserve made a public announcement of the authorization of systemic risk exception."
- FDIC PR-17-2023 (derived line 116 "For release") and Treasury jy1337 state no clock time.

### Silvergate: intent to wind down and liquidate, Wednesday, March 8, 2023

| Event | Eastern | UTC | Source |
|---|---|---|---|
| Business Wire release | 16:30 EST, Mar 8 | 21:30 UTC, Mar 8 | `wayback_20230308222713_businesswire_silvergate_20230308005795.html` raw lines 255 to 256; derived line 4 |
| Form 8-K (Items 7.01, 8.01, 9.01) accepted | 16:30:27 EST, Mar 8 | 21:30:27 UTC, Mar 8 | `sec_silvergate_8k_20230308_0001312109-23-000058-index.htm` raw line 81; Atom `sec_silvergate_filing_list_atom_dateb20230315.xml` raw line 54 |

- Business Wire (archived copy captured 2023-03-08 22:27:13 UTC): "March 08, 2023 04:30 PM Eastern Standard Time"
  and `itemprop="datePublished" content="2023-03-08T21:30:00Z"`.
- EDGAR: "Accepted ... 2023-03-08 16:30:27"; Atom `<updated>2023-03-08T16:30:27-05:00</updated>`; SEC header
  `<ACCEPTANCE-DATETIME>20230308163027`.
- 8-K Item 7.01 (`sec_silvergate_8k_20230308_si-20230308.htm` derived line 45): "On March 8, 2023, Silvergate Capital
  Corporation (the "Company"), the holding company for Silvergate Bank (the "Bank"), issued a press release
  announcing its intent to wind down operations and voluntarily liquidate the Bank".
- Exhibit 99.1 (derived lines 9 to 10): "3/8/2023" and "Silvergate Capital Corporation ... today announced its
  intent to wind down operations and voluntarily liquidate the Bank". The exhibit text states no clock time.
- FEDS 2025-078, PDF page 3 (printed page 1), derived lines 75 to 76: "In an after-hours press release on
  Wednesday, March 8, 2023, Silvergate Capital announced it would be winding down Silvergate Bank".
- Against A5's placebo anchor of 2023-03-08 00:00 UTC (19:00 EST on March 7): the anchor precedes the Business
  Wire release by 21 h 30 m and the 8-K acceptance by 21 h 30 m 27 s. SVB's release (21:06 UTC) and Silvergate's
  release (21:30 UTC) fall in the same UTC hour, 21:00 to 22:00.

## Discrepancies with the A5 wording

Paper text checked: "On March 9 at approximately 20:00, SVB announced a $1.8 billion loss on a Treasury-portfolio
sale, and its stock fell 60 percent in after-hours trading. On March 10 at approximately 16:40 (11:40 a.m.
Eastern), California closed SVB and the FDIC announced receivership; the release was publicly archived by 16:46."
and "On March 12 at 18:15 Eastern (22:15 UTC, hour +49)".

1. Date of the announcement: the sources give March 8, not March 9.
2. Time of the announcement: 21:06 UTC (PR Newswire, 16:06 EST) and 22:16:05 UTC (8-K acceptance), not about
   20:00 UTC. No captured source supports 20:00 UTC on either day.
3. "fell 60 percent in after-hours trading": no captured source says after hours. The FDIC gives March 9 ("the
   following day"); FEDS 2025-078 gives "by Thursday close".
4. Loss wording: the filings say an "after tax loss of approximately $1.8 billion" on the sale of "substantially
   all" of the available-for-sale portfolio ("approximately $21 billion"); Exhibit 99.2 lists the securities sold
   as "US Treasuries and Agency securities", and the DFPI order describes "U.S. treasuries and mortgage-backed
   securities". "Treasury-portfolio sale" is narrower than either.
5. Closure time: 11:15 a.m. EST, which is 16:15 UTC (FDIC testimony; GAO gives 11:15 a.m. with no zone), not about
   16:40 UTC (11:40 a.m.). The FDIC announcement's own time is NOT ESTABLISHED; the release was public by 16:46:23
   UTC.
6. "publicly archived by 16:46": confirmed (first Wayback capture 16:46:33 UTC).
7. March 12 at 18:15 Eastern (22:15 UTC): confirmed ("For release at 6:15 p.m. EDT").
8. Source wording difference: the PR Newswire text reads "completed the sale of substantially of its available for
   sale securities portfolio" (raw line 1406), while the 8-K exhibit reads "substantially all of its".

## File inventory

Fetched 2026-10-27 (UTC). Each file below has a `.fetched_at` sidecar.

| File | URL | Fetched (UTC) | sha256 | What it establishes |
|---|---|---|---|---|
| sec_svb_8k_filing_list_atom_dateb20230310.xml | https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000719739&type=8-K&dateb=20230310&owner=include&count=40&output=atom | 01:45:17Z | 4bda885f4400d4fa6a71372b10be82b69f6128dadeb516a08a0f671681f56686 | SVB 8-K acceptance times with UTC offsets: 2023-03-08T17:16:05-05:00, 2023-03-10T17:23:03-05:00 |
| sec_svb_all_filings_list_atom_dateb20230313.xml | https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000719739&type=&dateb=20230313&owner=include&count=40&output=atom | 01:45:47Z | 701809f6a5720f34677873e75cf5a4e1fad326de973d7ec0574dc9aa3e5f1b12 | 8-K is SVB's first March 8 filing; FWPs and 424B2s follow from 20:34:32 EST |
| sec_svb_8k_20230308_0001193125-23-064680-index.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523064680/0001193125-23-064680-index.htm | 01:41:30Z | 2ad4b5b521dfb4ac3ae262bcec315af0672c78390536e88e7a532a581a9d2a7b | Filing index: Filing Date 2023-03-08, Accepted 2023-03-08 17:16:05, Items 7.01 and 9.01 |
| sec_svb_8k_20230308_0001193125-23-064680-index-headers.html | https://www.sec.gov/Archives/edgar/data/719739/000119312523064680/0001193125-23-064680-index-headers.html | 01:42:35Z | bc5e1a573e100e7b480ad8cba12dc587ce8f3ae68ebe5d664cdacb84bf1ec1c7 | SEC header ACCEPTANCE-DATETIME 20230308171605 |
| sec_svb_8k_20230308_d430920d8k.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523064680/d430920d8k.htm | 01:42:24Z | 114c911c8acaf80b19aeae31fb441afc42400678efdad49088510a20ec5d7b72 | 8-K text: offerings, AFS sale "completed today", after-tax loss about $1.8 billion; exhibit list |
| sec_svb_8k_20230308_ex99-1_d430920dex991.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523064680/d430920dex991.htm | 01:42:30Z | d165f2ee55372758b90d39627c85dee323ce56054093f5fd8e9895ee560fede4 | Press release: about $21 billion sold, after tax loss about $1.8 billion; offerings |
| sec_svb_8k_20230308_ex99-2_d430920dex992.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523064680/d430920dex992.htm | 01:42:32Z | 65f6f32a1ec55c2f1d14365936401b995f7591a52946f3bfd9e11a6c49e4c210 | Mid-quarter update (text layer): AFS sale $21 billion, $(1.8) billion after-tax; securities sold |
| sec_svb_8k_20230308_ex99-3_d430920dex993.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523064680/d430920dex993.htm | 01:42:33Z | 7e30cf2aa012d90b02a66dab51152b5392393a4018c175a98643e5384c6a806e | Investor letter: $1.75 billion offering plus $500 million General Atlantic, total $2.25 billion |
| sec_svb_8k_20230310_0001193125-23-067777-index.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523067777/0001193125-23-067777-index.htm | 01:41:37Z | 2ee064ac9496b49b9ec4a968c44ce0105de4437f50e986a8d56d79d22d69452f | Receivership 8-K accepted 2023-03-10 17:23:03 (Items 1.03, 8.01) |
| sec_svb_8k_20230310_0001193125-23-067777-index-headers.html | https://www.sec.gov/Archives/edgar/data/719739/000119312523067777/0001193125-23-067777-index-headers.html | 01:42:38Z | 06657acb79cf39553f76a49c6f09e14800799f53df7200b573156795a9f592c4 | SEC header ACCEPTANCE-DATETIME 20230310172303 |
| sec_svb_8k_20230310_d450664d8k.htm | https://www.sec.gov/Archives/edgar/data/719739/000119312523067777/d450664d8k.htm | 01:42:36Z | 88358b5fa8a68f097cf94defe7ca6d56b385c84fce9a4d311ff092bd80656df6 | Bank closed March 10 by DFPI, FDIC receiver; no clock time; offerings terminated |
| sec_silvergate_filing_list_atom_dateb20230315.xml | https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001312109&type=&dateb=20230315&owner=include&count=40&output=atom | 01:47:37Z | 0f56c062b3e7a67bf576f418c71216af1ad3eb87f8675b333bd77fd148754d32 | Silvergate 8-K acceptance with offset: 2023-03-08T16:30:27-05:00 |
| sec_silvergate_8k_20230308_0001312109-23-000058-index.htm | https://www.sec.gov/Archives/edgar/data/1312109/000131210923000058/0001312109-23-000058-index.htm | 01:47:55Z | 8b7730550c5769ff264b563d6c8882f7922de7812ac4a3571f7daeebe72c049f | Filing index: Accepted 2023-03-08 16:30:27, Items 7.01, 8.01, 9.01 |
| sec_silvergate_8k_20230308_0001312109-23-000058-index-headers.html | https://www.sec.gov/Archives/edgar/data/1312109/000131210923000058/0001312109-23-000058-index-headers.html | 01:47:58Z | bdc71463c7eccc5ef9f5c264aeb81e1a47d64a990542d537e4c585a0eda7d5a5 | SEC header ACCEPTANCE-DATETIME 20230308163027 |
| sec_silvergate_8k_20230308_si-20230308.htm | https://www.sec.gov/Archives/edgar/data/1312109/000131210923000058/si-20230308.htm | 01:48:17Z | 946930e4ad1a3a6c32788bd6307b545f776862ee18852e7d03ce5aedb8e7d4ae | 8-K: March 8 press release on wind-down and voluntary liquidation |
| sec_silvergate_8k_20230308_ex99-1_ex991sipressrelease3x8x23.htm | https://www.sec.gov/Archives/edgar/data/1312109/000131210923000058/ex991sipressrelease3x8x23.htm | 01:48:19Z | ee109b7c1d67dc4fd041dbdc226201f23101b209369fc05595b586df39dfd9a8 | Press release dated 3/8/2023; no clock time |
| prnewswire_svb_offerings_20230308_301766247.html | https://www.prnewswire.com/news-releases/svb-financial-group-announces-proposed-offerings-of-common-stock-and-mandatory-convertible-preferred-stock-301766247.html | 02:07:52Z | a0bd4f573169e8e8364d168f2d4471fe0f40bbb0689955bd82bc877d5766c5dd | SVB release distributed Mar 08, 2023, 16:06 ET (datePublished 2023-03-08T21:06:00Z) |
| wayback_20230308222713_businesswire_silvergate_20230308005795.html | https://web.archive.org/web/20230308222713id_/https://www.businesswire.com/news/home/20230308005795/en/ | 02:05:46Z | 417fa85e25c6365855c78b781f968abac5411bb583178bcee6ce6095e2950d9f | Silvergate release: March 08, 2023 04:30 PM Eastern Standard Time (2023-03-08T21:30:00Z) |
| wayback_20230308222713_businesswire_silvergate_20230308005795.http_response_headers.txt | same as above | 02:05:46Z | fbf8f262a9e5b3dddcbbe81781a5262a1344e767610ed3db9095fe724fe00956 | memento-datetime of that capture: Wed, 08 Mar 2023 22:27:13 GMT (Set-Cookie removed) |
| wayback_cdx_businesswire_silvergate_20230308005795.json | https://web.archive.org/cdx/search/cdx?url=businesswire.com/news/home/20230308005795/en*&output=json&fl=timestamp,original,statuscode,digest&limit=4 | 02:05:00Z | a642e43687bb4e78564a69e9812da2be5df3a43efe67caeb95f849715a576a64 | Earliest archive capture of the Business Wire page: 20230308222713 |
| fdic_testimony_gruenberg_20230327_spmar2723.html | https://www.fdic.gov/news/speeches/2023/spmar2723.html | 01:47:11Z | 9588776a178a72bb3e5d46df6b00539fbf3830b8ef39286fd76903650822c61d | 60 percent drop "the following day"; closure "At 11:15 a.m., EST, on March 10, 2023" |
| fdic_speech_gruenberg_20240517_lessons_learned.html | https://www.fdic.gov/news/speeches/2024/lessons-learned-us-regional-bank-failures-2023 | 01:47:09Z | 0aeb2f8451e8a611346557cd6ef1031bdc7f1ad46b6bfcc017bd955123292927 | "on Thursday, March 9, shares of SVB fell 60 percent"; March 8 loss announcement |
| fdic_pr-16-2023_pr23016_live.html | https://www.fdic.gov/news/press-releases/2023/pr23016.html | 01:53:35Z | 35ac9a592ca6eeaf0f3ee4abbfd325e97cd7c1ef8bff4a50651df16e04238a88 | Receivership release, March 10, 2023; no clock time |
| fdic_pr-17-2023_pr23017_live.html | https://www.fdic.gov/news/press-releases/2023/pr23017.html | 01:53:37Z | 7665e4bc7f477c0bec95231207647b45f43889310d8d2f3379afbfefb95409e0 | Joint statement on FDIC site; March 12; no clock time |
| wayback_cdx_fdic_pr23016_20230310.json | https://web.archive.org/cdx/search/cdx?url=fdic.gov/news/press-releases/2023/pr23016.html&from=20230310&to=20230311&output=json&fl=timestamp,original,mimetype,statuscode,digest,length | 01:55:13Z | af0c1ccb243357584e70be3efc40469b7757f744752a8365a33bb6cabe4e42ae | All March 10 to 11 captures of PR-16-2023; first 20230310164633 |
| wayback_cdx_fdic_pr23016_first3_alltime.json | https://web.archive.org/cdx/search/cdx?url=fdic.gov/news/press-releases/2023/pr23016.html&output=json&fl=timestamp,original,statuscode,digest&limit=3 | 01:55:37Z | 802de2ff08c18a0eed7cce23725a970dbeb63723033261b8b2a0e12227052cf2 | No capture of PR-16-2023 exists before 20230310164633 |
| wayback_20230310164633_fdic_pr23016.html | https://web.archive.org/web/20230310164633id_/https://www.fdic.gov/news/press-releases/2023/pr23016.html | 01:55:41Z | a332bbe30a6ee27b0118ea39b37860cf8007411f8f376dd7cf66d022bae42727 | The release as archived at 16:46:33 UTC; title "FDIC: PR-16-2023 3/10/2023"; no clock time |
| wayback_20230310164633_fdic_pr23016.http_response_headers.txt | same as above | 01:55:41Z | 47421d1e2b8f5a3d7db9b15796a09a8f70ae15eb382c4107032930d74ecd0c69 | memento-datetime 16:46:33 GMT; FDIC origin Date 16:46:23 GMT (Set-Cookie removed) |
| frb_pressrelease_monetary20230312b_joint_statement.htm | https://www.federalreserve.gov/newsevents/pressreleases/monetary20230312b.htm | 01:53:39Z | 49e6d4465ab601aba8b560ac8d225a92b66ab59ffb8b0438642e805b5c6a677b | Joint statement "For release at 6:15 p.m. EDT", March 12, 2023 |
| frb_pressrelease_monetary20230312a_btfp.htm | https://www.federalreserve.gov/newsevents/pressreleases/monetary20230312a.htm | 01:53:40Z | bb1a2e60605a6f6514fe1d7b8f8f4847b26c4e5594b82a931f8ddadafb7fe117 | BTFP release "For release at 6:15 p.m. EDT", March 12, 2023 |
| treasury_pressrelease_jy1337_joint_statement.html | https://home.treasury.gov/news/press-releases/jy1337 | 01:53:43Z | 342b99fdd054229ea2a505e119bece7c52ac8ab3caf040c50b2862133617725d | Joint statement on Treasury site; March 12, 2023; no clock time |
| frb_oig_2023-SR-B-013_material_loss_review_svb.pdf | https://oig.federalreserve.gov/reports/board-material-loss-review-silicon-valley-bank-sep2023.pdf | 01:47:13Z | 8283a468bd5c17f892b36cb49b90cbcb20f6beac0dd3a88371b76dfa07937183 | Fed OIG (Sept 25, 2023): March 8 announcement (PDF page 9, "9 of 53"); no stock or clock statements |
| frb_feds_2025-078_seay_kimble_pricing_tail_risks.pdf | https://www.federalreserve.gov/econres/feds/files/2025078pap.pdf | 01:59:49Z | 3060dd04a4c969892c542c8d7bae0d11d6c91fd46a3695d2951fa1ae9c303c82 | "by Thursday close, its stock price dropped more than 60 percent"; Silvergate "after-hours press release" |
| dfpi_order_taking_possession_svb_20230310.pdf | https://dfpi.ca.gov/wp-content/uploads/sites/337/2023/03/DFPI-Orders-Silicon-Valley-Bank-03102023.pdf | 01:57:02Z | 9f11062a32b7e46e334ef5fec0e2d9145a457c55e23b031137c58a3bcbc62990 | Possession order dated March 10, 2023; March 8 loss; $42 billion withdrawn March 9; no clock time |
| dfpi_appointment_tender_receiver_svb_20230310.pdf | https://dfpi.ca.gov/wp-content/uploads/sites/337/2023/03/SVB-tender-of-appointment.pdf | 01:58:28Z | f21d14adb19b3c74b136c0ed2e9ad2f35917ede4f1c54873d805cc9b790efb52 | FDIC appointed and tendered as receiver; dated March 10, 2023; no clock time |
| dfpi_order_of_liquidation_svb_20230310.pdf | https://dfpi.ca.gov/wp-content/uploads/sites/337/2023/03/SVB-DRAFT-Order-for-Liquidation.pdf | 01:58:30Z | 13bdb890b1c2b381c4847cdfc00b6e40ece67644a59e8f600ba97c9dc3cd26cf | Liquidation order dated March 10, 2023; no clock time |
| dfpi_press_release_svb_20230310.html | https://dfpi.ca.gov/press_release/california-financial-regulator-takes-possession-of-silicon-valley-bank/ | 01:57:03Z | abce72f52a0fc5dc8b1b0707875ad0172bf4b5c4a7baa952ca295c4426d48d7b | DFPI announcement, March 10, 2023; no clock time |
| dfpi_enforcement_action_page_svb.html | https://dfpi.ca.gov/enforcement_action/silicon-valley-bank/ | 01:57:05Z | 71c237c9dd6c3f032ed95d2cc61bdef94f6228cf6d71537af3a01ad7dd537cae | Index of the three DFPI orders, each 03/10/23 |

PDF metadata dates (for example the possession order's CreationDate "Fri Mar 10 13:55:57 2023 EST", ModDate May
12, 2023) describe the posted files, not the events, and are not relied on.

## Local corpus sources consulted (tracked in git, not copied here)

| Path | sha256 | Pages used |
|---|---|---|
| research_content/cited_research/tier_2/frb_2023_svb_supervision_review/frb_2023_svb_supervision_review.pdf (Barr report, April 28, 2023) | 601c32a73e833d3b2a2d6fa5d25a23c56eac85a6fa87558dcd5aa3e30a96f2d6 | printed pp. 22 to 23 (March 8 restructuring: "a completed sale of $21 billion of AFS securities for a $1.8 billion after-tax loss and a planned equity offering of $2.25 billion"); p. 24 (closed "on the morning of March 10") |
| research_content/cited_research/tier_2/gao_2023_march_bank_failures_review/gao_2023_march_bank_failures_review.pdf (GAO-23-106736) | 60c6e6a966bafd02958cadf91c9137eb9bf032c17e9f86941294313f679a4fc4 | p. 15 ("On March 8, 2023, SVB announced the sale of approximately $21 billion in securities and a resulting loss of $1.8 billion."); p. 38 Table 8 (11:15 a.m.); p. 39 Table 9 (6:15 p.m.) |
| research_content/cited_research/tier_3/fdic_2023_options_deposit_insurance_reform/fdic_2023_options_deposit_insurance_reform.pdf (FDIC, May 1, 2023) | 6afc50b5d93e7cfe5b24840a179b13319e348028e7609ac2576efd18ce9fcb76 | p. 6 (closed and announced "on Friday morning") |
| research_content/cited_research/tier_2/hernandez_cruz_2024_stablecoin_transparency_svb/hernandez_cruz_2024_stablecoin_transparency_svb.md (secondary) | 5f7e7db15772a33d9e47a8aa3ebae47620b45537097802796caa8dc1cde3b91b | line 141 ("more than 60% at the stock market opening") |

## Refusals and gaps

- Business Wire, direct fetch of https://www.businesswire.com/news/home/20230308005795/en/... at 2026-10-27T01:49:24Z:
  HTTP/2 403 from AkamaiGHost, page title "Page Unavailable", body "Please be advised that this page is
  unavailable." The refusal page was not saved (it echoes the client IP). A retry with a browser User-Agent was not
  made. The Internet Archive copy captured 2023-03-08 22:27:13 UTC was used instead.
- CRS Insight IN12141 (https://crsreports.congress.gov/product/pdf/IN/IN12141) at 2026-10-27T01:59:51Z: HTTP 403.
  Not captured and not needed.
- Exhibit 99.2 was captured as its HTML text layer only; its 30 slide images (g430920ex99_2p1g1.jpg through
  g430920ex99_2p30g1.jpg, about 10 MB, listed in the filing index) were not downloaded.
- The EDGAR complete submission text files (0001193125-23-064680.txt, 14.5 MB; 0001193125-23-067777.txt) were not
  saved; the index-headers pages carry the same SEC header.
- NOT ESTABLISHED by any captured source: the clock time of the FDIC's receivership announcement on March 10;
  any after-hours share-price move for SVB on March 8 or March 9.

## Added 2026-12-17 (v3.8): the Senate hearing record for Gruenberg's testimony

Captured 2026-12-17 with the in-house headed browser (`scripts/cz_acquire_headed.py`, a fresh Chrome profile) for take-in
row S2:005:59, which asked whether the testimony the FDIC posted under March 27, 2023 was given on March 28. The page
is kept as rendered text with the acquirer's JSON record; the PDF as downloaded. Sidecars give fetch time, URL, bytes
and sha256.

| File | What it is | What it shows |
|---|---|---|
| `senate_banking_hearing_20230328_recent_bank_failures.txt` (and `.acquire.json`) | The Committee on Banking, Housing, and Urban Affairs hearing page, https://www.banking.senate.gov/hearings/recent-bank-failures-and-the-federal-regulatory-response | "Full Committee Hearing Recent Bank Failures and the Federal Regulatory Response ... Date: Tuesday, March 28, 2023 Time: 10:00 AM" |
| `senate_banking_gruenberg_testimony_20230328.pdf` | Chairman Gruenberg's written statement as the committee posts it | Cover page: "STATEMENT OF MARTIN J. GRUENBERG ... before the COMMITTEE ON BANKING, HOUSING, AND URBAN AFFAIRS UNITED STATES SENATE March 28, 2023" |

So the hearing, and the testimony, are dated March 28, 2023; `fdic_testimony_gruenberg_20230327_spmar2723.html` is the
FDIC's posting of the same statement under March 27.
