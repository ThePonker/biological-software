# Examen

## Invertebrate assemblage assessment
## Updated 3 December 2026 (§7 saproxylic built; §13 report pack additions); §9 remaining work and §12 Sundon 12 October
## Supersedes `29_Examen_Revival_Assessment.md`, whose central finding was wrong,
## and the desktop portion of `08_Examen_Web_Design_Spec.md`.

---

## 1. What it is

A desktop tool that takes a species list and produces a conservation and
assemblage assessment: SQI, key species, habitat and SAT breakdowns, guild
composition, and a species appendix.

It replaces the Pantheon website for the thing most people use it for. Pantheon
is unfunded, manually operated, and its conservation data is frozen at 2017.
Examen uses **Pantheon's ecology** — which has no alternative source — with
**Codex's conservation status**: JNCC's June 2026 spreadsheet plus 35 published
reviews imported directly (among them the 2019 macro-moth Red List, which JNCC
does not carry), on the July 2025 UKSI.

**It works, it exports, and it reproduces the Pantheon website.** Glory Park's
SQI, species analysed, key species and two habitat SQIs match the issued report
exactly (§6). It reads your records and contributed records together (§12). What
remains is PDF, Word, presentation — and one decision about the summary sentence
(§9).

---

## 2. A correction worth keeping

For a week, five documents said `examen_data.py` was stale, would report **zero
key species**, and that Examen must not be run.

All of that was wrong. `_load_codex_data` had already been fixed to delegate to
`CodexRepository`. The 8-track names in that file are local dictionary keys in
the Pantheon-only path and never touch `codex.db`. Examen was run on 5 September
and worked first time.

The stale 8-track mirror was real, but in `species_database_view.py`.

**The lesson, now in `05_Rules.md`: a finding written from reading is a
hypothesis until the thing is run.** Ten minutes would have disproved it.

---

## 3. Architecture

```
Examen/
├── examen_ui.py                 Three-view shell
├── examen_data.py               assessment_records queries; survey-year scoping;
│                                load_taxonomy() -- the one UKSI lookup
├── site_analysis_view.py        Project table + five detail tabs
├── overview_tab.py              SQI, key species, tier split, biotopes
├── habitat_tab.py               Biotope → habitat tree, fidelity indices
├── assemblage_tab.py            SATs with FC thresholds and PtT %
├── species_tab.py               Full species table with filters
├── conservation_tab.py          Status breakdown by category
├── species_database_view.py     Per-species browser
├── appendix_export.py           The single-sheet species appendix
├── workbook_export.py           The multi-sheet assessment workbook (E2)
├── import_species_dialog.py     Paste / import a list
├── manual_entry_dialog.py       DISABLED 6 Oct -- could empty Codex's
│                                manual_entries; delete with backlog I8
├── snapshot_manager.py          Freeze — RETIRED 9 Oct (E13); no longer imported,
│                                to _archive with assessment_archive_view.py
└── sat_thresholds.json          Verified against Pantheon's own output
```

Analysis lives in `shared/` — `CodexRepository`, `PantheonRepository`,
`PantheonAnalysisService` — so a web front end could sit on the same engine
later.

---

## 4. The survey-year model

**A project may hold several surveys.** Bicester Graven Hill is 2023 (367
species, synced to iRecord) and 2025 (254 species, embargoed) under one name.
Pooled, they make a 519-species list that corresponds to no report.

The project table shows **one row per project per survey year** by default, with
a "Pool years" checkbox to combine them deliberately. Selecting a row scopes the
whole analysis to that survey.

This matters more than it sounds. The file submitted to Pantheon for the 2025
Bicester report holds 1,163 records **all dated 2025**, of which 181 species are
absent from the 2025 iRecord template and 166 are known 2023 records. The
report's headline of 433 species is the cumulative list, submitted with every
date restamped into the 2025 window because the tool needed a single date range.
**Survey-year scoping removes the reason for that.**

Known limit: a survey spanning a year boundary would split across two rows. No
current work does.

---

## 5. Jurisdiction

Key-species classification is **jurisdiction-aware, defaulting to England**. See
`02_Current_State.md` §4 for the reasoning and the resulting figures.

Short version: Section 41 is England's list, made under English law, and a
Scottish Ministers' list carries no weight in an English planning determination.
For an English site, S41 and UK BAP confer key status; SBL, NI Priority and Env
(Wales) Act S7 do not. Rarity and threat are GB-wide and unfiltered. Every
designation is still stored and displayed.

