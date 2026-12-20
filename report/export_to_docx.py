#!/usr/bin/env python3
"""Export this report's TeX subset to editable Word using only Python's stdlib.

Run: python3 -S report/export_to_docx.py [--output PATH]
No TeX compiler, template, pip package, or network access is used. The TeX
files remain authoritative. Display equations and TikZ figures become labelled
insertion blocks; equation identifiers are section-local in this review copy.
Unknown prose commands, citations and references fail loudly rather than being
silently deleted. This is a report-specific reader, not a general TeX engine.
"""
import argparse
from dataclasses import dataclass, field
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
ET.register_namespace('w', W)
ET.register_namespace('r', R)


def strip_comments(text):
    return re.sub(r'(?<!\\)%[^\n]*', '', text)


def group(text, pos, opening='{', closing='}'):
    """Read a balanced argument, respecting escaped braces and nested groups."""
    while pos < len(text) and text[pos].isspace():
        pos += 1
    if pos >= len(text) or text[pos] != opening:
        raise ValueError(f'Expected {opening!r} near {text[pos:pos+60]!r}')
    start, depth = pos + 1, 1
    pos += 1
    while pos < len(text):
        if text[pos] == '\\':
            pos += 2
            continue
        if text[pos] == opening:
            depth += 1
        elif text[pos] == closing:
            depth -= 1
            if depth == 0:
                return text[start:pos], pos + 1
        pos += 1
    raise ValueError('Unbalanced TeX argument')


def environment(text, pos):
    name, start = group(text, pos + len('\\begin'))
    tokens = re.compile(r'\\(begin|end)\{([^}]+)\}')
    stack = [name]
    for match in tokens.finditer(text, start):
        if match[1] == 'begin':
            stack.append(match[2])
        else:
            if not stack or stack.pop() != match[2]:
                raise ValueError('Mismatched TeX environments')
            if not stack:
                return name, text[start:match.start()], match.end()
    raise ValueError(f'Unclosed environment: {name}')


def command_arg(text, name):
    match = re.search(r'\\' + name + r'(?![A-Za-z])', text)
    if not match:
        return ''
    pos = match.end()
    if pos < len(text) and text[pos] == '[':
        _, pos = group(text, pos, '[', ']')
    return group(text, pos)[0]


def load_tex(path):
    text = strip_comments(path.read_text(encoding='utf-8'))
    def include(match):
        target = (ROOT / match[1]).with_suffix('.tex')
        if not target.is_relative_to(ROOT) or not target.exists():
            raise ValueError(f'Invalid report input: {target}')
        return load_tex(target)
    return re.sub(r'\\input\{([^}]+)\}', include, text)


def read_bib(path):
    text = strip_comments(path.read_text(encoding='utf-8'))
    entries = {}
    pos = 0
    while match := re.search(r'@(\w+)\s*\{', text[pos:]):
        kind = match[1].lower()
        start = pos + match.end() - 1
        body, pos = group(text, start)
        key, body = body.split(',', 1)
        entry = {'kind': kind}
        cursor = 0
        while item := re.search(r'(\w+)\s*=\s*', body[cursor:]):
            name = item[1].lower()
            cursor += item.end()
            if body[cursor] == '{':
                value, cursor = group(body, cursor)
            elif body[cursor] == '"':
                end = cursor + 1
                while end < len(body) and (body[end] != '"' or body[end-1] == '\\'):
                    end += 1
                value, cursor = body[cursor+1:end], end + 1
            else:
                end = body.find(',', cursor)
                if end < 0:
                    end = len(body)
                value, cursor = body[cursor:end].strip(), end
            entry[name] = value
        entries[key.strip()] = entry
    return entries


@dataclass
class Span:
    text: str
    bold: bool = False
    italic: bool = False


SYMBOLS = {
    'sigma': 'σ', 'tau': 'τ', 'theta': 'θ', 'psi': 'ψ', 'varrho': 'ρ',
    'rho': 'ρ', 'delta': 'δ', 'Delta': 'Δ', 'epsilon': 'ε', 'eta': 'η',
    'omega': 'ω', 'phi': 'φ', 'Phi': 'Φ', 'lambda': 'λ', 'alpha': 'α', 'beta': 'β',
    'gamma': 'γ', 'Gamma': 'Γ', 'pi': 'π', 'ell': 'ℓ', 'infty': '∞',
    'varepsilon': 'ε', 'textbackslash': '\\',
    'leq': '≤', 'geq': '≥', 'll': '≪', 'times': '×', 'pm': '±',
    'simeq': '≈', 'sim': '∼', 'rightarrow': '→', 'in': '∈', 'mid': '|',
    'circ': '°', 'ldots': '…', 'cdots': '…', 'partial': '∂',
    'trans': 'ᵀ', 'R': 'ℝ', 'LQLC': 'LQLC', 'VDOP': 'VDOP',
    'log': 'log', 'sin': 'sin', 'cos': 'cos', 'cosh': 'cosh', 'tanh': 'tanh',
    'sum': '∑',
    'to': '→', 'exp': 'exp', 'sign': 'sign', 'tr': 'tr',
    'max': 'max', 'min': 'min', 'argmin': 'argmin', 'diag': 'diag',
}
IGNORE = {'noindent', 'centering', 'selectfont', 'raggedright', 'arraybackslash',
          'vfill', 'doublespacing', 'FloatBarrier', 'displaystyle', 'left',
          'right', 'bigl', 'bigr', 'quad', 'qquad', 'toprule', 'midrule',
          'bottomrule', 'hline', 'nopagebreak', 'samepage'}
