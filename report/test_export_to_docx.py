"""Report-export acceptance checks. Run with python3 -S -m unittest discover -s report."""
import contextlib
import io
from pathlib import Path
import posixpath
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from export_to_docx import ROOT, W, Inline, export, read_bib, read_report, wtag

NS = {'w': W}


def paragraph_text(node):
    return ''.join(t.text or '' for t in node.iter(wtag('t')))


class ExportAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT)
        cls.path = Path(cls.temp.name) / 'review.docx'
        with contextlib.redirect_stdout(io.StringIO()):
            export(cls.path)
        with ZipFile(cls.path) as archive:
            assert archive.testzip() is None
            cls.parts = {name: ET.fromstring(archive.read(name)) for name in archive.namelist()}
        cls.document = cls.parts['word/document.xml']
        cls.paragraphs = [paragraph_text(p) for p in cls.document.findall('.//w:p', NS)]
        cls.text = '\n'.join(cls.paragraphs)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_package_relationships_and_page_field(self):
        required = {'[Content_Types].xml', '_rels/.rels', 'word/document.xml',
                    'word/styles.xml', 'word/footer1.xml', 'word/_rels/document.xml.rels'}
        self.assertTrue(required <= self.parts.keys())
        for path in ('_rels/.rels', 'word/_rels/document.xml.rels'):
            folder = '' if path == '_rels/.rels' else 'word'
            for rel in self.parts[path]:
                self.assertIn(posixpath.normpath(posixpath.join(folder, rel.get('Target'))), self.parts)
        footer = self.parts['word/footer1.xml']
        self.assertIn('SEMESTER 1 INTERIM REPORT', paragraph_text(footer))
        self.assertEqual(footer.find('.//w:instrText', NS).text.strip(), 'PAGE')
        self.assertEqual([n.get(wtag('fldCharType')) for n in footer.findall('.//w:fldChar', NS)],
                         ['begin', 'separate', 'end'])
        self.assertEqual(self.document.find('.//w:pgNumType', NS).get(wtag('start')), '1')

    def test_appendix_styles_and_margins(self):
        styles = self.parts['word/styles.xml']
        for sid, size, bold in [('Normal', '20', False), ('Heading1', '24', True),
                                ('Heading2', '20', True), ('Heading3', '20', True)]:
            style = styles.find(f'w:style[@w:styleId="{sid}"]', NS)
            self.assertEqual(style.find('w:rPr/w:sz', NS).get(wtag('val')), size)
            self.assertEqual(style.find('w:rPr/w:rFonts', NS).get(wtag('ascii')), 'Times New Roman')
            self.assertEqual(style.find('w:pPr/w:spacing', NS).get(wtag('line')), '480')
            self.assertEqual(style.find('w:pPr/w:spacing', NS).get(wtag('lineRule')), 'auto')
            self.assertEqual(style.find('w:rPr/w:b', NS) is not None, bold)
        margins = self.document.find('w:body/w:sectPr/w:pgMar', NS)
        for edge, value in [('left', '1134'), ('right', '1134'), ('top', '1417'), ('bottom', '1417')]:
            self.assertEqual(margins.get(wtag(edge)), value)
        self.assertIsNotNone(styles.find('w:style[@w:styleId="Placeholder"]/w:pPr/w:shd', NS))
        self.assertIsNotNone(styles.find('w:style[@w:styleId="Placeholder"]/w:pPr/w:pBdr', NS))
        reference = styles.find('w:style[@w:styleId="Reference"]/w:pPr/w:ind', NS)
        self.assertEqual(reference.get(wtag('hanging')), '720')

    def test_ooxml_property_order_and_uniqueness(self):
        # Validate the subset of ordered OOXML properties emitted by this
        # exporter, catching well-formed XML that would still require repair.
        orders = {
            'pPr': 'pStyle keepNext keepLines pageBreakBefore pBdr shd spacing ind jc outlineLvl',
            'rPr': 'rStyle rFonts b i sz szCs lang',
            'tblPr': 'tblW tblBorders tblLayout tblCellMar',
            'tcPr': 'tcW shd vAlign',
            'sectPr': 'footerReference pgSz pgMar pgNumType',
        }
        for root in self.parts.values():
            for name, sequence in orders.items():
                order = {wtag(n): i for i, n in enumerate(sequence.split())}
                for props in root.iter(wtag(name)):
                    tags = [child.tag for child in props]
                    self.assertEqual(len(tags), len(set(tags)), (name, tags))
                    self.assertEqual([order[t] for t in tags], sorted(order[t] for t in tags), (name, tags))

    def test_cover_blank_page_and_section_order(self):
        body = list(self.document.find('w:body', NS))
        breaks = [i for i, n in enumerate(body) if n.find('.//w:br[@w:type="page"]', NS) is not None]
        self.assertEqual(breaks[1], breaks[0] + 1, 'Blank page must have no body content')
        self.assertIn('Project Code: AE46', self.text)
        self.assertIn('Shing Yan Nok (23084845D)', self.text)
        self.assertIn('Cheung Tseng Chi (23077945D)', self.text)
        self.assertIn('Tse Chun Sing (23022065D)', self.text)
        self.assertIn('Academic Supervisor:', self.text)
        self.assertIn('Prof. Li-Ta Hsu', self.text)
        self.assertIn('Geometry-Guarded Adaptive Least Quasi-Log-Cosh (LQLC)', self.text)
        self.assertNotIn('Log-Quadratic-Log-Cosh', self.text)
        self.assertIn('21 December 2026', self.text)
        self.assertIn('Capstone Project INTERIM REPORT', self.text)
        headings = [paragraph_text(p) for p in self.document.findall('w:body/w:p', NS)
                    if p.find('w:pPr/w:pStyle[@w:val="Heading1"]', NS) is not None]
        self.assertEqual(headings, ['Abstract', '1 Introduction', '2 Literature Review',
            '3 Methodology', '4 Preliminary Results and Discussion',
            '5 Project Management', '6 Interim Summary', 'References',
            'Appendix A: Detailed Mathematical Derivations',
            'Appendix B: Reproducible Codebase and Verification Suite'])

    def test_management_methodology_and_appendix_structure(self):
        reader, chunks, appendices = read_report()
        self.assertEqual(len(chunks), 8)  # Cover, abstract and six body sections.
        self.assertEqual(len(appendices), 2)
        method = [b for b in chunks[4] if b.kind == 'heading']
        self.assertEqual([b.number for b in method], ['3', '3.1', '3.2', '3.3', '3.4'])
        management = [b for b in chunks[6] if b.kind == 'heading']
        self.assertEqual([b.number for b in management],
                         ['5', '5.1', '5.2', '5.3', '5.4', '5.5', '5.6', '5.7'])
        self.assertEqual([b.text for b in management[1:]], [
            'Work Breakdown Structure, Milestones, and Schedule',
            'Project Difficulties Encountered and Engineering Solutions',
            'Current Work Review', 'Further Work Plan for Semester 2',
            'Individual Student Contributions', 'Budget and Resource Plan',
            'Risk Analysis and Mitigation Matrix'])
        self.assertEqual(reader.refs['app:leverage'], 'A.3')
        self.assertEqual(reader.refs['app:commands'], 'B.2')
        inline = Inline(read_bib(ROOT / 'references.bib'), reader.refs)
        self.assertEqual(inline.plain(r'Appendix~\ref{app:leverage}'), 'Appendix A.3')
        self.assertRegex(reader.refs['eq:app-leverage-vdop'], r'^A\.\d+$')
        for phrase in ['486/486', '39 configurations', '22/22',
                       'report/build.sh', 'verification/verify_runs.py',
                       'experiments/topic1_adaptive_lqlc.py',
                       'https://github.com/SHINGYANNOK/AE46',
                       'retained separately and are available upon request']:
            self.assertIn(phrase, self.text)
        for phrase in ['Before handover', 'STATUS.md', 'Student names to be completed',
                       'export_to_docx', 'Topic 1', 'editable Word draft',
                       'DOCX exporter', 'insertion placeholders',
                       "Word's contents field", 'authoritative typeset report']:
            self.assertNotIn(phrase, self.text)
        contents = [paragraph_text(p) for p in self.document.findall('w:body/w:p', NS)
                    if p.find('w:pPr/w:pStyle[@w:val="TOC1"]', NS) is not None]
        self.assertLess(contents.index('6 Interim Summary'), contents.index('References'))
        self.assertLess(contents.index('References'), contents.index(
            'Appendix A: Detailed Mathematical Derivations'))
        self.assertLess(contents.index('Appendix A: Detailed Mathematical Derivations'), contents.index(
            'Appendix B: Reproducible Codebase and Verification Suite'))

    def test_reproduction_commands_preserve_spaces_and_shell_syntax(self):
        commands = [
            'python3 -S verification/verify_runs.py',
            'PYTHONDONTWRITEBYTECODE=1 python3 -S -m unittest -v '
            'verification/test_verify_runs.py experiments/test_topic1_adaptive_lqlc.py',
            'PYTHONDONTWRITEBYTECODE=1 python3 -S -m experiments.topic1_adaptive_lqlc',
            'PATH="$HOME/.local/bin:$PATH" bash report/build.sh',
        ]
        commands_text = re.sub(r'\s*\\\s+', ' ', self.text)
        for command in commands:
            self.assertIn(command, commands_text)

    def test_all_24_benchmark_rows_against_experiment_output(self):
        tables = self.document.findall('.//w:tbl', NS)
        self.assertEqual(len(tables), 15)  # 14 captioned tables plus cover (budget table removed).
        result_tables = [t for t in tables if paragraph_text(t.find('w:tr/w:tc', NS)) == 'Estimator']
        self.assertEqual(len(result_tables), 4)
        raw = (ROOT / 'verification/prototype-verification.txt').read_text()
        rows = [line.split('|')[1:-1] for line in raw.splitlines()
                if line.startswith('| ') and not line.startswith('| Estimator')]
        self.assertEqual(len(rows), 24)
        names = {'LS': 'LS', 'WLS': 'WLS', 'LQLC_s0.3': 'Fixed LQLC 0.3',
                 'LQLC_s1.0': 'Fixed LQLC 1.0', 'Huber_W': 'Weighted Huber',
                 'Adaptive_GG_LQLC': 'Adaptive GG LQLC'}
        for scenario, table in enumerate(result_tables):
            docrows = table.findall('w:tr', NS)
            self.assertEqual(len(docrows), 7)
            self.assertIsNotNone(docrows[0].find('w:trPr/w:tblHeader', NS))
            for source, row in zip(rows[scenario*6:scenario*6+6], docrows[1:]):
                source = [x.strip() for x in source]
                expected = [names[source[0]]] + source[1:6]
                actual = [paragraph_text(tc) for tc in row.findall('w:tc', NS)]
                self.assertEqual(actual, expected)

    def test_equation_figure_placeholders_and_no_tex_residue(self):
        equations = [p for p in self.paragraphs if p.startswith('[Equation ')]
        figures = [p for p in self.paragraphs if p.startswith('[Figure ')]
        self.assertEqual(len(equations), 62)  # Includes the detailed Appendix A derivations.
        self.assertEqual(len(figures), 4)  # Gantt plus three PGFPlots figures.
        self.assertTrue(any('Equation 3.1 — insert from LaTeX: GPS–Galileo' in p for p in equations))
        self.assertTrue(any(p.startswith('[Equation A.1 —') for p in equations))
        self.assertTrue(any('leverage vdop' in p for p in equations))
        self.assertTrue(any('Indicative schedule' in p for p in figures))
        self.assertIn('5. If no candidate passes', self.text)  # Editable algorithm retained.
        self.assertNotRegex(self.text, r'\\[A-Za-z]+|\\[{}]|\[To draft:')
        self.assertNotIn('eq:method', self.text)
        self.assertIn('|y_i|/(σ_i√(1-h_ii))', self.text)
        self.assertIn('3.73×10⁻⁹ m', self.text)

    def test_citations_references_and_accents(self):
        self.assertIn('(Misra & Enge, 2011; Groves, 2013)', self.text)
        self.assertIn('Misra and Enge (2011); Kaplan and Hegarty (2017)', self.text)
        self.assertIn('Bellés, A.', self.text)
        self.assertIn('Vilà-Valls, J.', self.text)
        self.assertIn('Läbe, T.', self.text)
        self.assertIn('Article navi.602.', self.text)
        self.assertIn('Article navi.660.', self.text)
        self.assertNotIn('tool?.', self.text)
        references = [p for p in self.document.findall('w:body/w:p', NS)
                      if p.find('w:pPr/w:pStyle[@w:val="Reference"]', NS) is not None]
        self.assertEqual(len(references), 30)
        self.assertTrue(all(p.find('w:r/w:rPr/w:i', NS) is not None for p in references))
        self.assertTrue(paragraph_text(references[0]).startswith('Agamennoni'))
        self.assertTrue(paragraph_text(references[-1]).startswith('Yang'))

    def test_inline_conversion_and_fail_closed(self):
        inline = Inline(read_bib(ROOT / 'references.bib'), {'sec:test': '3.2'})
        self.assertEqual(inline.plain(r'$s=0.3$~m; $\VDOP_{ratio}\leq1.15$; $\psi(r)$'),
                         's = 0.3 m; VDOP_ratio ≤ 1.15; ψ(r)')
        spans = inline.parse(r'\textbf{bold} and \emph{italic}')
        self.assertTrue(spans[0].bold)
        self.assertTrue(spans[-1].italic)
        self.assertEqual(inline.plain(r'Section~\ref{sec:test}'), 'Section 3.2')
        with self.assertRaisesRegex(ValueError, 'Unsupported prose command'):
            inline.plain(r'\mystery{lost content}')
        with self.assertRaisesRegex(ValueError, 'Unknown citation'):
            inline.plain(r'\citep{missing}')
        with self.assertRaisesRegex(ValueError, 'Unresolved reference'):
            inline.plain(r'\ref{missing}')


if __name__ == '__main__':
    unittest.main()