**The jurisdiction is a property of the site, not the session**, so it is read
from the data rather than left as a mode that can be forgotten. The combo
defaults to *Auto (vice-county)*, takes the commonest country across the
survey's records, and the header states the result:

> *BAM Glory Park — 2024 — Nicholsons — assessed under England (from vice-county)*

| Watsonian VC | Country |
|---|---|
| 1–34, 36–40, 53–70 | England |
| 35, 41–52 | Wales |
| 71 | Isle of Man |
| 72–112 | Scotland |

Where no usable VC exists — an imported list, or records without one — it falls
back to England and says *"(default)"*, so an assumption is never presented as a
reading. Explicit settings remain for cross-border projects; Northern Ireland has
no Watsonian VC and must be chosen. Changing the combo asks you to re-select the
project rather than silently re-running, so the header and the figures never
disagree.

The workbook stamp records the jurisdiction actually used.

---

## 6. Validation

**Glory Park 2024 reproduces the issued report** (Pantheon website, v3.7.6):

| | Report | Examen |
|---|---:|---:|
| Species / analysed by Pantheon | 128 / 123 | 128 / 123 |
| Key species | 8 | 8 — the same eight |
| SQI | 117 | 117 |
| Tall sward & scrub | 53 spp / 123 | 53 / 123 |
| Short sward & bare ground | 41 spp / 129 | 41 / 129 |
| Open habitats | 96 spp / 123 | 96 / 125 |

**This was not true until 2 October.** The September comparison stopped at key
species; Examen's SQI was 134. Two faults lay behind the gap — 4,026 Pantheon
scores dropped by the Codex build, and the wrong divisor. See `06_Faults.md`. The
open-habitats residual is most likely a 3.7.4 / 3.7.6 score difference.

The comparison also found three status disagreements **within the report** — the
prose accounts give *Hypera meles*, *Larinus carlinae* and *Hippodamia variegata*
as Na, while table 5.4 gives all three as Nb. Examen resolves them. That is
exactly the hand-transcription slip a generated appendix removes.

**Bicester validated the jurisdiction rule in both directions.** The 2025 report
names four S41 species — Grizzled Skipper, Dingy Skipper, Small Heath, Wall
Brown. Small Heath and Wall Brown each carry five priority jurisdictions; the
filter **keeps** them because one is Section 41, while dropping bees listed only
in Scotland and Northern Ireland.

**The reports already do things the software should support.** The Multiple Visit
table lists *Tyria jacobaeae* as "Section 41 Research Only" — the distinction
that opened the whole investigation, handled by hand. And the 2025 report gives
seven compartments with their own counts and a stated 5% threshold, which is a
worked specification for backlog E6.

---

## 7. The two frameworks

**Pantheon** — SQI, key species, habitats, SATs, guilds. Used for Bicester,
Badshot Lea, Glory Park. **Implemented.**

**Saproxylic Quality Index + Index of Ecological Continuity** — Fowles 1999 /
Alexander 2024. Used for Kent Deadwood. **Implemented** (backlog E7, 9 Oct 2026): `Examen/saproxylic.py`,
the list `Examen/reference/saproxylic_scores.csv` (605 scored species in Wil's compiled list; the 598 and 180
below are the published lists as first read), thresholds in `Examen/saproxylic_config.json`.

The saproxylic framework needs the **598-species** SQI list (not 605 — one species
was in the published list in error) and the 180-species IEC list graded 1–3. Both
are online at **khepri.uk**, along with the national site rankings that every
saproxylic report uses to position its site.

Thresholds must be configurable: Fowles puts national importance at SQI 500 and
international at 590, but Alexander — who revised the IEC — considers 500 *"set
much too high"* and works to 300+. IEC: >15 regional, >25 national, >80
international.

The two indices answer different questions and can disagree. Petworth Deer Park
is 27th in Britain on SQI and 17th on IEC; Piercefield Park has the highest IEC
of the Wye Valley sites but is *"not significantly better"* on SQI. A report
gives both and says so.

The saproxylic index reads genus-only names too (`saproxylic.detail_taxa`), because its list scores some
genera on purpose; every other Examen species figure leaves them out (§13).

---

## 8. What is fixed, and what it cost

Everything below was found and fixed on 5 September. Full detail in
`06_Faults.md`.