UNWRAP = {'texttt', 'mathrm', 'mathbf', 'mathsf', 'mathcal', 'boldsymbol',
          'vect', 'mat', 'operatorname', 'text', 'textrm'}
ACCENTS = {"'": '\u0301', '`': '\u0300', '"': '\u0308', '^': '\u0302',
           '~': '\u0303', '=': '\u0304'}


class Inline:
    def __init__(self, bib, refs):
        self.bib, self.refs = bib, refs
        self.cited = set()

    def names(self, key):
        entry = self.bib[key]
        return entry.get('author', entry.get('editor', '')).split(' and ')

    def citation(self, keys, narrative):
        parts = []
        for key in keys.split(','):
            key = key.strip()
            if key not in self.bib:
                raise ValueError(f'Unknown citation: {key}')
            self.cited.add(key)
            names = [self.plain(n.split(',')[0]) for n in self.names(key)]
            if len(names) > 2:
                author = names[0] + ' et al.'
            elif len(names) == 2:
                author = (' and ' if narrative else ' & ').join(names)
            else:
                author = names[0]
            year = self.bib[key]['year']
            parts.append(f'{author} ({year})' if narrative else f'{author}, {year}')
        return '; '.join(parts) if narrative else '(' + '; '.join(parts) + ')'

    def plain(self, text):
        return ''.join(s.text for s in self.parse(text)).strip()

    def parse(self, text, bold=False, italic=False):
        spans, pos = [], 0
        def add(value, b=None, i=None):
            b = bold if b is None else b
            i = italic if i is None else i
            if value:
                if spans and (spans[-1].bold, spans[-1].italic) == (b, i):
                    spans[-1].text += value
                else:
                    spans.append(Span(value, b, i))
        while pos < len(text):
            char = text[pos]
            if char == '{':
                content, pos = group(text, pos)
                spans.extend(self.parse(content, bold, italic))
                continue
            if char == '}':
                raise ValueError(f'Unexpected closing brace in {text!r}')
            if char == '$':
                end = text.find('$', pos + 1)
                if end < 0:
                    raise ValueError('Unclosed inline math')
                add(self.math(text[pos+1:end]))
                pos = end + 1
                continue
            if char != '\\':
                end = pos + 1
                while end < len(text) and text[end] not in '{}$\\':
                    end += 1
                chunk = re.sub(r'\s+', ' ', text[pos:end]).replace('~', ' ')
                chunk = chunk.replace('---', '—').replace('--', '–').replace('``', '“').replace("''", '”')
                add(chunk)
                pos = end
                continue
            match = re.match(r'\\([A-Za-z]+\*?|.)', text[pos:], re.S)
            if not match:
                raise ValueError('Trailing backslash')
            cmd = match[1]
            pos += match.end()
            if cmd in ('%', '&', '_', '$', '#', '{', '}'):
                add(cmd)
                continue
            if cmd in ACCENTS:
                if pos < len(text) and text[pos] == '{':
                    letter, pos = group(text, pos)
                else:
                    letter, pos = text[pos:pos+1], pos+1
                add(unicodedata.normalize('NFC', letter + ACCENTS[cmd]))
                continue
            if cmd in (',', ';', '!', ' ', '\\'):
                add(' ')
                continue
            if cmd in ('citep', 'citet'):
                notes = []
                while text[pos:pos+1] == '[':
                    note, pos = group(text, pos, '[', ']')
                    notes.append(self.plain(note))
                keys, pos = group(text, pos)
                value = self.citation(keys, cmd == 'citet')
                if notes:
                    value += ' [' + '; '.join(notes) + ']'
                add(value)
            elif cmd in ('ref', 'eqref'):
                key, pos = group(text, pos)
                if key not in self.refs:
                    raise ValueError(f'Unresolved reference: {key}')
                value = self.refs[key]
                add(f'({value})' if cmd == 'eqref' else value)
            elif cmd == 'label':
                _, pos = group(text, pos)
            elif cmd in ('textbf', 'emph', 'textit'):
                content, pos = group(text, pos)
                spans.extend(self.parse(content, bold or cmd == 'textbf', italic or cmd != 'textbf'))
            elif cmd in UNWRAP:
                content, pos = self.atom(text, pos)
                spans.extend(self.parse(content, bold, italic))
            elif cmd in ('url', 'path'):
                content, pos = group(text, pos)
                add(content.replace('\\_', '_').replace('\\&', '&'))
            elif cmd == 'footnote':
                content, pos = group(text, pos)
                add(' [Source note: ')
                spans.extend(self.parse(content, bold, italic))
                add(']')
            elif cmd in ('norm', 'abs', 'sqrt', 'widehat', 'widetilde', 'overline'):
                content, pos = self.atom(text, pos)
                value = self.plain(content)
                add({'norm': f'‖{value}‖', 'abs': f'|{value}|', 'sqrt': f'√({value})',
                     'widehat': f'{value}̂', 'widetilde': f'{value}̃', 'overline': f'{value}̄'}[cmd])
            elif cmd == 'frac':
                top, pos = self.atom(text, pos)
                bottom, pos = self.atom(text, pos)
                add(f'({self.plain(top)})/({self.plain(bottom)})')
            elif cmd in SYMBOLS:
                add(SYMBOLS[cmd])
            elif cmd in ('par', 'newline', 'tabularnewline'):
                add('\n')
            elif cmd == 'underline':
                content, pos = group(text, pos)
                add('________________' if '\\hspace' in content else self.plain(content))
            elif cmd in ('vspace', 'vspace*', 'hspace', 'hspace*', 'thispagestyle'):
                _, pos = group(text, pos)
            elif cmd in ('setlength', 'fontsize'):
                _, pos = group(text, pos)
                _, pos = group(text, pos)
            elif cmd == 'bfseries':
                bold = True
            elif cmd in IGNORE:
                add(' ' if cmd in ('quad', 'qquad') else '')
            else:
                raise ValueError(f'Unsupported prose command: \\{cmd} in {text[:100]!r}')
            if cmd.isalpha() and cmd not in ('par', 'newline'):
                # TeX consumes whitespace following a control word, unless an
                # argument already ended it (braced prose needs its space).
                if cmd in SYMBOLS or cmd in IGNORE or cmd == 'bfseries':
                    while pos < len(text) and text[pos].isspace():
                        pos += 1
        return spans

    @staticmethod
    def atom(text, pos):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if text[pos:pos+1] == '{':
            return group(text, pos)
        match = re.match(r'\\[A-Za-z]+|.', text[pos:])
        if not match:
            raise ValueError('Missing math argument')
        return match[0], pos + match.end()

    def math(self, source):
        text = self.plain(source)
        # Braces have already been removed; keep scripts readable without TeX.
        text = re.sub(r'\^°', '°', text)
        text = re.sub(r'\^([+-]?\d+)', lambda m: m[1].translate(
            str.maketrans('0123456789+-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻')), text)
        text = re.sub(r'\b(sin|cos|log|tanh|cosh)(?=[A-Za-zα-ωΑ-Ω])', r'\1 ', text)
        text = re.sub(r'\s*([=<>≤≥≈∼∈])\s*', r' \1 ', text)
        text = re.sub(r'(?<=\w)\s+([,;)])', r'\1', text)
        return text.strip()


