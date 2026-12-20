# PolyU AAE4002/AAE4012 Interim Report

The submission PDF is `AE46_Interim_Report.pdf`, copied from `main.pdf`.
The report has six sections, three native PGFPlots result figures and
Appendices A/B. The cover contains the three students' names and SIDs,
project code AE46 and supervisor Prof. Li-Ta Hsu. The cover and PDF metadata
use the published Least Quasi-Log-Cosh (LQLC) name.

Final checks dated 20 December 2026 are recorded in
[`verification/README.md`](verification/README.md).

Build from any working directory:

```sh
bash /home/shing/projects/fyp/report/build.sh
```

Or, from `report/`, run `make`, `tectonic main.tex`, or
`bash build.sh pdflatex` / `bash build.sh xelatex`. Output is `report/main.pdf`.
Tectonic runs its bundled BibTeX automatically; the standard-engine build
script runs LaTeX, BibTeX, LaTeX, LaTeX. No biber, shell escape, external
figure conversion, Python, or experiment execution is needed to build.
The first Tectonic build may download TeX packages and font files.
For the actual checks and remaining visual-review limits, see
[`verification/README.md`](verification/README.md).

For Overleaf, upload the contents of `report/`, select `main.tex` as the main
document, and choose pdfLaTeX or XeLaTeX. All inputs are relative to this
directory. `make clean` removes auxiliary files and retains the PDF.

## Layout and editing

- `main.tex`: cover, intentional blank, contents, figures, tables, abstract,
  six numbered sections, references, and Appendices A/B, in that order.
- `preamble.tex`: A4, 10 pt body, double spacing, 12 pt bold first-level
  headings, 10 pt bold second/third-level headings, 2 cm left/right and
  2.5 cm top/bottom margins. Captions explicitly retain double spacing.
- `macros.tex`: vector, matrix, transpose, norm, absolute value, real-number,
  argmin, diagonal, VDOP, and LQLC notation.
- `sections/`: six sections. Section 3 contains methodology; Section 5
  contains the schedule, difficulties, progress review, Semester 2 roadmap,
  individual contributions, budget and risks. Section 6 is the one-page
  interim synthesis. Appendix A contains mathematical derivations;
  Appendix B contains code architecture and reproduction commands.
- `figures/`: native TikZ/PGFPlots, included by Section 4.
- `references.bib`: classic BibTeX with `natbib` and `apalike` author--year
  style. This is the requested APA-compatible starting style, not an exact
  APA 7 implementation. Plain `apalike` does not print `doi`/`url` fields;
  the literature review identifies its additional preprints in a source note.

## Editable Word review copy

```sh
python3 -S report/export_to_docx.py
PYTHONDONTWRITEBYTECODE=1 python3 -S -m unittest discover -s report -p 'test_export_to_docx.py' -v
```

Run these commands from the project root. The exporter also works from any
directory using its absolute path. It writes `Interim_Report_Draft.docx`
beside the script; `--output PATH` selects another destination. It uses only
Python's standard library, with no pip installs, network or TeX dependency.

The Word copy reads the cover, abstract, all six sections, both appendices, included figure
captions and bibliography directly from the TeX sources. It includes a cover,
intentional blank body page, native contents field, abstract, Sections 1–6
and an alphabetical APA reference list with hanging indents and italics,
followed by Appendices A/B. Input order follows `main.tex`, including the
appendix boundary; appendix cross-references use letters (A, A.1, B.2).
Body text and native tables use Times New Roman 10 pt, double spacing;
headings use 12/10/10 pt bold. A4 margins are 2 cm left/right and 2.5 cm
top/bottom. The footer contains a consecutive PAGE field. Word can update
the contents field after pagination; the cached review contents does not
invent page numbers. All physical pages are counted, including the cover
and blank; the Word footer is visible on those pages as well.

Display equations are shaded, bordered insertion blocks. Their Word review
identifiers use section-local numbering (for example, Equation 3.1 or A.1), and
equation cross-references follow that numbering. The PDF retains its original
LaTeX equation numbering. Inline notation is readable Unicode/plain text.
The three PGFPlots figures and Gantt chart are captioned insertion blocks;
the algorithm procedure remains editable text. These placeholders make this
a **text-first review draft**, rather than a final typeset submission.
The preprint source footnote is preserved as an inline source note.
Source formatting commands become Word runs or readable text; unknown
prose commands, missing citations and unresolved references stop the export.
This parser supports this report's TeX subset, not arbitrary LaTeX.