| | |
|---|---|
| **Conservation tab invented Section 41** | Inferred from the tier; Glory Park reported four S41 species with none on S41 |
| **Species Database view blank since April** | 8-track names; crashed on legally protected species |
| **3,666 species had no ecology** | `PantheonRepository` never used the TVK bridge |
| **Habitat tree was a cross-product** | Every habitat under every biotope with site-wide counts |
| **Guild counts split by casing** | Larval predators were 37 and 4; they are 41 |
| **Appendix labelled everything "S41/BAP"** | Now names the jurisdiction |
| **Two different key-species percentages** | Settled on total species recorded, matching the reports |
| **SQI arithmetic in four places** | Now one call to `compute_sqi` |
| **`_classify_tier` duplicated and drifted** | Removed; both modes now classify identically |
| **Per-TVK ecology loops** | Batched; over 1,500 round trips for a large project |

Found and fixed 2 October:

| | |
|---|---|
| **4,026 Pantheon scores dropped** | Codex build's invertebrate filter keyed on designations. Every SQI inflated |
| **SQI divisor** | Divided by scoring species; Pantheon divides by species analysed |
| **Derived scores unmarked** | Mixed into the SQI while the stamp said "Pantheon published" |
| **Research-only S41 / UK BAP counted as key** | Cinnabar, Latticed Heath — now never key |
| **Habitats under every biotope a species had** | Now Pantheon's own tree (`habitat_traits`) |
| **"Priority" / "Legal (1)" unexplained in exports** | Now jurisdiction- and instrument-named, greyed |
| **Order, family, common name blank in the workbook** | One `load_taxonomy()` for tab and exports |
| **Project table squeezed away** | Splitter floor, pinned across clicks; table sortable, dd/mm/yyyy |

Found and fixed 6 October, by static analysis:

| | |
|---|---|
| **"+ Add Manual Entry" could empty Codex** | The Species Database tab's dialog cleared every review status; but## 9. Remaining work

Built since this doc's 8 October version: E3 PDF (passed Wil's review 12 Oct; style
changes wait for the report-contents work), E4 Word, E6 compartments, E7 saproxylic SQI +
IEC, E8/E8b presentation and the taxonomic summary, E13 freeze retired, E16 the verdict
sentence removed. Round 2 (10 Oct): "1 sp." singular in the workbook and the compartment SQI
cell (L25); the species search's group choices ("All Cerambycidae (longhorn beetles) —
group") in Examen too. Round 5: Examen fits a laptop screen (minimum 1000×560; the toolbar
scrolls sideways).

| | Item | State |
|---|---|---|
| E5 | Resolve the two parallel enrichment paths | Open, 0.5 day |
| E12 | Views hardcode colours | Open, 0.5 day |
| E14 | No editor for Pantheon ecology | Unscoped |
| E15 | A survey spanning a year boundary | Open, small |
| E22 | Cosmetic display items | Parked |
| E24 | Ad hoc lists (analyse a list without storing it) | Noted 12 Oct (Betteshanger) |
| E25 | Sundon `reference_figures.json` to 231 / 19 / 125 | Small-fixes round |
| E26 | Near-duplicate site names (EXA12) | Open |
| — | Report contents (winter) | Decisions Q74–Q83 taken 12 Oct, below |