@dataclass
class Block:
    kind: str
    text: str = ''
    number: str = ''
    rows: list = field(default_factory=list)
    level: int = 0
    heading: str = ''
    header: bool = True


EQUATION_LABELS = {
    'pseudorange': 'Pseudorange observation model',
    'wls': 'Weighted least-squares state update',
    'prior': 'Elevation and measurement-noise priors',
    'bias': 'Propagation of range bias into the estimated state',
    'mobjective': 'M-estimator objective and score',
    'irls': 'Iteratively reweighted least-squares update',
    'redescending': 'Cauchy and Tukey redescending weights',
    'igg': 'IGG-III equivalent weights',
    'dcs': 'Dynamic covariance scaling',
    'logistic': 'Logistic error density and negative log likelihood',
    'lqlc-score': 'LQLC loss and bounded score',
    'lqlc-weight': 'LQLC weights and curvature',
    'huber': 'Huber loss and score',
    'huber-derivative': 'Huber weights and score derivative',
    'limits': 'Small-residual and tail limits of LQLC',
    'weighted-lqlc': 'Prior-weighted LQLC information weights',
    'mad': 'Median absolute deviation scale estimate',
    'joint-mle': 'Joint position and logistic-scale likelihood',
    'leverage': 'Whitened projection matrix and observation leverage',
    'weighted-dop': 'Weighted vertical-information diagnostic',
    'geometry-loss': 'Vertical-information cost of attenuating a range',
    'guard': 'Relative weighted VDOP acceptance rule',
    'state': 'GPS–Galileo position and two-clock state',
    'range': 'Corrected pseudorange and geometric range',
    'sagnac': 'Sagnac Earth-rotation correction',
    'jacobian': 'Linearized residual and range-design row',
    'loss': 'Standardized LQLC loss and score',
    'weight': 'LQLC IRLS weight and zero-residual limit',
    'curvature': 'Positive LQLC score derivative',
    'gate': 'WLS residual-consistency gate',
    'vdop': 'Clock-coupled vertical-information matrix',
    'planned-scale': 'Planned continuous MAD and IQR scale estimates',
    'scatter': 'Horizontal and vertical own-mean scatter',
    'sensitivity': 'RMSE relative to same-epoch clean WLS',
}


