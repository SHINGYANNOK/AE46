# Final pre-submission validation — 2026-12-20

The submission artifact is [AE46_Interim_Report.pdf](../AE46_Interim_Report.pdf),
52 pages, copied byte-for-byte from `main.pdf`. The records below this section
are historical and describe their earlier revisions.

- **PASS:** `python3 -S report/export_to_docx.py` and all **10/10** export
  acceptance tests. The exporter additionally recognizes the requested
  elevation symbol and shell continuation character, and ignores the
  layout-only `samepage` declaration. Logs: `final-docx-export.txt` and
  `final-docx-tests.txt`.
- **PASS:** `PATH="$HOME/.local/bin:$PATH" bash report/build.sh`.
  Final TeX/BibTeX logs contain **zero errors, zero undefined
  citations/references and zero overfull boxes**. Evidence:
  `final-tectonic-build.txt`, `../main.log`, `../main.blg` and
  `final-pdf-validation.txt`.
- **PASS:** extracted text from every PDF page has zero occurrences of
  all five user-specified forbidden phrases, the obsolete LQLC expansion,
  Word-export drafting instructions or Unicode em dashes. All TeX sources
  are free of em dashes and bold-colon lead-ins. Cover title and PDF title
  match; all three authors and Prof. Li-Ta Hsu appear correctly.
- **PASS:** each Appendix B command remains on the same page as its
  heading, including every continuation line. Figure 3 source now uses
  a 10 pt bar gap; the rendered 5.878 and 4.289 labels have a 7.14 pt
  horizontal gap on page 30. Every page was rendered and reviewed as a
  contact sheet for layout; the cover, figure and Appendix B were also
  inspected at larger scale. This does not substitute for a physical print
  check or line-by-line visual proofreading of every page.
- **PASS:** fresh archived verification, **486/486** metrics across
  **39** configurations, maximum dimensional difference
  `3.7252903e-09 m`; all **22/22** numerical tests pass. Logs:
  `final-archive-verification.txt` and `final-numerical-tests.txt`.
- **PASS:** an instrumented call to the unchanged adaptive selector over
  all 598 epochs of S0–S3 confirms **zero VDOP candidate rejections**.
  S2 has two nonconverged candidates at scale 0.5 and selects 1.0 on those
  two epochs. S0 takes the WLS consistency gate on all 598 epochs.
  The same data check confirms 1 s spacing and a 597 s observation window.
  Counts: `final-guard-diagnostics.txt`. This diagnostic does not replace
  the planned guard ablations and geometry stress-tests.
- **PASS:** bibliography bytes, every citation occurrence, all defining
  body display equations and every numerical token in the five result
  tables are preserved. Appendix A display equations differ only by the
  requested equivalent leverage notation. Evidence:
  `final-source-preservation.txt` and `final-pre-submission.diff`.