**Report contents, decided 12 Oct:** the Word export stays an appendix (Q74); no visit
table and no auto-drafted limitations for now (Q75, Q76); **an ISIS-compliance field on the
project** so reported condition carries a confidence (Q77); **a generated data-sharing
sentence** with Codex's sensitive-species flag (Q78); no LERC import (Q79); **quote the CIEEM
2019 validity bands** (Q80, replacing "two years" in §11); **the SQI colour bands 150 / 125
stay** (Q81, Wil's choice); saproxylic: Wil keeps his own lists per site, no approach to
Adrian Fowles (Q82); appendices in order → family → genus, then alphabetical (Q83). Read
NERR005 Table 17 (p. 86) before settling the template.

**Ad hoc analysis.** A list from someone else can be run without storing it. Betteshanger
Park (M.G. Telfer, 437 records, 12 Oct): 296 taxa; Codex Full 29 Key (9.8 %), 5 Rare Key
(1.7 %), SQI 123; Pantheon only 31 Key, SQI 120. It showed *Philanthus triangulum* still on
RDB2 in Codex (fault F55).

---

Still open: E22 cosmetics.

---

## 10. The Excel workbook

`Examen/workbook_export.py`, delivered 6 September. Structure and conventions
follow `38_Report_Survey.md` — eleven published reports surveyed for what a
report actually contains.

| Sheet | Content |
|---|---|
| Summary | Metrics, both threshold conventions as notes, and the stamp |
| Key species | Rare Key first per Telfer, with accounts and occurrence evidence |
| Species appendix | Full list, computed footer (species, no-TVK, scoring, SQS, SQI) |
| Habitats | Biotope → habitat, SQI, % national pool |
| Assemblages | SATs with FC threshold and PtT, colour-coded at 100% and 80% |
| Guilds | Larval and adult composition |
| Status definitions | The three-version annex, generated |

Four principles, drawn from practice:

**Every figure carries its evidence.** "Favourable — 19 spp., threshold 15", not
"Favourable". "SQI 134 from 61 scoring species", not "SQI 134".

**Withhold what cannot be supported.** Below 15 scoring species the SQI is not
shown; the count appears instead.

**Show the arithmetic.** Each SQI note gives sum ÷ species analysed, how many
scored, and how many unscored Pantheon species counted 0.

**State the basis — both of them.** The Summary gives the SQI on current scoring
and on Pantheon's published scores alone; derived scores read "16 (derived)";
species Pantheon lacks read "no Pantheon data".

**Grey what does not count.** Designations from another jurisdiction, research-only
listings and Northern-Ireland-only legal instruments are shown, named, in grey
italic.

**Report the percentages, not a verdict.** Two conventions are in circulation —
Telfer (~10% Key and >1% Rare Key) and Kirby-Lambert (5–10% high, >10%
exceptional). The author cites whichever they use.

**Exclusions are visible.** Species without a TVK and species Pantheon cannot
analyse are counted in the footer rather than quietly dropped.

Species accounts come from both layers: published review accounts in Codex
(open-licence ones quoted with citation, others as a pointer) and your own in
`observatum.db.species_profiles` -- 141, which cover every key species on the
current surveys bar five. The site-specific closing sentence is **written**, with the workbook supplying the evidence after a
`[write occurrence]` marker — count, places, months.

---

## 11. What every report must carry

- **The Codex version, build date, JNCC designation date and Pantheon version**
  — from `codex.db.metadata` and `build_log`
- **Which SQS basis** — both are now always given: Pantheon's published scores,
  and current scoring including derived scores, with the derived species named
- **Which jurisdiction** the key-species filter used
- **Whether years were pooled**, and which
- **Attribution:** taxonomy from the UK Species Inventory (C. Raper, NHM),
  CC BY 4.0; conservation designations from JNCC, OGL; ecology from Pantheon
  (Natural England / CEH), OGL

Plus **two dates, not one**: when the fieldwork was done and when the assessment
was run. They can be years apart, and for a repeat survey or a cumulative
saproxylic index both are material. CIEEM gives survey data a two-year validity
(to be quoted as the CIEEM 2019 bands, decided 12 Oct, Q80).

The first items are what make a figure reproducible in 2029. The attribution is a
licence condition.

---

## 12. Contributed records

Built 2 October 2026 for a joint survey (Birmingham – Wheels Park, with J. Moore).

A collaborator's records go into `observatum.db.contributed_observations`, never
into `observations`, so stats, mapping and the iRecord export cannot see them —
by construction, not by a filter every query must remember. Examen reads the
`assessment_records` view: `observations` UNION ALL `contributed_observations`,
with an `origin` column. All 13 of Examen's record queries read the view.

`scripts/import_contributed.py` takes a collaborator's spreadsheet: columns by
heading, UKSI matching via the review importer's `resolve()`, a site-centre grid
reference where none is given, VC derived, stage and method mapped, provenance on
every row, `--replace` for a corrected file. Apply refuses on any unmatched name.

Credited in the workbook (E21, 8 Oct): a "Contributed records" line in the Summary
stamp, and "contributed by …" in each species' occurrence evidence. The read-only
Contributed tab (K1) was built 9 Oct.

**Sundon (11 Oct).** Jon Moore's 256 records (150 species; pitfall traps; one name fixed in
the file) joined Wil's 198: **231 species (54 shared), 19 key, SQI 125**, 5 visits. Wil
accepted the identifications as recorded (Q66); the reference figures were updated 12 Oct.
`scripts/combined_species_list.py --project Sundon` lists both sides, Wil's from committed
records. In Pantheon Only mode *Sympetrum nigrescens* was linked to *S. striolatum* (fault
F54); since 12 Oct a local correction (`shared/pantheon_bridge_corrections.csv`, read by
`load_bridge`) drops the link and the species is flagged "local correction" (Q67).