class Reader:
    """Read structural report constructs before resolving inline references."""
    def __init__(self):
        self.refs = {}
        self.sections = [0, 0, 0]
        self.appendices = False
        self.equation = 0
        self.figures = 0
        self.tables = 0
        self.context = ''
        self.last_number = ''
        self.blocks = []

    def begin_appendices(self):
        self.appendices = True
        self.sections = [0, 0, 0]

    def section_number(self, level=0):
        first = chr(ord('A') + self.sections[0] - 1) if self.appendices else str(self.sections[0])
        return '.'.join([first] + [str(n) for n in self.sections[1:level+1]])

    def labels(self, text, number):
        for key in re.findall(r'\\label\{([^}]+)\}', text):
            if key in self.refs:
                raise ValueError(f'Duplicate label: {key}')
            self.refs[key] = number

    def flush(self, pending):
        text = ''.join(pending).strip()
        for para in re.split(r'\n\s*\n', text):
            if para.strip():
                self.blocks.append(Block('paragraph', para.strip()))
        pending.clear()

    def equation_blocks(self, name, content):
        keys = re.findall(r'\\label\{([^}]+)\}', content)
        # Align rows with distinct labels have distinct insertion blocks.
        # Unlabelled displays still receive review identifiers.
        for key in keys or [None]:
            self.equation += 1
            number = f'{self.section_number()}.{self.equation}'
            if key:
                if key in self.refs:
                    raise ValueError(f'Duplicate equation: {key}')
                self.refs[key] = number
                label = key.split(':', 1)[-1]
                label = re.sub(r'^(lit|method|app)-', '', label)
                label = EQUATION_LABELS.get(label, label.replace('-', ' '))
            else:
                label = self.context + ' (unnumbered LaTeX display)'
            self.blocks.append(Block('equation', label, number))

    def table(self, content, caption='', number=''):
        match = re.search(r'\\begin\{(tabularx|tabular)\}', content)
        if not match:
            raise ValueError('Table has no supported tabular environment')
        name, inner, _ = environment(content, match.start())
        pos = 0
        if name == 'tabularx':
            _, pos = group(inner, pos)  # width
        _, pos = group(inner, pos)  # column specification
        body = re.sub(r'\\(?:toprule|midrule|bottomrule|hline)\b', '', inner[pos:])
        # Split on row/cell delimiters only outside braced content/math.
        rows, row, cell, depth, math = [], [], [], 0, False
        cursor = 0
        def finish_cell():
            row.append(''.join(cell).strip())
            cell.clear()
        def finish_row():
            finish_cell()
            if any(row):
                rows.append(list(row))
            row.clear()
        while cursor < len(body):
            char = body[cursor]
            if depth == 0 and not math:
                delimiter = re.match(r'\\\\(?:\[[^]]*\])?|\\tabularnewline\b', body[cursor:])
                if delimiter:
                    finish_row()
                    cursor += delimiter.end()
                    continue
                if char == '&':
                    finish_cell()
                    cursor += 1
                    continue
            if char == '\\':
                token = re.match(r'\\(?:[A-Za-z]+|.)', body[cursor:], re.S)
                cell.append(token[0])
                cursor += token.end()
                continue
            if char == '$':
                math = not math
            elif not math and char == '{':
                depth += 1
            elif not math and char == '}':
                depth -= 1
            cell.append(char)
            cursor += 1
        finish_row()
        if not rows or len({len(row) for row in rows}) != 1:
            raise ValueError(f'Inconsistent table rows: {rows}')
        if caption:
            self.blocks.append(Block('caption', caption, number, heading='Table'))
        self.blocks.append(Block('table', rows=rows, header=bool(caption)))

    def read(self, text):
        pending, pos = [], 0
        while pos < len(text):
            if text.startswith('\\begin{', pos):
                self.flush(pending)
                name, content, pos = environment(text, pos)
                if name in ('equation', 'equation*', 'align', 'align*', 'gather', 'gather*'):
                    self.equation_blocks(name, content)
                elif name == 'figure':
                    self.figures += 1
                    number = str(self.figures)
                    caption = command_arg(content, 'caption')
                    self.labels(content, number)
                    if '\\begin{tikzpicture}' in content:
                        self.blocks.append(Block('figure', caption, number))
                    else:
                        # The algorithm figure contains editable prose steps.
                        match = re.search(r'\\begin\{minipage\}', content)
                        if not match:
                            raise ValueError('Unsupported non-TikZ figure')
                        _, inside, _ = environment(content, match.start())
                        _, start = group(inside, 0)
                        self.read(inside[start:])
                        self.blocks.append(Block('caption', caption, number, heading='Figure'))
                elif name == 'table':
                    self.tables += 1
                    number = str(self.tables)
                    self.labels(content, number)
                    self.table(content, command_arg(content, 'caption'), number)
                elif name in ('tabularx', 'tabular'):
                    self.table('\\begin{' + name + '}' + content + '\\end{' + name + '}')
                elif name in ('enumerate', 'itemize'):
                    items = re.split(r'\\item\b\s*', content)[1:]
                    for count, item in enumerate(items, 1):
                        prefix = f'{count}. ' if name == 'enumerate' else '• '
                        self.blocks.append(Block('list', prefix + item.strip()))
                elif name in ('center', 'minipage'):
                    if name == 'minipage':
                        _, start = group(content, 0)
                        content = content[start:]
                    self.read(content)
                else:
                    raise ValueError(f'Unsupported block environment: {name}')
                continue
            if text.startswith('\\[', pos):
                self.flush(pending)
                end = text.find('\\]', pos+2)
                if end < 0:
                    raise ValueError('Unclosed display math')
                self.equation_blocks('display', text[pos+2:end])
                pos = end + 2
                continue
            heading = re.match(r'\\(section|subsection|subsubsection)\*?(?![A-Za-z])', text[pos:])
            if heading:
                self.flush(pending)
                title, pos = group(text, pos + heading.end())
                level = ('section', 'subsection', 'subsubsection').index(heading[1])
                self.sections[level] += 1
                for index in range(level + 1, 3):
                    self.sections[index] = 0
                if level == 0:
                    self.equation = 0
                number = self.section_number(level)
                self.last_number, self.context = number, title
                display_number = f'Appendix {number}:' if self.appendices and level == 0 else number
                self.blocks.append(Block('heading', title, display_number, level=level+1))
                continue
            if text.startswith('\\label', pos):
                key, pos = group(text, pos+len('\\label'))
                self.labels('\\label{' + key + '}', self.last_number)
                continue
            if text[pos] == '{':
                content, pos = group(text, pos)
                pending.append('{' + content + '}')
                continue
            if text[pos] == '\\':
                token = re.match(r'\\(?:[A-Za-z]+\*?|.)', text[pos:], re.S)
                pending.append(token[0])
                pos += token.end()
                continue
            pending.append(text[pos])
            pos += 1
        self.flush(pending)


