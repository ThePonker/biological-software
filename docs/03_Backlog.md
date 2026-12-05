# Backlog

## Updated 5 December 2026 (see "Next (5 Dec)"); older sections below
## Check this before starting a session.

This file is the working list: how we work, what is next, what is decided but not built,
what is still Wil's to decide, and reminders. The area lists were split out on 12 Oct:
`03b_Backlog_Observatum.md` (Insect Collection, Data Entry, imports, infrastructure,
mapping, contributed records) and `03c_Backlog_Examen_Codex.md` (Examen, Codex, species
profiles, code hygiene, closed decisions). Question numbers (Q1–Q98) are project note
`claude/45_Open_Questions_20261012.md`; Wil's answers are at its end and are applied here.

---

## How we work (agreed 12 Oct, 15:46)

- **One main line at a time.** A round is built, Wil tests it, it is committed and pushed,
  and only then does the next round start. No parallel big jobs.
- Tests are given one at a time, with exact clicks and what Wil should see.
- After a data-changing session: commit, push, refresh the `D:\` copy (`01` §7).
- Delivered rounds are byte-checked on the PC; `py -3.14 -m pytest -q tests` first.

**State on 12 Oct:** Rounds 2–8 built, tested and committed (Wil's PC and GitHub at the
Round 8 commit, `6b76546` in the agents' clone). Every outstanding test passed (`02` §1a).
Lector is paused. **Q1 (the next big job) is still Wil's to decide**; the small-fixes round
comes first either way. *(Update 24 Oct: Q1 was settled by the order of work of 14 Oct and the
24 Oct plan below; Rounds 5–11 are built, see "Next (24 Oct)".)*

---

## Next (5 Dec): Excursio decisions; review of 5 Dec; still to commit

**Not yet committed on Wil's PC (delivered and tested 3 Dec, last commit is still `d891ab2`):** the report pack
species accounts use the workbook wording; `paths.FLAUNA_JOBS_DIR` and the Data Entry folder picker; the docs
refresh of 3 Dec; and the doc changes of 5 Dec.

**Excursio import round** (Observatum side; the screen waits for sample files from Excursio 0.4.0).
Decisions are in `09` section 8d and project docs 85, 97, 99 and 101. To build:
- read visits.csv and join records by `visit_uuid`;
- write `visit_number` from `job_visit_number` (a visit is a trip), and show any clash for Wil to choose;
- write a `visit_weather` row for every Commercial visit, trap-only ones included;
- tidy every imported row (`row_cleaning`), with the trap label alone in Trap;
- refuse a commit with no grid ref and no VC;
- keep the phone's UUIDs, so a re-import is refused;
- double check: add `sub_location`, ignore spaces in grid refs;
- unidentified rows go in as To check, with the note;
- report text: "N visits (M survey days)".

**Found in the review of 5 Dec (read-only, Wil's data as of 4 Dec 01:21; nothing changed):**
- **Off-PC backup:** `backup_status.json` last succeeded on 27 Nov (`D:` nightly). The `D:` drive was not
  connected on 5 Dec. The rotating copies in `C:\BiologicalSoftware_Backups\current` are up to date (4 Dec).
- **Commit embargo default (fixed 5 Dec):** the dialog now starts on "Embargo until" two years ahead; it
  used to start on "No embargo" for a Commercial job whose project has no embargo yet, so one OK releases the records. Hook,
  Scunthorpe and Bugs of the North have no embargo set on the job.
- **Elmley (Richard Wilson, May-June 2026):** 47 Commercial records with no embargo. Wil (5 Dec): embargo
  until one year after the last record (2027-06-19), and Emus hirtus on the Sensitive species list:
  `scripts/_oneoff/tidy_5dec_20261205.py` (which also sets the Hook site name).
- **Client "TBC"** on the Hook and Scunthorpe jobs: commit writes the client into every record and the survey
  key, so it should be set before commit.
- **Hook rows with no site name:** 73 rows by 4 Dec 16:48; set to "Hook" by the same script.
- **Scunthorpe:** method "Netting" (1 row) and sex "not recorded" in lower case (2 rows) are off the lists;
  Check lists them before commit. 19 rows show in the double check, Hook 10.
- **Oberea oculata** is on the sensitive list, but its 2021 record (id 18121) is already on iRecord
  (23374495). The list stops new uploads only. Deleted on iRecord 5 Dec at Wil's request ("record cannot be
  found"); Observatum keeps its copy.
- **Same-entry pairs already committed:** 141 groups of identical Commercial records (Machen 33, Kent Deadwood
  29, Bicester 21...). The ones looked at are separate specimens entered one per row (same batch), so species
  figures are unaffected. Noted only so the double check's flags on similar rows are not a surprise.
- **Project doc 85** says Commercial weather by site "needs Observatum's planned rebuild of visit_weather". That
  rebuild is done: `visit_weather` has `site_name` in its unique key (3 Dec).
- Reference check on the 4 Dec data: ALL MATCH. `ruff check .`: clean. Full suite in the workspace (3 Dec):
  2804 passed, 2 workspace-only failures.

**Done:** the one record-description wording (Wil, 3 Dec: the workbook's).

---

## Next (3 Dec): Rounds A-F built and pushed (`d891ab2`); what is still open

Rounds A-F were built 2-3 Dec 2026 and pushed as `d891ab2`. Open after them:

- **Away-mode refusals:** about 25 data-writing scripts have no `refuse_if_away` (the ones that have it are
  listed in `01` §4f). One shared backup helper for the scripts is wanted, so each does not carry its own.
- **Script backups:** `import_contributed.py` names its backup to the second (two runs in one second use the
  same name); `remap_record_tvks.py` and `import_own_profiles.py` back up into `data\` beside the database
  (`fix_uksi_synonyms.py` into `data\_backups\`), not into the backup folder; the dry runs of
  `import_contributed.py`, `remap_record_tvks.py` and `import_own_profiles.py` open `observatum.db` read-write.
- **Away refresh:** the databases are copied, checked and swapped as one step, but the static files are copied
  afterwards one by one, so the refresh as a whole is not all-or-nothing (`shared/away_mode.py`).
- **Report pack, Appendix A (status definitions):** it lists codes that do not apply in the survey's country, and
  gives a blank meaning for Notable and pRDB (seen in the 3 Dec review; not re-checked since).
- **Benchmark:** the median and quartiles come from `statistics` (`Examen/benchmark.py`), not the half-up
  rule (`shared/rounding.py`).
- **Dead code:** the accumulation curve `examen_data.py` builds (`site.accumulation`) is read by nothing in Examen.
- **Sampling-effort table:** not built; it needs trap data.
- **One record-description wording:** decided 3 Dec (the workbook's), done.
- **Excursio import screen:** Round C built the foundations (`DataEntry/import_store.py`, `job_matcher.py`,
  `row_cleaning.py`); the screen waits for current sample files. From project doc 97: the trap label goes only
  in `trap_number`; `visit_number` comes from `job_visit_number`; rows with no grid ref and no VC are refused
  (doc 92 section 9); `sub_location` joins the double-check key.
- **Done 3 Dec:** Kent Deadwood site names tidied. `reset_database.py` builds today's schema again (it had
  drifted once, fixed in Round 12, and again since).

---

## Next (30 Nov): Scunthorpe and Hook drafts; one word list for method, stage and sex

**Report drafts (front matter, introduction, site description, legislation and policy only):**
`Jobs\2026 - 2027\Scunthorpe\Report\Conesby Quarry Scunthorpe Invertebrate Survey Report v0.1 draft
(introduction and policy).docx` and `Jobs\2026 - 2027\Hook\Report\Murrell Green Hook Invertebrate
Survey Report v0.1 draft (introduction and policy).docx`. Build sources:
`FLAUNA\Templates\Reports\Template source\scunthorpe_hook_build\` (README.txt). **Wil to do:** fill in
the yellow-highlighted items (dates, figures, local plan details to confirm). Methods, results and
the later sections wait until asked.

**One word list (code, delivered 30 Nov, Wil's tests passed; to commit):** `shared/vocab.py` now holds
the stage and method lists as well as sex; Observatum's `constants.py` and Data Entry's
`session_header.py` import them (Data Entry's private fallback list, the source of "Pitfall trap",
"Sweep net" and "Field observation", is gone). Method list gains Flight Interception Trap, Malaise
Trap, Water Trap, Yellow Pan Trap, Suction Sample, Hand Search, Sieving, Grubbing, Direct Search.
`shared/sex_summary.classify_sex` no longer counts "Mixed" as male (F130). Test
`tests/test_vocab_lists_20261130.py`. Files: `shared/vocab.py`, `Observatum/src/utils/constants.py`,
`DataEntry/session_header.py`, `shared/sex_summary.py`, the test.

**Data tidy, applied 30 Nov (dry run, backup, --apply; reference check ALL MATCH after each):**
- `tidy_vocab_20261130.py` 07:54: 2,930 rows (records, staged rows, contributed records): Sweep
  netting -> Net 54; Pitfall trap -> Pitfall Trap; Field observation -> Field Observation; Flight
  interception trap -> Flight Interception Trap; "Not  recorded" / "Not Recorded" -> Not recorded.
  Backup `reference\observatum_pre_tidy_vocab_20261130_075439_163744.db` + `_changes.csv`. Second run
  for staged "Hand search" (2) -> Hand Search and "Sieved" (3) -> Sieving (Wil to run).
- `tidy_wrong_fields_20261130.py` 08:01: 32 records. Machen 2024: 15 with sex and stage swapped put
  back; 16 with "Adult" as sex -> stage Adult, sex Not recorded; Alsager 24552 *Quedius curtipennis*
  stage "2" -> Adult. Backup `reference\observatum_pre_tidy_wrong_fields_20261130_080152_308457.db`.
- **Left as they are (Wil, 30 Nov):** iRecord's own spellings ("adult", "not recorded", "pre-adult",
  "mine"; iRecord owns them and sync rewrites them; filters and counts ignore case); methods Unknown
  (Machen 2024, Bicester 2025), Other (Fermyn 2024, Glory Park 2024) and Collected (Glory Park 2024,
  Birmingham 2026).
- Checked 30 Nov: no figure reads method, stage or sex (Examen, SQI, species and key counts); report
  species accounts print the method in lower case and leave out Unknown / Other; Observatum's Method
  filter and Data Entry's double check ignore case.

**Evening, 30 Nov (built, Wil's tests: 176 named + full suite 2,837 passed; reference check ALL MATCH):**
- Spiders (Araneae) default to "In alcohol" in Make specimens.
- F121 (Check before commit lists Stage / Method / Sex not on its list), F128 (Discard keeps a part-
  committed job "committed"; commit stamps in job notes), F129 (re-determining a record offers to update
  its linked specimen) -- closed, see `06`. Independent review of F128/F129: no data-loss path.
- **Coedely Park 2026 and Warwick 2026 frozen** in `scripts/reference_figures.json` (reports issued).
  Coedely 307 / 7 / 104 as issued. Warwick 142 / 8 / 114: the report (sent 23 Nov) gives SQI 115, made
  before the 24 Nov native rule removed one derived score (156 / 137 = 113.9; Pantheon Only always 114).
- Read-only checks workbook `scripts\_oneoff\Checks_Hook_Scunthorpe_20261130.xlsx`: pre-commit checks
  (Hook clean; Scunthorpe rows 26 "Netting", 280 and 406 "not recorded" to fix), the Hook hand-entered
  specimens (none ticked Keep), fill-in sheets for both drafts, possible doubles with a verdict column,
  and the F120 name list (suggested "Surname, I." forms; several-people and not-a-name entries marked).
- `kept\_expired` (61 old automatic backups, ~8.4 GB): safe for Wil to empty by hand.
- **Wil to decide:** specimen determiner on a re-determination (only when changed in the same edit, or
  always); "Beating" (19 records) = "Beating tray"?; F120 names from the workbook; the doubles verdicts.

**Field app:** the tidy-up list from the field-app chat is done; note for that chat is project doc
`claude/84_Vocab_Tidy_For_Field_App_20261130.md` (the app should take its lists from `shared/vocab.py`).

---

## Next (29 Nov): keeps on committed jobs; field app planned

**Committed and pushed 25 Nov (Wil's tests passed; full suite 2,818 passed after the Curator fix;
reference check 26 Nov 00:00 ALL MATCH):**
- `d7c734d` Grid paste fix (`DataEntry/grid_clipboard.py`, F125).
- `407bfde` Species card "Spec." pill counts rows ticked Keep and not yet made, in any open job,
  one per row with a sex split ("+2 to keep"), shortening itself to fit (`InfoService.kept_to_make`).
- `7546760` Insect Collection reloads once on its next visit after Make specimens / a delete on
  Observation Data, an import, or a visit to Data Entry.
- `986e3b7` Commit asks first when rows are ticked Keep with no specimens made: Make them now /
  Commit anyway / Cancel (`grid_specimens.confirm_keeps_before_commit`, F126).
- `bd2b8a6` Curator tree shows species of a genus UKSI files as a subgenus (F127).
- USB backup 25 Nov 23:50.

**Committed jobs put back into Data Entry to tick Keep (one-off scripts, dry run, backup, --apply):**
- Coedely (`reinstate_coedely_20261125.py`, 25 Nov): recommitted 17:06 as 700 records (three rows
  removed while staged, intended), 21 photos and 27 specimens linked; embargo 2028-11-25 (intended).
- Jukes Bristol (`reinstate_bristol_20261125.py`): recommitted 23:26 (150 records, embargo
  2028-10-08 kept); 21 keeps made afterwards by `make_bristol_keeps_20261125.py` (specimens 2,904 ->
  2,925).
- **Birmingham, Sundon, Slade Green** (`reinstate_jukes_20261128.py`, 28 Nov 10:22): 172 + 198 + 441
  records back in jobs "Jukes Brum", "Jukes Toddington", "Jukes Dartford" (records 26,126 -> 25,315).
  Backup `reference\observatum_pre_reinstate_jukes_brum_sundon_dartford_20261128_102240_042392.db` +
  `_map.csv`. **Wil to do:** tick Keep, make specimens, commit each job (a minute or two apart; two
  commits in the same second share a batch name), then `scripts\check_reference_figures.py` must say
  ALL MATCH. The three "| Moved from s.l./agg." import notes are lost on recommit (species already right).
- Going forward: tick Keep before committing (the commit prompt now asks), so no more reinstates.

**Recommitted 29 Nov 22:56-23:00 (checked on a clean copy):** Birmingham 172, Sundon 198, Slade Green 441
records identical to the originals in every field except key, import note and timestamps; embargoes kept;
kept specimens linked (19 / 19 / 39); jobs committed, no staged rows left; reference check ALL MATCH.

**Loose end -- specimens to check (possible doubles, Wil to look in the drawers):** new specimens made
25-28 Nov from records whose Steven Falk-determined specimens were already entered in September. Same
species, date and site as an older specimen: 3085 *Andrena bicolor* M, Scunthorpe 21/06 (older 2717 M);
3086 *A. wilkella* M, Scunthorpe 21/06 (2721 F); 3090 M and 3091 F *A. labialis*, Slade Green 15/06
(2656 F, 2657 F, 2658 M); 3120 *A. flavipes* F, Slade Green 15/06 (2654 M); 3123 *Ceroxys urticae* M,
Slade Green 15/06 (2661 F); 3126 *Panurgus calcaratus* M, Slade Green 15/06 (2659 M). Also 3113 and 3115
*Pseudospinolia neglecta*, Slade Green 22/05 (two records, one specimen each). If any are doubles: a
dry-run script removes the extra and keeps the record link on the original. 2026 specimens = 650 (395
entered Apr-Oct, 255 made since 24 Nov). **Hook:** 29 specimens were entered by hand on 24 Nov
(ids 2912-2940, July visits); do not tick Keep on those rows, and link them to their records after Hook
is committed.

**Open, small:** `kept\_expired` grows ~140 MB per
commit / make / delete (empty by hand); F120 name spellings (list in the 30 Nov checks workbook); "Luff, Martin" (12 Scunthorpe rows) -> Luff, M.L.?
*(Done since: spider default preparation and freezing Coedely and Warwick in `reference_figures.json`, both 30 Nov evening, above.)*

**Planned, not started:**
- **Field recording app** (Wil and Katy, Pixel phones): iRecord-style quick records plus Coreo-style
  forms Wil designs himself, photos, Personal/Commercial, offline, feeding Data Entry (pot refs fill
  trap / sub-location / grid ref). Decided 29 Nov: web app (PWA) first, Android app only if the
  phone test fails; spreadsheet-style form designer with live preview first; **offline map in
  version 1**; Coreo set aside; name later. About 9-12 build days. Plan and research: project docs
  `claude/77`, `claude/79`. First step: a plan sheet (screens, form-file layout, export columns).
- **Grid reference lookup tool** (agreed 27 Nov, not started): standalone first, later part of
  Observatum; OS map (offline 1:250k tiles already held, OS Maps API online for close zoom), VC
  boundaries, squares and grid-ref panel, batch VC check; PySide6; about 4-6 sessions.

---

## Next (25 Nov): Make specimens live; data tidies before Hook and Scunthorpe commit

**Committed and pushed (to `070c029`), Wil's tests passed, full suite 2,808 passed, reference
check ALL MATCH:**
- Round 2 tidy-up; photo health check; nightly encrypted backup to the USB pen (D:) with "last backed
  up" (Wil's list item 11 -- done); unused `grid_ref_service.py` removed.
- Round 3 "one rule in one place" (`bd25166`): Rare/Scarce rule, grid squares, one UKSI lookup, dates
  and colours. Tidy + SQI halves round up (`6c282f9`).
- Round 4 + Notable A / NA (`bb3f002`, Observatum/Data Entry parts in `25570c9`): 1994 fly codes
  count as Key; native SQS-0 rule (JNCC NA, or Pantheon 0 with no JNCC assessment), listed in
  Examen; scheme stats count taxa; specimen unlink on delete; iRecord sync holds rows on a lookup
  failure; VC from grid ref (one rule); workbook loader keeps qty; initials required; Na/NA told
  apart by line, imports refuse mis-spelt codes, Codex/Examen label both. Data scripts applied 24
  Nov: 703 OBS-USR keys -> WJH; grid_precision filled (2,422).
- **Make specimens** (`25570c9`): Keep column in Data Entry (K ticks; "made N" once made; header
  sort puts made rows first) and Observation Data action; review screen (one per row up to the
  No. less any made; condition Good; prep from order; storage/drawer optional); preview with
  rec./det.; backup; linked at commit, taking the record's final details. Keep column added live
  25 Nov (`add_staging_check_columns.py --apply`). Tried in the sandbox: commit route,
  Observation Data route, delete with unlink -- all passed.
- **Sandbox** (`scripts\make_sandbox.py`, `launchers\run_sandbox.bat`): a copy of the data at
  `C:\BiologicalSoftware_Sandbox`; banner and title say SANDBOX; backups, photos and the CSV
  backup stay inside it. Use it to try a round before it touches live data.
- Delete box names grid ref, No. and sex (`070c029`).

**Delivered 25 Nov, Wil to test and commit:** Edit Specimen fills VC and map on opening (F119);
Codex status line labels Na / NA; `scripts\_oneoff\tidy_names_20261125.py` (F118, F120).

**Before committing Hook (job 4):** row 482 is empty apart from a copied VC (delete or leave);
possible doubles 89/83, 90/85 (re-typed on 18 Sep?), 166/137 (*Noctua pronuba* twice in one MV
list), 417/413 and 646/644 (same sample, different counts -- separate traps?).
**Before committing Scunthorpe:** run the tidy script (F118).

**Open, small:** the six name questions (F120). *(Done 30 Nov: spider (Araneae) default preparation "In alcohol"; the pre-commit check for Stage / Method / Sex values (F121); Coedely and Warwick frozen in `reference_figures.json`.)*
**Wil to decide:** one spelling per person on records (F120 -- affects stats and iRecord).
**Next options:** Katy's laptop install (item 10) with an away-mode test first; Data Entry banner
redesign (item 4); data tidies F15/F16; bracket renames (34).

## Next (19 Nov): report tools done -- stop adding to them until a real report shows a gap

**Committed and pushed (`d9d30d5`, `dc82d40`), Wil's tests passed, full suite 2,515 passed:**
Round A and its follow-ups, after the Nottingham Business Park report (submitted 18 Nov). Data
Entry *Visits & weather*; Examen *Export ▾* menu with the **Report pack**; status marks
([brackets], revised figures, remembered status, *Status marks…* list); *Benchmark…*; species
counts invertebrates only; record lines as sentences; Wil's own accounts in the pack. Report
template (`.dotx`), paragraph library and Key Species research are in `FLAUNA\Templates\Reports\`
(not in git). Data fixes run 18 Nov: Notts Pitfall 1 re-dated, *P. madidus* sexes, earwig agg →
*F. auricularia* (32 records on one TVK).

**Being built (19 Nov):** Examen *Missing profiles…* -- the Key Species of a survey with no account
of Wil's, opening Observatum's profile editor. The last report-tools item agreed (Wil, 18 Nov 22:14).

**Agreed not to do (18 Nov):** Round B (Examen assembling a whole report draft); a profile editor
inside Examen (Observatum's is opened instead). The Word / PDF assessment reports stay at the
bottom of the Export menu (Wil no longer uses them).

**Small, when convenient:**
- Examen: the hidden Data Entry job picker's species column counts raw names (out of sight while
  the button is hidden).

**Done 19 Nov (delivered, Wil's tests next):** a commit clears completely empty grid rows and
closes the job (F116); the accumulation curve counts a species once by TVK or name, so its end
equals the species count on every survey; Nottingham Business Park in `reference_figures.json`.

## Next (16 Nov): Rounds 18–20 committed and pushed; Round 21 (1940s theme) being built

**On the PC and pushed (`a5d22fe`):** Rounds 18–20. Round 18 (named text sizes, map zoom to ~1 km,
import guards, one-step record create, one grid-reference converter, Data Entry fold button, emptying
a grid ref clears lat/long). Round 19 (new Home: map card, species card, last 10 new species; table
text 13 px; grid-square overlay on maps and exports; scheme tetrad letters match the standard).
Round 20 (text one step bigger: caption 13, small 14, body 15, body_large 16, heading 17, title 19,
tables 14 px / 28 px rows, saved column widths scaled once; Home: species card fixed height, map card
recorded-or-not with a year list, Year list chart in place of Notable records; Contributed tab → a
"Contributed records…" window from Observation Data; years follow the calendar (Quick Select five
years, decade bands, Munia year boxes, one two-digit-year rule, "status unavailable"); Esc ends
Mapping Identify). Wil's tests passed 16 Nov; full suite 2,340 passed; reference check ALL MATCH.

**Round 21 (agreed 16 Nov, 19:17), being built:** the 1940s theme Wil chose (post-war nature book:
cream page, cloth-green header with a mustard rule, rust accent; Cormorant SC headings, EB Garamond
text, both bundled, open licence). Step 1 every written-in colour in the views onto theme tokens
(Naturalist unchanged to the pixel); step 2 Settings › Appearance › Theme (Naturalist / 1940s, takes
effect next start; Observatum and Data Entry only — Examen, Curator, Munia, Codex, Lector, Atrium,
maps, exports and reports stay Naturalist); step 3 the theme; step 4 pictures in both themes.

**Wil's list of 11 Nov** (project note `claude/61_Wils_List_20261111.md`, with his answers): done in
Round 20: 1–3, 5–8. Open, in order: Round 22 photo health check (read-only script) + photo test
session (9); nightly automatic off-site backup with "last backed up" shown (11); partner's laptop
install with its own data folder and an "Update" file that fetches the latest pushed version (10);
Data Entry banner redesign from mock-ups (4; Wil uses species details, workbook summary + traps,
mini-maps + legend); then laptop data entry by job files via a OneDrive folder or file export (12;
after away mode is tested) and shared scheme reviewing with his partner, split by dataset (13, with M1).

**Tests waiting** (put off until the importers are tested with fresh data, Wil 11 Nov): edit a record,
empty its grid ref, put it back (VC, lat/long clear); scheme import wizard to the confirm page ("cannot
be removed" sentence); Data Entry commit of a small job (trap, visit, sub-location, sort key); Species
Match Report opened once (F41). Quick Entry's test is dropped (Quick Entry removed in Round 19). Older:
away mode (Round 9, never tested; needed before laptop entry); Read back checking on the Coedely test
copy (Round 8); Records from photos tests 9–11 (Round 6); two-photo records review; Drawer in hand on
the 1280×720 laptop (Test 36).

**Open:**
- Data tidy (each a script, dry run first): `subfamily` NULL vs '' (F16); two specimens without a TVK
  (F15); ~~has `link_specimens_to_observations.py --apply` (~1,115 links) been run?~~ answered 3 Dec: only 128 specimens have an `observation_id`, so the ~1,115 certain links were never applied; has
  `rename_bracket_numbers_20261024.py` (F94, 33 "(2)" names) been run?
- Map content deferred: OS 1:250k colour raster review; Small Settlements; railway tunnels drawn as surface.
- Wil's decisions: the `seed_codex.py` DELETE. (Coedely Park frozen in `reference_figures.json` 30 Nov, done.)
- Away mode: F90 closed (Codex Manager is read-only; the Lector store refuses away mode). Scripts still open: see "Next (3 Dec)".
- Big jobs, in the suggested order: specimens → records (Q23–Q33); final Recording Scheme dataset (M1);
  first real iRecord round trip; phone photo intake (B4); batch maps screen (Q41–Q50); Data Entry map
  switch-over; **3D view in Qt's built-in Chromium with three.js (parked by Wil 10 Nov; F107)**.
- Lector parked after the Round 15 delete-search test (Wil, 10 Nov): the rest of its Round 15 tests wait.

## Next (26 Oct): Round 15 built overnight (`202e586`) -- DONE: tested and committed 10 Nov

Built since 24 Oct, delivered and byte-checked on the PC, none of it committed by Wil yet: Round 14
part 1 (`cb17dbf`), light scheme (`9676d04`), maps round 1 (`9a9056d`), environment data fixes
(`71b195a`, `c9a7915`), maps round 2 (`74ef858`: Layers window, classes, Identify details, 3D aspect,
crash log), Round 15 (`202e586`). Handover: project note `claude/55_Overnight_Round15_20261026.md`.

**Wil's notes of 25 Oct (20:54), built in Round 15:** Lector delete search; not-relevant pages hidden
and removable; fuzzy species suggestions; free-text (author/place) searches via BHL PublicationSearch;
user tags; colour-blind-safe status marks with a key; reading-list filters and sorts; Translate (Google
Translate in the browser); extracted records (form, list, CSV for `import_contributed.py`); BHL key guide;
installer files (`packaging/lector`, not yet built); manual with annotated screenshots
(`Lector/docs/manual`). Observatum data reference column (migration `scripts/add_data_reference.py`, not
yet applied). Map export preview with counts, first/last record, decades and phenology (off by default).

**Open from Round 15 (decide or check):**
- BHL PublicationSearch parameter names (`searchterm`, `searchtype=F`) were taken from the rbhl package;
  check with a live search. Results are books/articles, stored as pages with negative ids and no text.
- `import_contributed.py` reads .xlsx only: the Lector CSV must be saved as a workbook first, and the
  reference is given with `--reference`, not read from the column.
- "All columns" client exports now include `data_reference` (a private note such as "Joe Bloggs, data
  to 1990"): leave it in or keep it out of client exports? (review MINOR)
- Lector backups go to `data\_backups` (as `upgrade.py` always has); CLAUDE.md names
  `C:\BiologicalSoftware_Backups\reference\`: which?
- A Reference edit is not counted as an iRecord edit (review: correct, the sync never writes it).
- Imports stamp the Reference on new rows only; rows an import updates keep theirs.
- Recorders on the export page are names as given (split on ";", "&", "and"); "Lyons, G." and
  "Graeme Lyons" count twice.
- Speed, measured after the converter runs on the PC: a third level of detail (visible: small woods go at
  wide views) and tiled drawing only if still needed. Database speed-ups (one kept connection, batched
  importer lookups, Examen's lazy openpyxl) are a separate reviewed round (`speed_report` D1, D2, S1).
- Python 3.14.0 on the PC: update to 3.14.7 (the GC crash; Round 15 also removed the crash site).

## Next (24 Oct): the plan, and what is open

The order, from the Claude doc "Suite Review and Development Plan -- 24 Oct 2026", is in
`04_Roadmap.md` (rounds 12–27). Rounds 12–15 are being built together as "Round 12".

**Built since 14 Oct, waiting for Wil's tests and commit** (`02b_History.md` has Rounds 7–9; Rounds
10–11 below): Round 7 (16 Oct), Round 8 (17 Oct), Round 9 (18 Oct), Round 10 (18 Oct), Round 11
(19 Oct, `ed71524`). What they cover is in `02` §1, `09` and `01`. Round 11 on the PC 19 Oct: Wil's
Observatum checks and the commit are still to do.

**Half built (open):**
- **Away mode guards** (Round 9). Round 12 fixed the photo moves and direct writes; F90 (Lector store, Codex Manager) is closed. About 25 scripts still lack a refusal ("Next (3 Dec)").
- **B4 photo intake:** phone photos only. No microscope/Mosaic path (Q71), no OneDrive Inbox, no move
  log with undo.
- **Data Entry map shims:** done -- `DataEntry/raster_map.py` no longer exists and `info_panel.py` /
  `data_entry_widget.py` import from `shared/maps` directly (corrected 24 Nov 2026).
- **A3 retirement:** Data Entry's own iRecord export is removed (`_do_irecord_export` has no caller);
  "Check iRecord return" is kept for old awaiting jobs. (`09` §9 corrected.)
- **Commercial Reports "coming soon" line** (Site Species List, Project Summary, Site Comparison,
  Survey Effort): schedule or remove.
- **Sync settings panel:** done -- archived 10 Nov 2026 (`_archive\sync_panel_20261110`).
- **Map layers, Wil's checks:** deferred: OS 1:250k Colour Raster (review after Round 11), a map Identify
  tool (asked 19 Oct; names must be joined to shapes at build), Small Settlements (212,705; the type is
  spelled "Small Settlements"; not included); railway tunnels are drawn as surface track.

**Not started (kept):** B11/Q54 compact banner; Q80 CIEEM bands (Round 12 builds it); Q77 ISIS field;
Q78 data-sharing sentence and the sensitive flag (F15); status printed with its source; scoping-out
table; SQI per habitat with key species; IEC by grade; compartments untested on real data; C(1) specimen
photos on field records; the first real iRecord round trip; M1/M2/M3; D13 partner install
(`reset_database.py` schema drift: fixed Round 12, and fixed again 3 Dec); Lector Q94, Q95 (Round 12), Q97; the
decade option in Mapping; Batch maps screen; map phase 2 (Q37); the edit dialog's stale taxonomy on a
re-det (`40_Code_Sweep` §2a, F95: Round 12, G1).

---

## Next: the small-fixes round (agreed 12 Oct, 16:40)

| # | Fix | Source / decision |
|---|---|---|
| 1 | **Species search lists:** row text clipped at the bottom (descenders: *Aclypea opaca*, *Agabus brunneus*); each name drawn in a bordered box; a plant genus offered for "beetle" ("All Leptochloa (beetle-grass) — group"); doubled brackets ("All Curculionidae (beetles (weevils)) — group"); **when the typed word is a group word, the "All … — group" choices come first** (change to R9-32) | 12 Oct outstanding Test 2; **built Round 9 A; tested and passed 14 Oct (F49)** |
| 2 | **See-through drop-down popups:** Quick Entry's Project list draws over the form behind it with a text shadow. Give popups an opaque background; check every combo popup in the suite | Test 3; **built Round 9 A; tested and passed 14 Oct (F50)** |
| 3 | **Import wizards, picked names:** the observation wizard's double-click pick keeps no "File had …" note and loses the original name (bug); one wording for "picked by you" / "resolved by you as"; the same row numbering in all three wizards (scheme counts from 1, the others from 2) | Import test files, 12 Oct; **built Round 9 A; tested and passed 14 Oct (F51)** |
| 4 | ✅ *Built 12 Oct (R9 B1); relabel run, F52 closed 14 Oct.* **Butterflies labelled "insect – moth":** the map was already one (`shared/taxon_groups.py`, since 10 Oct; the old wizard copies are gone); relabel the 42 records with `backfill_taxon_groups.py --relabel-only --tables observations` (dry run first; new option: corrects labels, fills no blanks) | Q63 |
| 5 | ✅ *Built 12 Oct (R9 B2).* **"Date before 1700" check** in the cleaning report (*Alosterna tabacicolor* 1500; *Acanthocinus aedilis*, *Agapanthia villosoviridescens* 1675); 132 scheme records on the 10 Oct copy; Contributed added as a third source | Q65 |
| 6 | ✅ *Built 12 Oct (R9 B3); `mark_scheme_irecord_duplicates.py` run on the PC, F53 closed (110,510 → 76,389).* **Scheme iRecord duplicates:** mark the 34,121 NBN "Longhorn beetle data from iRecord" copies that share an iRecord ID so each record counts once, keeping the iRecord copy. A flag, not a delete; reversible. Other tiers wait for the final dataset | Q59 |
| 7 | ✅ *Done 12 Oct (R9 B4a).* **Sundon reference figures:** `reference_figures.json` now 231 species / 19 key / SQI 125, Pantheon 114, strict 114 / 19 (Jon's IDs accepted as recorded) | Q66 |
| 8 | ✅ *Built 12 Oct (R9 B4b).* ***Sympetrum nigrescens*** linked to *S. striolatum* in Pantheon Only mode: a local correction to the bridge, flagged (`shared/pantheon_bridge_corrections.csv`; strict key −1 at six surveys, `02`) | Q67 |
| 9 | ✅ *Fixed 13 Oct (F79).* **Test-order flake:** offscreen Qt on Windows had no fonts; `tests/conftest.py` sets `QT_QPA_FONTDIR`, so the layout tests pass in any order and in parallel | Q89, note 43 |
| 10 | ✅ *Done 13 Oct (warm-up).* **Retire the scheme month chart's never-built species dropdown** (`stat_widgets.py` `_species_combo`): removed; the code kept in `_archive/month_chart_species_filter_20261013/removed_code.txt` (the service's `get_monthly_counts_by_species` left in place) | Q64 |
| 11 | *Partly done:* F59 (`548a6fa`), INF10, OBS-23, the import key fallback (F82), the personal duplicate check, "Skipped duplicates always 0" (IMP-16), specimen import sex (IMP-7) are done; the rest not re-checked 24 Oct. **Suite-review leftovers sweep** (Tier 3 and 4: OBS-22/23, INF5–11, CDX-4, OBS-25/27, SRCH20/22, MAP13/15/16, DE10–14, IMP-18): verify each, fix or close; about half a session | Q90, note 39 §4.11 |
| 12 | *Open (B11/Q54).* **Data Entry compact banner:** a toggle that folds the cards to one line, for short laptop screens (about 7 grid rows at 1280×720) | Q54 |
| 13 | ✅ *Done 13 Oct (warm-up).* **Species lookup ↔ Species Info:** Home › Species Info "Open in Species lookup →" opens Stats/Reports › Species on that species; Species lookup "Show on Home" shows it in Species Info | Q55 |
| 14 | ✅ *Built 13 Oct (R10 A1, F68).* **What filter group choices filter:** "All Coccinellidae (ladybirds) — group" picked in the Species box keeps every record at or below the taxon (by TVK); the chip names the group | Round 9 test 11 |
| 15 | ✅ *Built 13 Oct (R10 A2, F69).* **Species box drop-down on the quick filter bars** (Observation Data, Recording Scheme, Contributed): the shared species list with group choices, scoped to the tab's species; typed text still filters | Round 9 test 15 |
| 16 | ✅ *Built 13 Oct (R10 A3, F70).* **Examen Species Database:** group rows drawn like the others; a clicked group lists its species with "Back to search results"; cap 1,000 with "First 1,000 shown — type more to narrow" | Round 9 test 31 |
| 17 | ✅ *Built 13 Oct (R11 A), to test.* **One search box in What that finds everything:** one box "Search species, groups, families, orders…" and one list -- groups the text names first (a common word: "All Coccinellidae (ladybirds) — group"; the tab's orders and families), then taxon groups (found by their iRecord value too: "insect - butterfly" → Butterflies (Lepidoptera)), then species with common name and family ("Turdus merula  Blackbird · Turdidae"), all drawn by the shared painter; each pick a chip saying what it is (Species / Family / Order / Taxon group); the filters keep the old keys, so saved filters load unchanged and counts are the same (ladybird 901, Coleoptera 8,174, Cerambycidae 795, insect - butterfly 996, *Rutpela maculata* 62). Also F77 (Enter wiped the chips) | Wil, Round 9 test 11 |
| 18 | ✅ *Built 13 Oct (R10 B1), to test.* **Cleaning report:** the checks shown once (tiles; the tab strip under them retired; the clicked tile stays marked); iRecord ID cell drawn as a link and "Open in iRecord" enabled only for a row that has one (tooltip says why); the scheme's marked NBN copies left out by THE rule (`shared/scheme_duplicates.py`) with a tick box "Include NBN copies of iRecord records" (off) -- header line and the export's Summary say which; on Wil's PC 110,510 checked drops to 76,389 | F71, Round 9 Test 16 |
| 19 | ✅ *Built 13 Oct (R10 B2), Wil to run `add_hidden_at_column.py`.* **iRecord-safe delete and edit:** Delete on an observation with an iRecord ID asks (Open in iRecord / Deleted in iRecord -- remove here / Cancel); "remove here" HIDES (`observations.hidden_at`, `hidden_irecord_ids`; `shared/hidden_records.py` is THE rule, through `species_counting.copies_sql`, the repository's list queries and the `assessment_records` view); a download that brings the record again keeps it hidden and the cleaning report lists it under "Came back from iRecord -- check" with Show again; Edit shows a note (the local edit stays possible). The sync already UPDATES a held record (F73: not a fault) | F72, F73; agreed 12 Oct late |

✅ *Done 13 Oct (warm-up).* The Mapping switch "Districts (modern)" is now "**Local authority
districts**" (Q39; the source swap to Boundary-Line is in the map-layers job).

### Round 10 (13 Oct): quick fixes from Round 9 testing — C (Drawer in hand, calendar, sort keys)

| # | Fix | Source / decision |
|---|---|---|
| C1 | ✅ *Built 13 Oct, to test.* **Drawer in hand tick boxes** drew nothing when ticked: the list's tick is the suite's `TickDelegate` in its own column, rows like the Insect Collection table; the "Show" radio buttons use `tick_mark.radio_qss` (F74) | Tests 20–25 |
| C2 | ✅ *Built 13 Oct, to test.* **"Not yet / Already in a drawer"** boxes replaced by one "Show:" choice — Not yet in a drawer (default) / All specimens / Only this drawer; the drawer's own specimens always show (F75) | Wil, Round 9 |
| C3 | ✅ *Built 13 Oct, to test.* **Date calendar pop-ups** styled once for the application (`shared/calendar_style.py`): readable Moss Green header, themed arrows, amber weekends, today in the accent — Quick Entry, When filter, Mark commercial, import wizard, Data Entry, date filters (F76) | Test 7 |
| C4 | ✅ *Built 13 Oct, Wil to run.* **Old-format sort keys** (`'000204…'` strings on 41 observations in the 10 Oct copy, incl. *Isoaeschna isoceles* 10743–4, whose TVK is superseded — the key comes from the current taxon *Aeshna isoceles*): `backfill_taxon_groups.py --fix-odd-keys` (dry run, backup, `--apply`) | Wil, Round 9 |

---

### Next (14 Oct evening, `claude/50`)

**Round 6 (14 Oct evening), built, to test** (Wil asked for every remaining photo and
specimen job in one round):
1. **Records from phone photos** (Data Entry › Jobs › "Records from photos…"): JPEGs from the
   capture folder (`Desktop\image`, Change folder… remembered); species picked from the list;
   photos of one date within 100 m make one row (6-figure grid ref from the GPS, blank without);
   job chosen each time (Personal first); an existing record of that species, date and place is
   offered first; or "Species folder only". Photo names "Genus species - Common Name 14.x.26".
2. **Review sheet** for the photos with several candidate specimens:
   `photo_review_sheet.py` (identical groups paired one to one, sex matches suggested, the rest
   for Wil; a link per photo) and `apply_photo_review.py` (dry run, then `--apply` with backup).
3. **Grid refs on photos:** the Photos window's tooltip and the viewer's title show the grid ref
   of the linked record (a specimen's field record, else the specimen). Display only.
4. **Records from specimens:** `stage_records_from_specimens.py` makes Data Entry rows (dry run
   on the 14 Oct copy: 540 records to stage, 87 season-only to check one by one, 167 held by
   Q24/Q29/Q30); committing links the specimens. **Insect Collection › "Specimens to check…"**:
   near misses (506) and possible re-IDs to link by hand, Make record, Checked, whole-visit date
   change, Open in iRecord.
5. **F34** (observation imports store the sort key, superfamily, subfamily). F52 and F2 closed;
   F55 needs Wil (Q98, `06`).

Left of photos after round 6: Wil's review of two-photo records ("Not this record"); main photo
in the record dialog and photos in reports, if wanted. Bicester Graven Hill: 2023 is not
embargoed, 2025 is (Wil, 14 Oct; settles that part of Q60), and the jobs from specimens follow.
Review fixes delivered with round 6: an iRecord re-det brings the new species' sort key;
Records from photos backs up the database once before its first write.

Round 6 tests (14 Oct evening): 1–8 and 12–14 passed; 9–11 (Records from photos) postponed
until Wil's photos are sorted; 15 partly (F87); 16 left for the tidy-up; 17 optional.

### The order of work from here (Wil, 14 Oct 21:41; Claude doc "Observatum Outstanding Work")

**Reports first.** Development in the meantime is small fixes only; big features wait.

- **A. Now:** finish the IDs in Hook, Notts, Coedely, Scunthorpe, Warwick (and Bugs of the
  North); microscope photos onto their rows; commit; Examen; write the reports. **Decide F55
  (Q98) before any report with *Philanthus triangulum*.** The specimen jobs come out of Data
  Entry first (`stage_records_from_specimens.py --undo`).
- **B. Small fixes in the gaps (each < 1 h):** ~~commit round 6; tick boxes green + audit;
  dd/mm/yyyy everywhere; F86; F87~~ (done, round 7, 16 Oct; with the Data Entry Check mark,
  Export for checking and Last entered row). Left: Elmley upload decision. *Read back checking built 17 Oct (round 8), to test with the
  Coedely test copy (`scripts/copy_job_for_test.py`); then discard the test job.*
- **C. After the reports, in order:** (1) specimen photos shown on their field records (📷 count
  in Observation Data, "via specimen" in the Photos window; display only; agreed 14 Oct);
  (2) re-run `stage_records_from_specimens.py`; (3) check and commit those jobs, deciding whether
  issued surveys take new species (Kent Deadwood +5 incl. *Paracorymbia fulva*, Graven Hill
  2023 +2, Derby +1 on 14 Oct); (4) Specimens to check (503 near misses, 40 re-IDs, held);
  (5) two-photo records; Records from photos tests; the first real iRecord round trip.
- **D. Winter** — see below; then the big jobs.

### Winter jobs (confirmed)

- [ ] The 83 blank rows of the photo review sheet (`scripts\_oneoff\photo_review_20261014_202624.xlsx`):
  which specimen each photo shows, then `apply_photo_review.py` again.
- [ ] *Conops quadrifasciatus* 10.viii.22: photos "(1a)" and "(1.b)" were linked to specimens 1775
  and 1776; probably one specimen. Also any other "(2)" pair that is two shots of one insect.

To confirm as winter: the partner's laptop install (Q2 says winter); Specimens to check if it
does not fit before; Records from photos testing if the photos are not sorted before.

Later / parked: Lector walkthrough and tests. Test 36 (Drawer in hand on the 1280×720 laptop).
F72's uncovered raw queries for hidden records: decide whether to sweep.

## Then: the big jobs (Q1 open; suggested order below, `04_Roadmap.md`)

| Job | Size | State of the decisions |
|---|---|---|
| **Specimens → records** | Wil's checking, 6–10 h | **Built 14 Oct (round 6)**: script, Data Entry jobs, Specimens to check. Code done: `scripts/stage_records_from_specimens.py` (with `--undo`), `shared/specimens_to_check.py`, the Specimens to check dialog. The jobs were undone 14 Oct; the re-run is pending (C(2)). Left: Wil runs it, checks and commits the jobs, links the near misses by hand |
| **Final Recording Scheme dataset** (M1) | 1 h of questions, 2 sessions | Q4: questions straight after the next big job. Q72/Q73 answered; Q57–Q59 feed it |
| **iRecord round trip, then Photos** (lean plan below) | about 8 hours | A1–A3, B1–B3, B5, bench photos, viewer done 13–14 Oct; review sheet, intake, grid refs built in round 6 (to test). Left: the first real iRecord round trip |
| **Partner's laptop install** | 8–11 days | **Winter**, after photos and the scheme dataset (Q2). Full suite (Q68). For Wil's own laptop, away mode (read-only copy, Option 2, decided 17 Oct) replaces the older "separate databases, export/import (Q3)" plan; the partner install (D13) is separate. Her own empty database plus an optional practice database with sample data (Q69) |
| Optional: **map background layers** | 3–4 days | **Phase 1 built 17 Oct (Round 8), colours and speed Round 9, picture-sliding pan Round 10, context layers and relief Round 11** (`01` §4c). Built on the PC 19 Oct. Left: Wil's checks and commit; phase 2 (SSSI/NNR, ancient woodland) later (Q37) |
| Optional: **Atrium icons and restyle** | about 1 session | Q52/Q53: Claude drafts a silhouette for each app from the Observatum logo for Wil to approve; icon files in git are fine; Munia's look checked here |
| Optional: **splash and loading redesign** | about 1 session | Q51: *largely done in Round 5* (`views/splash_progress.py`: the bar follows the real steps) |
| Winter: **C4 import wizard merge** | 4–7 days | Q84–Q87 answered (Q85 to confirm) |
| Winter: **report contents** | 2–3 sessions | Q74–Q80, Q83 answered |
| Later: **batch maps screen** | 1 session | Q41–Q50 answered; the script is enough for now |

### iRecord round trip and photos: the lean plan (agreed 13 Oct, late; replaces the staged plan)

Why the sync comes first: a photo link hangs on a record, so the record must keep one identity
from Data Entry through iRecord and back. Detail: `docs/drafts/photos_design_update.md`,
sections "13 October (late)" and "13 October (night)".

**Finding, 13 Oct 22:29:** iRecord **keeps an External key we supply.** Wil uploaded his 46
Farthinghoe records (26/06/2026, SP521403) with keys `OBS-WJH-IRTEST-20261013-0001…0046`
through the spreadsheet uploader; record 57539766 shows `OBS-WJH-IRTEST-20261013-0026`. The
download sent the same evening was older (newest input 19/06/2026, highest ID 53,796,418) and
does not hold them yet. The new importer fails with "Call to a member function load_values()
on false" (Wil to ask iRecord).

**Re-determinations (agreed 13 Oct):** the sync takes species and determiner from iRecord, so a
re-det made only in Observatum is put back by the next sync. Fix with A2: one side changed since
the last sync → that side wins; both changed → listed to choose. Editing a record that has an
iRecord ID shows "This record is in iRecord -- change it there too (Open in iRecord)". When a
record's species changes, its linked specimen photos move and rename with it (logged, undo).
A determination history is left until wanted.

| # | Stage | Est. | Notes |
|---|---|---|---|
| A1 | **Test the sync's matching** with the returned IRTEST records | ~5 min | ✅ *Done 14 Oct:* all 46 keys returned and matched (`check_irecord_download.py`) |
| A2 | **Sync guard:** key or ID naming several records held, not added; backup before every sync; **conflict check** (re-dets, local edits); the iRecord note on edit | ~1.5 h | ✅ *Done 14 Oct* (F83; `add_local_edited_column.py` run). Keys made unique first (F82) |
| A3 | **Personal jobs work like commercial:** Data Entry creates the record and its key at commit; the CSV carries it as External key; the sync pairs by key. "Check iRecord return" pairing retires | ~1 h | ✅ *Done 14 Oct; changed same day:* personal jobs just **Commit**; records go to iRecord in bulk from Observatum's export (External key), then the sync. Routine: export → upload → sync before the next export |
| B1 | **Consolidate specimen photos into Life** | -- | ✅ *Done 13 Oct 23:44* (below) |
| B2 | **Record ↔ photo links:** one small table (migration, dry run, backup); the 987 microscope photos with exactly one matching specimen linked by script. **No index of the library**: the species folder is the index | ~1 h | ✅ *Done 13–14 Oct* |
| B3 | **Photos button and window:** the species folder's photos, this record's first; "file not found" shown if a linked file is gone | ~1 h | ✅ *Done 13–14 Oct* (link / unlink by hand) |
| B4 | **Photo intake** -- one screen for the Mosaic folder and a phone Inbox folder: thumbnails with date and GPS grid ref; type the species once for a selection; then species only / attach to a record (suggested by species, date, place) / make a record (Data Entry row) / leave. Move and rename to the standard, log, undo | ~3.5 h | After A3. Check Pixel motion photos/RAW and phone GPS first |
| B5 | **Re-det moves the record's photos** (same move code) | ~30 min | ✅ *Done 13–14 Oct*, also for a re-det that arrives by sync |
| B6 | **Bench photos in Data Entry:** Photo… on a row (capture folder `Desktop\image`, setting; views head / gen / add your own); names "Amara aenea male gen 5.vi.26" (no capitals but the genus); photos wait in `Media\Photos\_Bench` and go to the species' Specimen folder at commit (species picked from the list only); a species change renames them in `_Bench`; deleting rows asks "back to capture folder / leave in _Bench". A specimen is never made from a record (added to the Insect Collection by hand) | -- | ✅ *Done 14 Oct* (take 2 after Wil's test; F84) |
| | **Total** | **~8 h** | Later, when wanted: main photo in the record dialog, determination history, photos in reports, stacking |

### Decided, waiting for its build

**Specimens → records (Q23–Q33):** a specimen is Wil's when the collector field names him,
alone or with others (Q23); the 147 "unknown" specimens are held back until those surveys'
field data are entered (Q24); commercial specimens matched only by season are **reviewed one
by one** (Q25); new Bicester Graven Hill records (97 from 109 specimens) take that survey's
embargo (Q26); none of the Personal top sites are surveys (Q27); **all 506 near misses linked
by hand**, no script (Q28); the 39 possible re-identifications checked by hand first (Q29); the
37 already in the scheme listed only (Q30); no other collection marked shareable yet (Q31);
the 2 with missing details left (Q32); no bulk "checked" script, drawer by drawer (Q33). Earlier:
one record per species/date/place with the count as a minimum; other people's specimens for
Wil's use only, never exported, unless "historic, unpublished: OK to share".

**Photos (Q5, Q13–Q22, Q71):** phone photos reach the PC by OneDrive camera upload into an
Inbox; Google Photos for viewing (Q5). The media library (45 GB) goes in the backup mirror,
**and the backup moves from the USB pen to one of Wil's larger external drives** (Q13, to
discuss). New-species Inbox photos go to `Life\_New species\<Genus species>\` (Q16); phone GPS
6-figure by default, 8 optional, a record only on "Make a new record" (Q17); credit "Wil
Heeney / Flauna Ecology", All rights reserved, changeable per photo (Q18); unlinked photos link
to the species (Q19); P10–P13 as recommended (Q20); the four Inbox choices are enough (Q21);
**a photo edited in Google Photos replaces the original** (Q22, not the recommendation; the
build must say what happens to the original file). **Microscope (Q71): capture to the Inbox,
not only stacked images** (single captures too, so P3 changes); a live view maybe; look into
coding focus stacking or driving the free stacking software Wil uses.

**Map layers (Wil, 17 Oct; built 18 Oct, Rounds 9–10; Wil's checks pending):** (1) a setting for each
layer's colour (Layers menu > Colours…, remembered, Reset); (2) paint speed: "a little bit laggy".
Likely causes: roads_gb holds 123k separate pieces and roads_county 309k (join them by type at build
time, linemerge); every layer is re-projected point by point whenever the view changes (cache the
projected paths in OSGB and draw through the painter's transform instead; cache the background as a
picture per view, as species_dist_map does). Measure first: time each layer's paint with `--timing`.

**Map layers (Q6, Q34–Q40):** OS Open Zoomstack, one 3.8 GB download (Q6); rivers and lakes on
by default, the rest off (Q34); **districts from current OS Boundary-Line** (Q35, *done*) under the label "Local authority districts" (Q39); the atlas PNG prints what is
ticked (Q36, *done*, `shared/maps/atlas_sheet.py`); phase 2 (SSSI/NNR, ancient woodland) later (Q37); the map credit built from the
layers drawn (Q38, *done*); VC boundary colour and width kept (Q40).

**Batch maps (Q41–Q50):** screen later (Q41); date classes pre-1970 / 1970–99 / 2000–19 / 2020+,
editable (Q42); class by first record, latest as an option (Q43); cumulative frames, new squares
in a second colour (Q44); decades from 1950 plus "to 1949" (Q45); `Genus_species_grid_area.png`
(Q46); `Documents\Observatum batch maps\<date>_<label>\` (Q47); one A4 page per species (Q48);
keep an empty species' page and index row (Q49); longhorn checklist order (Q50).

**Scheme dataset and data clean-up:** statuses not reviewed / in the final dataset / set aside
with a reason (Q72); review by rules, exceptions by hand (Q73); the 39 "unclear" and 173
small-dataset 1 January dates left and flagged in the final dataset (Q57, Q58); month charts do
not follow the counting switches (Q56); the 5 genus "hybrids" fixed in iRecord (Q62).

**Reports and Examen (Q74–Q83):** the Word export stays an appendix (Q74); no visit table for
now (Q75); no auto-drafted limitations (Q76); **a project field for ISIS compliance** (Q77); a
generated data-sharing sentence **and** a Codex "sensitive species" flag (Q78); no LERC import
(Q79); quote the CIEEM 2019 validity bands (Q80); **keep the SQI 150/125 colour bands** (Q81,
F14 closed as Wil's choice); no approach to Adrian Fowles: Wil exports and keeps his own
saproxylic lists per site (Q82); Examen appendices in order → family → genus, then alphabetical
(Q83; revisit for Examen; drawers not answered).

**C4 wizard merge (Q84–Q87):** taxonomy overwritten from UKSI on a match (Q84); the stored name
becomes the UKSI name (Q85) -- **this differs from the note-41 answer "keep the recorded name"
on synonym remaps; suggested: keep the recorded name in a separate "name as recorded" field.
Confirm when building C4**; a name not found in a sync is a warning (Q86); a re-import changes
a narrow field list and never blanks a field (Q87).

**Housekeeping:** ~~merge `main` into `stable` (Q88, D3, F2)~~ done 14 Oct; Spider Extract SPD1–3 at the next free slot (Q91; separate repo).

---

## Lector (paused 12 Oct, Q7)

Built and tested: Rounds 7 and 8 (9 of 9 tests). Decided, to build when Lector resumes:
- "N runs" on the dashboard counts fetch runs only (Q94).
- A "+" line in `data\lector_synonyms.txt` wins over the suite corrections list (Q95; F102, Round 12).
- "Archive" a saved search: hidden from the dashboard, kept, restorable (Q97).
- Kept as built: Steel Blue accent and ticks (Q8, Q92); console keeps saved searches unless
  `--replace-search` (Q93). (Q96, the Square opacity slider, is Observatum's: kept as built.)
- Later, only if wanted: species-list searches (Q9); non-English journals with Argos offline
  translation for French/German, stored beside the OCR text and marked as machine translation
  (Q10); whether literature records become Observatum records is to decide later (Q11).

Waiting when Lector resumes: a rundown of how Lector works, then the test on a clean
`lector.db` (the current file set aside, not deleted); the manual checklist (A–N, about 130
items) in `docs/Lector_User_Manual.md`; later, final manuals for Lector and Observatum built
from annotated screenshots.

Wil's own steps in the window: untick the four held-back *Lamia* names (*L. rosenmulleri*,
*sartor*, *sutor*, *titillator*) in Edit and Save draft (his Test 2 Save and run stored them as
his choices, so `fix_lector_name_choices.py` rightly changes nothing); turn on "Skip index
pages" for *Lamia textor* (Q12); check the *Lamia* withdrawn list for wrongly dropped British
titles (Entomologist's Monthly Magazine apostrophe; Scottish Naturalist); re-export (the
`Lamia_textor.txt` / `_index.csv` in the exports folder are the old 111-page ones).

---

## Still Wil's to decide

| Q | Question | Note |
|---|---|---|
| Q1 | The next big job after the small fixes | Recommended: specimens → records |
| Q13 | Where the backup goes: move from the USB pen to a larger external drive | To discuss with the photos job |
| Q14, Q15 | Photos: stacked/no videos; no auto-confirm, one "Confirm all" button | No preference given: the recommendation stands unless changed (Q71 already widens P3) |
| Q60 | Embargo of Badshot Lea (190), Bicester 2023 (960), Kent Deadwood (28) | Revisit |
| Q61 | The 28 no-match names | Default: wait for the next UKSI; *Astur* → *Accipiter gentilis* by hand if wanted |
| Q70 | ✅ *Answered 13 Oct:* **TrueChrome 4K Pro**, captured with its own software **Mosaic** | Photos design note, 13 Oct section |
| Q71 | Which free stacking software Wil uses (not on the current PC; Mosaic does not stack). Stacking is not needed for the first stage (13 Oct) | Needed to decide "drive it" vs "code it" |
| Q83 | Checklist order for the collection drawers | Examen part answered |
| Q85 | Confirm the "name as recorded" field idea | When building C4 |
| Q11 | Literature records into Observatum | Later, with Lector |

---

## Reminders (no answer needed)

- `D:\` copy refreshed 13 Oct (robocopy run; confirm FAILED 0 and the read-only integrity check
  next time it is run).
- Test Observatum and Lector on a real laptop (the 150 % scaling check passed).
- Partner install: check `uk_vice_counties.svg` and `family_common_names.json` are present.
- ✅ VC outline file rebuilt on the PC 13 Oct (112 VCs, 15.0 MB; the old 2 MB file kept as
  `vc_brc_wgs84_before_20261013_195800.geojson`). Watch whether Mapping opens slower; if so,
  raise `SIMPLIFY_KEEP_EVERY` (now 5) in the script and re-run.
- `fix1_lector_years_dupes.py` can go from the project root (copy in `_archive\lector_fix1_20261011\`).
- Photos: before the Inbox build, check how the OneDrive app handles Pixel motion photos and RAW.
- Photos, 14 Oct: 30 specimen names standardised (log `data\photo_moves\redet_20261014_113022_938260.csv`;
  "Stenus similis B" became "b" -- check). `Philonthus laminatus gen 31.iii` has no year.
  Cleaning report > Photos… lists empty folders, `_Bench`, missing files and names to fix.
- Keys renumbered 14 Oct (2,719): old -> new in `scripts\_oneoff\renumbered_keys_20261014.csv`;
  backup `observatum_pre_renumber_keys_20261014_113137_100438.db`.
- 47 Elmley records (8 Oct entry, OBS-WJH-20261008-000001…047) not yet in iRecord: include
  four non-invertebrates (Cattle Egret, Mediterranean Gull, *Ballota nigra*, *Rumex crispus* ×2).
- Read NERR005 Table 17, p. 86, from Wil's copy before settling the report template.
- Slade Green: waiting for Wil's instruction.
- Photos moved 13 Oct 23:44 (1,469; log `scripts\_oneoff\photo_moves_log_20261013_234407.csv`;
  undo with `move_photos.py --reverse <log>`). Backup in
  `C:\BiologicalSoftware_Backups\photos_before_move_20261013\`. The emptied Microscope Photos,
  Dead Spiders and Dead Craneflies folders are left in place (Thumbs.db etc.): Wil retires them
  when happy. 15 photos in `Photos\_Photo review\`, 5 copies in `Photos\_duplicates_20261013\`.
- iRecord test upload (13 Oct): send the next download once it holds the 46 IRTEST records;
  Claude checks all 46 keys read-only before the sync. Ask iRecord about the new importer's
  `load_values()` error and whether an External key survives a verifier's edit. Survey shows
  "iRecord Import" and observation type "MV light trap": check before a real upload.
- iRecord: delete the 635 double submissions (D11); check the next sync, then retire
  `observatum_pre_sync_20261009.db` (D12).
- Download the Welsh S7 2026 xlsx (F6); questions for Chris Raper, including the *Lamia* rows (F11).
- Five survey key species still need accounts (`02` §3).
- Munia: no development; check its look from Atrium during the icon job.

---

## Gathered 12 Oct: mentioned somewhere, not yet on a list

From the sweep of notes 30–46, the repo docs, the drafts, the agent briefs and reports, and
`40_Code_Sweep` / `41_Groundwork`. Each still needs a decision or a slot.

| Item | Source |
|---|---|
| Final user manuals for Lector and Observatum from annotated screenshots | note 44 (plan 15:46) |
| Lector: `py -m Lector gui` from a bare prompt needs Observatum on `PYTHONPATH` (the launcher sets it); make it find it itself or say so | R8 docs agent report |
| Splash and loading: Wil wants to discuss them again (separate from the Q51 redesign?) | note 44, R12 Test 2 |
| Startup: one pause over 100 ms remains (stats order grid build, 106 ms) | PC `--timing` 12 Oct |
| ~~Recording Scheme tab never shows a load error~~ done 9 Oct (`548a6fa`, F59): a QMessageBox | `40_Code_Sweep` §1 |
| Observation edit dialog (F95, Round 12 G1): changing the species leaves taxon rank, kingdom, taxon group, superfamily, subfamily and sort key stale; the VC cannot be cleared | `40_Code_Sweep` §2 (latent) |
| `ObservationModel.create` fixed column list omits `import_notes`, survey and sort-key columns (callers patch with an UPDATE) | `40_Code_Sweep` §2 (latent) |
| ~~Observation import key fallback~~ done (F82, 14 Oct, `shared/observatum_keys.py`) | `40_Code_Sweep` §3; `41_Groundwork` §1.3 |
| ~~Personal duplicate check inside `except: pass`~~ done: `validation_worker` prints "duplicate check FAILED" | `41_Groundwork` §1.3 |
| Specimen import: the fuzzy lookup is unguarded (an error hangs the wizard on validation); cp1252 files refused (F103); ~~sex never imported~~ done (IMP-7) | `41_Groundwork` §1.2 P5 |
| Scheme import: ~~"Skipped duplicates" always 0~~ done (IMP-16); cf./agg. retry swallows errors; `SchemeImportRow` declares ~20 fields twice | `41_Groundwork` §1.1 S9 (check after I7b) |
| Scheme records can't be deleted in the app (by design since Round 2): a wrongly imported scheme file can only be undone by script. Say so in the scheme import wizard, or give a "remove this import batch" script | import test files agent, 12 Oct |
| Saproxylic E7 follow-ups: cumulative scope (other record types for a site), SQI for non-beetles, families with no modern review scored on 1999 statuses, show Alexander's 300 band | `41_Groundwork` E7 §8 Q4–Q7 |
| `shared/checklist_order.py` and the hooks exist; `scripts/build_checklists.py` (`8ffd785`) builds `shared/checklists/*.csv` (git-ignored) | code; A1, Q50, Q83 |
| Longhorn checklist CSV for batch-map order (Q50) | `drafts/batch_maps_design.md` Q9 |
| Batch maps: "decade" period option in the Mapping tab is still not implemented | `03b` H1–H6 note |
| Specimen links: answered 3 Dec -- only 128 specimens have an `observation_id`, so the about 1,115 certain links were never applied. Whether to apply them is still Wil's call (notes 40, 41) | notes 40, 41 |
| Observation Data autoload: settled by Round 6 (loads under the splash) | note 42 open decision (closed) |
| Species search index built last in the background: settled | note 43 (closed) |
| Gamification display issues (long term) | note 39 §4.10 |
| Exploratory: Observatum as host for IUCN Red List assessment support | note 39 §4.6 |
| Repo inside OneDrive: `.git` lock friction; revisit if it worsens | note 39 §4.9 |
| Performance list (cache_size/mmap, Qt model flags, fixed row heights, virtual table model) | note 39 §4.9 |
| DataEntry map shims (`raster_map.py` etc.): done -- the files are gone and DataEntry imports `shared/maps` directly (corrected 24 Nov 2026) | `03b` H1–H6; note 39 §4.8 |
| Philanthus triangulum carries an outdated RDB2 in Codex: check for a newer status and record it | Betteshanger analysis, 12 Oct |
| Map credit, boundary colour, district label: answered (Q38–Q40) | note 42 |

---

## Done since 10 October (for the record; detail in `02b_History.md`)

| Round | Built | Tested |
|---|---|---|
| Round 2 (10 Oct) | Old backlog A–F: counting switches everywhere, Cleaning Report, scheme read-only, scheme duplicate report, Home cards; small wins L8–L34; the note-36 decisions | Round 9, tests 1–43 (39 superseded, 40 skipped) |
| Round 3 (11 Oct) | R9-1 to R9-8, F43 script, specimen Field record box and scripts, batch maps script, photo groundwork; decisions D1–D8 | Round 10, 23 of 23 |
| Round 4 (11 Oct) | VC labels and boundaries, districts switch, coast, startup on first opening, narrow window, View scheme records, 1 January dates, specimen breakdown, Sundon | Round 11, 13 of 13 |
| Rounds 5–6 (11 Oct) | Borders drawn once, draw order, Home All card, laptop sizes, then "window early, rest behind" | Round 12, 4 of 4 |
| Round 7 (12 Oct) | Lector stage A (fix2, LEC1–6, saved searches, service) and the desktop window | Lector, 9 of 9 |
| Round 8 (12 Oct) | Lector L1–L16, Observatum O1 (pause) and O2 (square opacity), Lector manual, review fixes | Outstanding tests, all passed 12 Oct |
| Tests only (12 Oct) | B8 Check before commit; E3 Examen PDF; import test files (`tests/manual_import_files/`) | passed |
| Handover tasks (13 Oct) | One place for saved filters; cleaning report rows open Record Detail + Hidden here tile; disabled look on every button style; Species Lookup list painter; tests in parallel (`-n 6`) | all passed 13 Oct |
| 13–14 Oct | B2 links, B3 Photos window, B5 re-det moves; A2 sync guard (F83), A3; one key rule and renumber (F82); bench photos and take 2 (F84); cleaning report Photos | Wil, 14 Oct: tests and full suite 1,431 passed (bench photos); take 2 being tested |
| Rounds 7–11 (16–19 Oct) | Round 7: Check mark, To check only, Export for checking, Last entered row, F86/F87, green ticks, dd/mm/yyyy. Round 8: Read back checking, Test copy of a job, map layers phase 1. Round 9: layer colours, map speed, away mode. Round 10: picture-sliding pan, 40× zoom. Round 11: context layers and relief | Wil's tests pending (away mode not yet tested); detail in `02b_History.md` (Rounds 7–9 there) |
| 13 Oct (night) | A1 download check; B1 plan, review sheet, standard photo names (`15.ix.17`, sex lower case), move list, mover with log and reverse; 1,469 photos moved into Life | Wil, 13 Oct: tests, full suite 1,386, dry run 0 problems, move checked |