## 13. Report tools (18–19 November 2026)

Built after the Nottingham Business Park report, to produce its results sections from Examen.
Every figure comes from the assessment workbook (`report_model.build_report`), never a recount.

- **Export ▾** (`site_analysis_view.py`): Report pack…, Workbook…, Appendix…, Projects list
  (CSV)…, then the Word and PDF assessment reports (kept, no longer used by Wil).
- **Report pack** (`report_pack.py`, `report_pack_tables.py`): a Word file in the report
  template's style, to paste into Sections 4–5 and Appendix C. Table 4.1 visits with weather
  (`shared/visit_weather.py`, typed in Data Entry); Table 5.1 species by group with Key Species in
  brackets; Table 5.2 Key Species (with a Tier column); species accounts (Wil's own account where written, else a yellow
  "[write account]"; the records as one sentence, determiner initials first); a table of Key Species on
  the survey country's priority list (England S41, Wales S7, Scotland SBL, Northern Ireland Priority);
  Table 5.3 broad biotopes; Table 5.4 SATs; Appendix C; Appendix A (status definitions for the codes in
  Table 5.2 that apply in the survey's country; codes greyed there -- another UK country's list or law --
  are named in one note under it, 5 Dec 2026); the benchmark sentence. Non-invertebrates left out of the
  counts are named under Table 5.1. No consultant or index author is named anywhere.
  Added 3 Dec: a "Surveyors:" line under the title (the survey's own recorders, by the People list's
  standard name); Table 4.1 is built from the visits themselves -- days with the survey's own records
  plus days with weather saved in the survey year -- with a Site column only when a day has several
  sites; the Key Species sentence adds "of which N are Rare Key Species" when there are any.
- **Status marks** (`status_marks.py`, `status_marks_ui.py`, `status_marks_dialog.py`; examen.db
  `status_downgrades`, `status_downgrade_overrides`): right-click a Key Species on the Species tab
  to mark its published status as likely to be downgraded. Global by TVK (applies to every job,
  later ones too); a job can opt out or bracket for itself only. Only rarity and threat codes are
  bracketed; the threat categories LC / NA / NE / WL never (exact spelling: Notable A "Na" is
  bracketed). The workbook adds "Key Species (status only, revised)", its %, and "Rare Key Species
  (revised)" only when something is bracketed. Each mark stores the Codex status it was made
  against (`status_marked`); when Codex changes, the mark stops applying everywhere and the Species
  tab and *Status marks…* list say so. The check uses Codex by TVK in both analysis modes.
- **Benchmark…** (`benchmark.py`, `benchmark_dialog.py`; examen.db `benchmark_choices`): the
  status-only Key Species % of comparable surveys (default England, 3+ visit dates; no survey-type
  field exists, so deadwood and targeted surveys are unticked by hand), median / IQR (inclusive
  quartiles) / range, worked exactly from the 0.1-rounded percentages and rounded half up (5 Dec 2026);
  the survey being reported never counts in its own benchmark.
- **Invertebrates only** (`shared/invertebrate_filter.py`): one rule for every species figure.
- **Genus and aggregate names are never species** (2 Dec 2026): names of kind genus, family-and-above or
  aggregate (`shared/record_kinds.NOT_A_SPECIES`) are kept apart (`not_species` on the analysis) and left out
  of the species count and every figure built on it; only the saproxylic index still reads them.
- **Percentages round half up** (3 Dec 2026): `shared/rounding.ratio_half_up`, used by the workbook,
  the assemblage tab and the benchmark's survey percentage. The benchmark's median and quartiles still
  come from Python's `statistics` (open item, `03`).
- **Data Entry job preview** (`examen_data.load_entry_job_detail`, `entry_job_picker.py`): the
  rows a commit would write (commit_service's own eligibility and `row_kwargs`) plus the survey's
  committed records. Built and tested; its button is hidden (Wil commits before analysing).
- **Missing profiles…**: being built 19 Nov (`03` "Next (19 Nov)").

Tables are added by `scripts/add_report_tables.py` (dry run, `--apply` backs up; adds missing
tables and columns, safe to run twice).