def wtag(name):
    return '{' + W + '}' + name


def element(parent, name, **attrs):
    return ET.SubElement(parent, wtag(name), {wtag(k): str(v) for k, v in attrs.items()})


def xml_bytes(root):
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


class Word:
    def __init__(self, inline):
        self.inline = inline
        self.root = ET.Element(wtag('document'))
        self.body = element(self.root, 'body')

    @staticmethod
    def run(paragraph, span):
        run = element(paragraph, 'r')
        if span.bold or span.italic:
            props = element(run, 'rPr')
            if span.bold:
                element(props, 'b')
            if span.italic:
                element(props, 'i')
        chunks = span.text.split('\n')
        for i, chunk in enumerate(chunks):
            if i:
                element(run, 'br')
            node = element(run, 't')
            node.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
            node.text = chunk

    def paragraph(self, text='', style='Normal', parent=None, spans=None, center=False):
        p = element(parent if parent is not None else self.body, 'p')
        props = element(p, 'pPr')
        element(props, 'pStyle', val=style)
        if center:
            element(props, 'jc', val='center')
        spans = [Span(s.text, s.bold, s.italic) for s in
                 (spans if spans is not None else self.inline.parse(text))]
        while spans and not spans[0].text.strip():
            spans.pop(0)
        while spans and not spans[-1].text.strip():
            spans.pop()
        if spans:
            spans[0].text = spans[0].text.lstrip()
            spans[-1].text = spans[-1].text.rstrip()
        for span in spans:
            self.run(p, span)
        return p

    def page_break(self):
        p = element(self.body, 'p')
        element(element(p, 'pPr'), 'spacing', before=0, after=0, line=20, lineRule='exact')
        element(element(p, 'r'), 'br', type='page')

    def table(self, block):
        table = element(self.body, 'tbl')
        props = element(table, 'tblPr')
        element(props, 'tblW', w=9638, type='dxa')
        borders = element(props, 'tblBorders')
        for edge in ('top', 'bottom', 'left', 'right', 'insideH', 'insideV'):
            element(borders, edge, val='single', sz=4, color='B8B8B8')
        element(props, 'tblLayout', type='fixed')
        margins = element(props, 'tblCellMar')
        for edge in ('top', 'bottom', 'left', 'right'):
            element(margins, edge, w=65, type='dxa')
        count = len(block.rows[0])
        # Text-heavy prose columns share space; numerical results reserve a
        # wider estimator column to avoid letter-by-letter line wrapping.
        numeric = all(bool(re.fullmatch(r'[-+\d.,%\s]+', self.inline.plain(c)))
                      for row in block.rows[1:] for c in row[1:] if c.strip())
        if numeric and count > 2:
            widths = [2700] + [(9638-2700)//(count-1)] * (count-1)
        else:
            widths = [9638//count] * count
        widths[-1] += 9638 - sum(widths)
        grid = element(table, 'tblGrid')
        for width in widths:
            element(grid, 'gridCol', w=width)
        for i, cells in enumerate(block.rows):
            row = element(table, 'tr')
            rp = element(row, 'trPr')
            element(rp, 'cantSplit')
            if i == 0 and block.header:
                element(rp, 'tblHeader')
            for cell, width in zip(cells, widths):
                tc = element(row, 'tc')
                cp = element(tc, 'tcPr')
                element(cp, 'tcW', w=width, type='dxa')
                if i == 0 and block.header:
                    element(cp, 'shd', val='clear', fill='EAEAEA')
                element(cp, 'vAlign', val='top')
                spans = self.inline.parse(cell)
                if i == 0 and block.header:
                    spans = [Span(s.text, True, s.italic) for s in spans]
                self.paragraph(style='TableText', parent=tc, spans=spans)
        self.paragraph(style='TableGap')

    def render(self, blocks, cover=False):
        for block in blocks:
            if block.kind == 'table':
                self.table(block)
            elif block.kind == 'heading':
                self.paragraph(f'{block.number} {block.text}', 'Heading' + str(block.level))
            elif block.kind in ('equation', 'figure'):
                label = block.kind.title()
                value = self.inline.plain(block.text)
                self.paragraph(style='Placeholder', spans=[Span(
                    f'[{label} {block.number} — insert from LaTeX: {value}]')])
            elif block.kind == 'caption':
                self.paragraph(f'{block.heading} {block.number}. {block.text}', 'Caption')
            else:
                spans = self.inline.parse(block.text)
                # Cover \par commands are explicit paragraph boundaries.
                if cover:
                    lines, current = [], []
                    for span in spans:
                        for i, part in enumerate(span.text.split('\n')):
                            if i:
                                lines.append(current)
                                current = []
                            current.append(Span(part, span.bold, span.italic))
                    lines.append(current)
                    for line in lines:
                        if ''.join(s.text for s in line).strip():
                            self.paragraph(style='Cover', spans=line, center=True)
                elif any(s.text.strip() for s in spans):
                    self.paragraph(style='ListText' if block.kind == 'list' else 'Normal', spans=spans)

    def finish(self):
        section = element(self.body, 'sectPr')
        ET.SubElement(section, wtag('footerReference'), {
            wtag('type'): 'default', '{' + R + '}id': 'rIdFooter'})
        element(section, 'pgSz', w=11906, h=16838)
        element(section, 'pgMar', top=1417, right=1134, bottom=1417,
                left=1134, header=708, footer=708, gutter=0)
        element(section, 'pgNumType', fmt='decimal', start=1)
        return xml_bytes(self.root)


def styles_xml():
    root = ET.Element(wtag('styles'))
    defaults = element(root, 'docDefaults')
    run = element(element(defaults, 'rPrDefault'), 'rPr')
    element(run, 'rFonts', ascii='Times New Roman', hAnsi='Times New Roman',
            eastAsia='Times New Roman', cs='Times New Roman')
    element(run, 'sz', val=20)
    element(run, 'szCs', val=20)
    element(run, 'lang', val='en-GB')
    props = element(element(defaults, 'pPrDefault'), 'pPr')
    element(props, 'spacing', line=480, lineRule='auto', after=100)
    definitions = [
        ('Normal', 'Normal', 20, False),
        ('Heading1', 'heading 1', 24, True),
        ('Heading2', 'heading 2', 20, True),
        ('Heading3', 'heading 3', 20, True),
        ('ContentsTitle', 'Contents title', 24, True),
        ('Cover', 'Cover', 20, False),
        ('Caption', 'Caption', 20, False),
        ('Placeholder', 'Insertion placeholder', 20, False),
        ('Reference', 'APA reference', 20, False),
        ('TableText', 'Table text', 20, False),
        ('TableGap', 'Table gap', 20, False),
        ('ListText', 'List text', 20, False),
        ('TOC1', 'toc 1', 20, False),
    ]
    for sid, name, size, bold in definitions:
        style = element(root, 'style', type='paragraph', styleId=sid)
        if sid == 'Normal':
            style.set(wtag('default'), '1')
        element(style, 'name', val=name)
        if sid != 'Normal':
            element(style, 'basedOn', val='Normal')
        element(style, 'next', val='Normal')
        element(style, 'qFormat')
        pp = element(style, 'pPr')
        if sid.startswith('Heading') or sid == 'ContentsTitle':
            element(pp, 'keepNext')
            element(pp, 'keepLines')
        if sid == 'Caption':
            element(pp, 'keepNext')
        if sid == 'Placeholder':
            element(pp, 'keepLines')
            border = element(pp, 'pBdr')
            for edge in ('top', 'left', 'bottom', 'right'):
                element(border, edge, val='single', sz=4, space=6, color='B8B8B8')
            element(pp, 'shd', val='clear', fill='F2F2F2')
        if sid == 'TableGap':
            element(pp, 'spacing', line=20, lineRule='exact', after=0)
        elif sid == 'TableText':
            element(pp, 'spacing', line=480, lineRule='auto', before=0, after=0)
        else:
            element(pp, 'spacing', line=480, lineRule='auto',
                    before=200 if sid.startswith('Heading') or sid == 'ContentsTitle' else 0,
                    after=60 if sid == 'Cover' else 100)
        if sid == 'Reference':
            element(pp, 'ind', left=720, hanging=720)
        if sid == 'Placeholder':
            element(pp, 'ind', left=120, right=120)
        if sid == 'ListText':
            element(pp, 'ind', left=360, hanging=360)
        if sid.startswith('Heading'):
            element(pp, 'outlineLvl', val=int(sid[-1])-1)
        rp = element(style, 'rPr')
        element(rp, 'rFonts', ascii='Times New Roman', hAnsi='Times New Roman',
                eastAsia='Times New Roman', cs='Times New Roman')
        if bold:
            element(rp, 'b')
        element(rp, 'sz', val=size)
        element(rp, 'szCs', val=size)
    return xml_bytes(root)


def footer_xml():
    root = ET.Element(wtag('ftr'))
    p = element(root, 'p')
    pp = element(p, 'pPr')
    element(pp, 'spacing', line=480, lineRule='auto')
    element(pp, 'jc', val='center')
    element(element(p, 'r'), 't').text = 'SEMESTER 1 INTERIM REPORT — '
    element(element(p, 'r'), 'fldChar', fldCharType='begin')
    instruction = element(element(p, 'r'), 'instrText')
    instruction.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    instruction.text = ' PAGE '
    element(element(p, 'r'), 'fldChar', fldCharType='separate')
    element(element(p, 'r'), 't').text = '1'
    element(element(p, 'r'), 'fldChar', fldCharType='end')
    return xml_bytes(root)


def relationships(items):
    root = ET.Element('Relationships', xmlns=PKG)
    for rid, kind, target in items:
        ET.SubElement(root, 'Relationship', Id=rid, Type=R + '/' + kind, Target=target)
    return xml_bytes(root)


def sentence_case(title):
    """APA sentence case, preserving BibTeX protection and existing acronyms."""
    protected = []
    def protect(match):
        protected.append(match[1])
        return f'ZZPROTECTED{len(protected)-1}ZZ'
    title = re.sub(r'\{([^{}]+)\}', protect, title)
    words = re.split(r'(\s+)', title)
    capitalize = True
    for index, word in enumerate(words):
        if not word.strip():
            continue
        if not word.isupper() or 'ZZPROTECTED' in word:
            words[index] = ''.join(p if re.fullmatch(r'ZZPROTECTED\d+ZZ', p) else p.lower()
                                   for p in re.split(r'(ZZPROTECTED\d+ZZ)', word))
            if capitalize:
                words[index] = words[index][:1].upper() + words[index][1:]
        capitalize = word.endswith(':')
    title = ''.join(words)
    for i, value in enumerate(protected):
        title = title.replace(f'ZZPROTECTED{i}ZZ', value)
    return title


def apa_reference(key, inline):
    entry = inline.bib[key]
    names = []
    for name in inline.names(key):
        surname, sep, given = name.partition(',')
        surname, given = inline.plain(surname), inline.plain(given)
        if sep:
            initials = []
            for token in given.split():
                initials.append('-'.join(p[0] + '.' for p in token.split('-') if p))
            names.append(surname + ', ' + ' '.join(initials))
        else:
            names.append(surname)
    author = (', '.join(names[:-1]) + ', & ' + names[-1]) if len(names) > 1 else names[0]
    if 'author' not in entry:
        author += ' (Eds.).'
    spans = [Span(f'{author} ({entry["year"]}). ')]
    title = inline.plain(sentence_case(entry['title']))
    if entry['kind'] == 'book':
        spans.append(Span(title, italic=True))
        if 'edition' in entry:
            ed = inline.plain(entry['edition']).lower()
            ed = {'second': '2nd', 'third': '3rd', 'revised second': 'Rev. 2nd'}.get(ed, ed)
            spans.append(Span(f' ({ed} ed.)'))
        spans.append(Span('. ' + inline.plain(entry['publisher']) + '.'))
    elif entry['kind'] == 'article':
        spans.append(Span(title.rstrip('.') + (' ' if title.endswith(('?', '!')) else '. ')))
        spans.append(Span(inline.plain(entry['journal']), italic=True))
        if 'volume' in entry:
            spans.extend([Span(', '), Span(entry['volume'], italic=True)])
        if 'number' in entry:
            spans.append(Span('(' + entry['number'] + ')'))
        article = re.match(r'Article\s+(\S+)', entry.get('note', ''))
        pages = entry.get('pages', '').replace('--', '–')
        if article:
            spans.append(Span(', Article ' + article[1].rstrip('.')))
        elif pages:
            spans.append(Span(', ' + pages))
        spans.append(Span('.'))
    else:
        spans.append(Span(title.rstrip('.') + '. In '))
        spans.append(Span(inline.plain(entry['booktitle']), italic=True))
        if 'pages' in entry:
            spans.append(Span(' (pp. ' + entry['pages'].replace('--', '–') + ')'))
        spans.append(Span('.'))
        if 'publisher' in entry:
            spans.append(Span(' ' + inline.plain(entry['publisher']) + '.'))
    link = 'https://doi.org/' + entry['doi'] if 'doi' in entry else entry.get('url', '')
    if link:
        spans.append(Span(' ' + link))
    return spans


def add_contents(word, section_blocks, appendix_blocks):
    word.paragraph('Contents', 'ContentsTitle')
    # Word can rebuild the native TOC after pagination; a useful text-first
    # result is cached without fabricating page numbers on this machine.
    p = word.paragraph(style='TOC1')
    element(element(p, 'r'), 'fldChar', fldCharType='begin', dirty='true')
    instruction = element(element(p, 'r'), 'instrText')
    instruction.text = ' TOC \\o "1-1" \\h \\z \\u '
    element(element(p, 'r'), 'fldChar', fldCharType='separate')
    word.run(p, Span('Abstract'))
    for blocks in section_blocks:
        heading = next(b for b in blocks if b.kind == 'heading' and b.level == 1)
        word.paragraph(f'{heading.number} {heading.text}', 'TOC1')
    word.paragraph('References', 'TOC1')
    for blocks in appendix_blocks:
        heading = next(b for b in blocks if b.kind == 'heading' and b.level == 1)
        word.paragraph(f'{heading.number} {heading.text}', 'TOC1')
    p = word.paragraph(style='TOC1')
    element(element(p, 'r'), 'fldChar', fldCharType='end')


def read_report():
    """Follow main.tex's input order, including its appendix boundary."""
    reader = Reader()
    chunks, appendices = [], []
    source = strip_comments((ROOT / 'main.tex').read_text(encoding='utf-8'))
    for directive in re.finditer(r'\\input\{([^}]+)\}|\\appendix\b', source):
        if directive[0] == '\\appendix':
            reader.begin_appendices()
            continue
        target = directive[1]
        if target == 'preamble':
            continue
        path = (ROOT / target).with_suffix('.tex').resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f'Invalid report input: {path}')
        start = len(reader.blocks)
        reader.read(load_tex(path))
        (appendices if reader.appendices else chunks).append(reader.blocks[start:])
    return reader, chunks, appendices


def export(output):
    reader, chunks, appendices = read_report()
    inline = Inline(read_bib(ROOT / 'references.bib'), reader.refs)
    word = Word(inline)
    word.render(chunks[0], cover=True)
    word.page_break()
    word.page_break()  # Page 2 intentionally has no body content.
    add_contents(word, chunks[2:], appendices)
    word.page_break()
    word.paragraph('Abstract', 'Heading1')
    word.render(chunks[1])
    for blocks in chunks[2:]:
        word.page_break()
        word.render(blocks)
    # Resolve appendix citations before constructing the shared bibliography,
    # while placing the rendered appendices after References in the document.
    appendix_word = Word(inline)
    for blocks in appendices:
        appendix_word.page_break()
        appendix_word.render(blocks)
    word.page_break()
    word.paragraph('References', 'Heading1')
    cited = sorted(inline.cited, key=lambda k: (
        inline.plain(inline.bib[k].get('author', inline.bib[k].get('editor', ''))).casefold(),
        inline.bib[k]['year'], inline.bib[k]['title']))
    for key in cited:
        word.paragraph(style='Reference', spans=apa_reference(key, inline))
    word.body.extend(list(appendix_word.body))
    document = word.finish()
    all_text = ''.join(t.text or '' for t in ET.fromstring(document).iter(wtag('t')))
    if re.search(r'\\[A-Za-z]+|\\[{}]', all_text):
        raise ValueError('LaTeX residue detected in generated Word text')
    types = ET.Element('Types', xmlns=CT)
    for ext, content_type in (
        ('rels', 'application/vnd.openxmlformats-package.relationships+xml'),
        ('xml', 'application/xml')):
        ET.SubElement(types, 'Default', Extension=ext, ContentType=content_type)
    for part, kind in (('document', 'document.main'), ('styles', 'styles'),
                       ('footer1', 'footer'), ('settings', 'settings')):
        ET.SubElement(types, 'Override', PartName=f'/word/{part}.xml',
                      ContentType=f'application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml')
    settings = ET.Element(wtag('settings'))
    element(settings, 'updateFields', val='true')
    files = {
        '[Content_Types].xml': xml_bytes(types),
        '_rels/.rels': relationships([('rIdDocument', 'officeDocument', 'word/document.xml')]),
        'word/document.xml': document,
        'word/styles.xml': styles_xml(),
        'word/footer1.xml': footer_xml(),
        'word/settings.xml': xml_bytes(settings),
        'word/_rels/document.xml.rels': relationships([
            ('rIdStyles', 'styles', 'styles.xml'),
            ('rIdFooter', 'footer', 'footer1.xml'),
            ('rIdSettings', 'settings', 'settings.xml')]),
    }
    # Validate every generated part before replacing the review artifact.
    for data in files.values():
        ET.fromstring(data)
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    print(f'Wrote {output} ({len(cited)} references, {reader.tables} numbered tables, '
          f'{reader.figures} figures; native cover table also included).')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'Interim_Report_Draft.docx')
    args = parser.parse_args()
    export(args.output)


if __name__ == '__main__':
    main()