- **PASS:** GitHub API listings confirm that
  [SHINGYANNOK/AE46](https://github.com/SHINGYANNOK/AE46) hosts the prototype,
  verification scripts, Sai Sha data and report source. Dataset, prototype
  and verifier Git blob hashes match this checkout. The four named archive
  folders are absent from the repository root and are retained locally;
  their availability upon request follows the authors' supplied statement.
  Evidence: `final-github-check.json`. The checkout's existing `origin`
  points to `sing456123/FYP`; no remote settings or published files were changed.

Remaining build messages are four underfull paragraphs and font-path notices.
They are not LaTeX/BibTeX errors or overfull boxes. **NOT RUN:** Microsoft
Word visual pagination, physical printing, alternative TeX engines and an
actual Overleaf build. The regenerated DOCX retains its separate review-copy
insertion blocks; these do not appear in the submission PDF.

All task edits are confined to `report/`. Experimental code, datasets,
archives and unrelated uncommitted work were preserved. No commit, push or
submission-portal upload was performed. The current-work row is written for
the dated submission report, as requested; it does not certify a portal action
or completed supervisor review.

---

# Previous validation — 2026-12-18 (six sections and two appendices)

- **PASS:** `python3 -S report/export_to_docx.py` exports all six numbered
  sections, 30 references and Appendices A/B. The Word copy has 16 native
  tables including the cover, 62 labeled equation insertion blocks,
  four graphic insertion blocks and an editable algorithm procedure.
  Input order follows `main.tex`; appendix references use A/A.1/B.2.
  Output: `../Interim_Report_Draft.docx`; log: `structure-docx-export.txt`.
- **PASS:** all **10/10** export acceptance tests. Checks include the
  six-section order, seven management subsections, both appendices,
  appendix cross-references, exact command spacing/shell syntax, all
  24 benchmark rows, 30 references, typography, OOXML properties,
  relationships, ZIP integrity and XML parsing. No visible raw TeX
  commands remain. Log: `structure-docx-tests.txt`.
- **PASS:** `PATH="$HOME/.local/bin:$PATH" bash report/build.sh` produces
  `../main.pdf`, **53 pages**, with zero LaTeX/BibTeX errors, zero undefined
  references/citations and zero overfull boxes. Section 6 occupies exactly
  one page (43); References begin on page 44, Appendix A on 47 and
  Appendix B on 52. Logs: `structure-tectonic-build.txt`, `../main.log`
  and `../main.blg`.
- **PASS:** live archived verification, **486/486 metrics across 39
  configurations**, maximum dimensional difference `3.7252903e-09 m`.
  Log: `structure-archive-verification.txt`.
- **PASS:** live combined numerical tests, **22/22** (13 archive and nine
  prototype). Log: `structure-numerical-tests.txt`. The complete S0–S3
  benchmark was **not rerun for this restructuring**; the unchanged
  24 report rows remain checked against `prototype-verification.txt`.
  Historical runtime measurements are preserved.
- **PASS:** byte comparisons preserve the literature review, bibliography,
  all of Section 4 (including 4.3), three PGFPlots sources, macros,
  preamble, cover and abstract. Every original defining methodology
  equation, management table and Gantt source is retained verbatim.
  All 30 cited keys remain; the obsolete combined-methodology and old
  conclusion files are removed. Evidence: `structure-preservation.txt`
  and source-only `structure-upgrade.diff`.
- **PASS:** PDF integrity/pagination and exact Appendix B commands were
  checked using cached PyMuPDF. Selected pages were rendered and visually
  inspected for contents, management/Gantt, summary, equations and commands.
  This was a sampled review, not inspection of every page. Consolidated
  checks: `structure-final-validation.txt`.

Rubric coverage is now explicit: Appendix 1 formatting/frontmatter is
preserved; Appendix 2 contributions are in Section 5.5; Appendix 3's
management, difficulties, progress, resource and risk evidence is in
Sections 5.1–5.7, with methods in Section 3 and discrepancies in Section 4.3.
The six-section organization follows the user's requested layout; the
AAE13 exemplar itself was not available locally. Appendix 2 permits
project-specific organization and advises supervisor discussion.

**Remaining limits:** nonfatal pre-existing underfull paragraphs,
math-font substitutions and host-font path notices remain. The preserved
preamble prefers Times New Roman when installed and otherwise uses a
Times-compatible fallback. **NOT RUN:** Microsoft Word visual pagination,
alternative TeX engines and actual Overleaf compilation. The cover identities,
individual contribution evidence/shares and confirmed group GitHub URL
remain editable placeholders. Word equation/graphic insertion blocks
remain intentional review placeholders. No grade or final submission
readiness is certified.

All task edits are confined to `report/`. The repository already had
untracked work, including `report/`, at the start; it has been preserved.
The tracked Git diff remains empty. No commit, push or unrelated cleanup
was performed.

---

# Previous validation — 2026-12-18 (Semester 1 interim reframing)

- **PASS:** `python3 -S report/export_to_docx.py`; regenerated
  `../Interim_Report_Draft.docx` with an explicit INTERIM REPORT cover
  and a repeating SEMESTER 1 INTERIM REPORT footer.
- **PASS:** `PATH="$HOME/.local/bin:$PATH" bash report/build.sh` exited 0
  and generated `../main.pdf` (44 pages). TeX and BibTeX report zero
  errors, no unresolved citations/references and no overfull boxes.
  Nonfatal warnings remain: the existing four underfull prose lines,
  math-font shape/size substitutions and host font-path notices.
  Detailed compiler logs: `../main.log` and `../main.blg`.
- **PASS:** all **8/8** existing Word acceptance tests, including updated
  section titles and interim labels. The suite checks formatting,
  package integrity, all 24 benchmark rows and all 30 references;
  output: `interim-reframe-docx-tests.txt`.
- **PASS:** the abstract is **183 words** after conversion to readable
  text. It opens with the requested Semester 1 progress statement,
  retains the headline results and schedules independent urban
  validation and final estimator upgrades for Semester 2.
- **PASS:** before/after source comparison preserves every citation,
  the bibliography, all results tables, all figure sources and the whole
  of Section 4.3. Literature review, methodology/project management,
  contribution fields, formatting and document sequence are unchanged.
  Non-abstract TeX retains every pre-existing numerical token; the
  abstract omits only secondary details still present in the body.
  Evidence: `interim-reframe.diff` and `interim-reframe-preservation.txt`.

Section 5 now has exactly two subsections: Semester 1 milestone progress
and a numbered Semester 2 roadmap ending with the Final Report on
16 April 2027 and Oral Presentation on 19–21 April 2027. Edits are
confined to `report/`; experimental code and archives are untouched.

**NOT RUN / UNVERIFIED:** visual PDF layout inspection, Microsoft Word
rendering/pagination and alternative TeX engines. Existing identity and
contribution placeholders and the Word equation/graphic insertion blocks
still require completion before submission. This reframing preserves the
Appendix 1/2/3 structure and rubric material; it does not certify a finished
submission. Archived experimental verification below was not rerun for
this prose-only change.

---

# Previous validation — 2026-12-18 (completed Sections 4–5 and Word export)

The record below supersedes the earlier compilation blocker. All new source,
artifacts and verification logs for this task are inside `report/`.

- **PASS:** `python3 -S -m experiments.topic1_adaptive_lqlc` with
  `PYTHONDONTWRITEBYTECODE=1`: all 598 epochs, all six estimators under S0–S3.
  Full tables: `prototype-verification.txt`. All 24 rows are copied into
  Section 4 and checked in the generated Word tables. Runtime is machine
  dependent; this rerun took 9.492 s and no historical timing is asserted
  as the current result.
- **PASS:** archived recomputation, 486 metrics across 39 configurations;
  maximum dimensional delta `3.7252903e-09 m`. Full output:
  `archive-verification.txt`.
- **PASS:** the existing archive/prototype suite, **22/22 tests**.
  Command: `PYTHONDONTWRITEBYTECODE=1 python3 -S -m unittest -v
  verification/test_verify_runs.py experiments/test_topic1_adaptive_lqlc.py`.
  Output: `unit-tests.txt`.
- **PASS:** `python3 -S report/export_to_docx.py`, with zero third-party
  dependencies. Output: `../Interim_Report_Draft.docx`; export log:
  `docx-export.txt`.
- **PASS:** exporter acceptance suite, **8/8 tests**, using
  `PYTHONDONTWRITEBYTECODE=1 python3 -S -m unittest discover -s report
  -p 'test_export_to_docx.py' -v`. Output: `docx-tests.txt`. Checks cover
  ZIP integrity, XML parsing, relationship targets, emitted OOXML property
  ordering/uniqueness, PAGE field, font/size/spacing/margins, cover/blank
  structure, all 24 numerical benchmark rows, native tables, citations,
  APA reference styling/accents, cross-references and placeholder counts.
  No raw TeX commands remain in visible Word text.
- **PASS with warnings:** `PATH="$HOME/.local/bin:$PATH" bash report/build.sh`.
  Tectonic generates `../main.pdf` (43 pages), with BibTeX successful.
  Output: `tectonic-build.txt`; detailed log: `../main.log`.
  There are no overfull boxes, unresolved references/citations or fatal errors.
  Nonfatal warnings remain: OT1 math-font shape/size substitutions with
  TeX Gyre Termes, four underfull prose lines (Sections 1, 3 and 4), and
  host font-path reproducibility notices. This is not a zero-warning build.

**NOT RUN / UNVERIFIED:** opening or rendering in Microsoft Word, visual
pagination/layout inspection of either output, and alternative LaTeX engines.
XML/package acceptance checks do not establish visual layout in Word. The
Word review contains 13 native tables (cover plus 12 numbered tables), 39
section-numbered equation insertion blocks, four graphic insertion blocks
(Gantt and three PGFPlots figures), an editable algorithm and 30 references.
Word's native contents field can be updated after pagination. The graphic
and equation blocks are intentional; they must be replaced for a final
submission. Existing cover/contribution identity fields remain unfilled.

Sections 4–5 report both the requested positive findings and S3's negative
result. They explicitly distinguish archived run28 from prototype S0,
common-converged from all-output metrics, surveyed accuracy from scatter
and clean-WLS sensitivity, and observed leverage limitations from a proved
lower bound. No solver, experimental script or run archive was modified.

---

## Earlier validation record (superseded; retained for provenance)

# Validation record — 2026-12-18

## Passed

- `PYTHONDONTWRITEBYTECODE=1 python3 -S verification/verify_runs.py`
  from the project root: **486 metrics across 39 configurations match**
  the archived comparisons; maximum dimensional difference
  `3.7252903e-09 m`. Output: `archive-verification.txt`.
- `PYTHONDONTWRITEBYTECODE=1 python3 -S -m experiments.topic1_adaptive_lqlc`
  from the project root: completed all 598 epochs across S0--S3. The S0
  adaptive vertical scatter and S2 LS/adaptive RMSE values reproduce the
  three-decimal values used in the figures. Output:
  `prototype-verification.txt`. Runtime values are machine dependent and
  are not plotted.
- All 15 plotted metric values occur verbatim in `STATUS.md`, Section 3.
  Archive outputs also confirm the run14 pairwise common-converged
  selection. Figure 1 deliberately separates archived run28 from prototype
  S0: the fixed-scale prototype and archived run28 have slightly different
  results and are not interchangeable.
- Source checks: 13 TeX modules; all relative inputs exist; all figure/table
  references and six bibliography citations resolve; no duplicate labels;
  no source whitespace errors.
- `bash -n report/build.sh` and `make -C report -n`: passed.
- Git tracked diff is empty; new project files are confined to `report/`.

## Compilation blocked / unverified

Attempted from the project root:

```sh
XDG_CACHE_HOME=/home/shing/projects/fyp/report/.cache bash report/build.sh
```

Installed compiler: **Tectonic 0.17.0**. It exited before reading the LaTeX
document because its default bundle is not cached and this execution
sandbox cannot resolve the download host. The failed resource was:

```text
https://relay.fullyjustified.net/default_bundle_v33.tar.index.gz
```

A direct connectivity check returned
`curl: (6) Could not resolve host: relay.fullyjustified.net`.
No PDF was generated. **Tectonic compilation, font embedding, rendered
layout, and zero-error/warning status are UNVERIFIED.** Source checks are
not a substitute for compilation.

**pdfLaTeX, XeLaTeX, LuaLaTeX, and standalone BibTeX: NOT RUN** because
their executables are not installed locally. Actual Overleaf compilation
is also **NOT RUN**.

## Next verification

On a machine with network access for the first Tectonic bundle download:

```sh
bash report/build.sh
```

Then, on a standard TeX Live installation:

```sh
bash report/build.sh pdflatex
bash report/build.sh xelatex
```

Inspect `report/main.log` and `report/main.blg`, the font fallback, the
cover/blank/contents page sequence, tables, and three figure pages in
`report/main.pdf`. Keep the frontmatter and body in one Arabic page
sequence. These checks remain outstanding.