Microsoft Word rendering and pagination have **NOT RUN** in this environment.
Cover identities, contributions and the group repository URL are populated.
The Word review copy still uses equation and graphic insertion blocks;
the submission PDF contains the typeset equations and figures. The `.tex` files remain authoritative;
regeneration replaces the Word draft, so preserve any Word-only edits separately.

Arabic page counting starts at the cover (page 1), includes the intentional
blank (page 2), and never restarts. Printed numbers are suppressed on those
two pages; the contents begins on page 3. Standard `article` uses numbered
sections rather than chapters, matching Appendix 1.

Under XeTeX/LuaTeX, the font selection prefers Times New Roman if installed,
then explicitly named TeX Gyre Termes OTF files from the TeX distribution,
then `newtxtext`. pdfTeX uses `newtxtext`; all engines use `newtxmath`.
The Times-compatible fallback is deliberate because Microsoft fonts are
not available on every Tectonic/Overleaf host.

## Evidence and source limits

Formatting was checked against the repository's
`2026-27 Capstone Project Guidelines (for students)/Appendix 1_Capstone Project Report Format.docx`;
individual contributions are required by Appendix 2. The blank-page
sentence corrects the sample's typographical error. The cover title is
consistent with the full project title in the PDF metadata, using
Least Quasi-Log-Cosh (LQLC) throughout.

Plotted values agree at the reported precision with independent archive
recomputation and the stored S0–S3 benchmark. Current archive-check output is
in `verification/final-archive-verification.txt`; the full benchmark tables
and historical runtime measurements are in `verification/prototype-verification.txt`.
No raw data are invented, interpolated, or silently pooled:

| Figure / panel | Selection and reference | Plotted values (m) |
| --- | --- | --- |
| 1a: archived run28 | 598 outputs, scatter about own mean | LS V 3.169; fixed LQLC V 6.939 |
| 1b: prototype S0 | 598 outputs, scatter about own mean | adaptive V 2.773 |
| 2: prototype S2 | 598 outputs, RMSE versus same-epoch clean WLS | LS H/V 20.102/46.905; adaptive H/V 9.194/18.616 |
| 3a: run12, full corrections | 6,693 outputs, surveyed reference | LS H/V 5.878/15.330; LQLC H/V 4.289/11.003 |
| 3b: run14, mask 10 degrees | 3,846 pairwise common-converged of 3,861; scatter | LS H 26.953; LQLC H 2.363 |
| 3c: run20, prior-weighted LQLC | all 3,861 outputs; scatter | H/V 1.571/3.547 |

Horizontal scatter is horizontal RMS about the mean; vertical scatter is
population standard deviation. S0/run28 and TST have no surveyed ground
truth. S2 measures injection sensitivity rather than surveyed accuracy.
Captions preserve convergence rates and distinguish filtered run14 from
all-output selections, which include nonconverged fixes.

Bibliographic metadata was checked on 2026-12-18 against the
[GNSS textbook publisher](https://www.gpstextbook.com/),
[Huber article DOI](https://doi.org/10.1214/aoms/1177703732),
[Wiley book](https://doi.org/10.1002/9780470434697),
[ION proceedings](https://www.ion.org/publications/abstract.cfm?articleID=17211),
and the two arXiv records
[2603.16420](https://arxiv.org/abs/2603.16420) and
[2603.19640](https://arxiv.org/abs/2603.19640).
The GNSS textbook entry cites the publisher's **2011 revised second edition**.
The arXiv manuscripts are labelled as preprints; the published proceedings
version has its own bibliography entry.
Both the cover and body use the source terminology *Least Quasi-Log-Cosh*.
The LQLC proceedings entry cites the published ION 2026 Pacific PNT paper;
the two related arXiv manuscripts are identified separately in the review.

The six-section organization follows the requested AAE13-inspired layout.
The AAE13 exemplar itself is not present in the repository; this revision
uses the requested organization and the local Appendix 1/2/3 documents.
Appendix 1 illustrates five sections; Appendix 2 explicitly allows the
format to vary with the project and advises discussion with the supervisor.
The added management section preserves the stated typography, margins,
page sequence and rubric coverage. No assessment grade is guaranteed.
