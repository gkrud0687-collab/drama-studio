"""대본 양식 (08 대본양식) — 6종 기본 양식 + 사용자 양식, 검증, 작품 안 저장, 양식 파일 가져오기·내보내기, DOCX·TXT 조판.

* 기본 양식은 **자체 예시**다. 공모전·방송사·제작사 공식 규격이라고 주장하지 않는다 (08).
* 출력 양식을 바꿔도 원고는 바뀌지 않는다. 양식은 출력할 때만 쓰인다.
* 양식 파일(.dstemplate)은 JSON 글자 파일이며 허용 항목·범위만 받아들인다 (경로·실행 코드·외부 주소 없음).
"""
import dialogue_types
import copy, json, re
from io import BytesIO
from core import uid

TEMPLATE_TYPES = ('일반 방송 드라마', '숏드라마', '웹드라마', '단막극', '영화 시나리오', '사용자 정의')
PAPERS = {'A4': (210, 297), 'B5': (182, 257), 'Letter': (215.9, 279.4)}
BLOCK_KINDS = ('dialogue', 'action', 'parenthetical', 'transition', 'other')
KIND_NAMES = {'dialogue': '대사', 'action': '지문', 'parenthetical': '괄호 지문', 'transition': '장면 전환', 'other': '특수'}
SPEAKER_LAYOUTS = {'column': '왼쪽 화자 + 대사 들여쓰기', 'above_left': '화자 위 줄(왼쪽)', 'above_center': '화자 위 줄(가운데)'}
PAGE_NUMBERS = {'none': '없음', 'bottom_center': '아래 가운데', 'bottom_right': '아래 오른쪽', 'top_right': '위 오른쪽'}
ALIGNS = ('left', 'center', 'right')
WRAPS = {'word': '어절 단위 (기본)', 'anywhere': '글자 단위'}
MAX_FILE = 64 * 1024
SCHEMA = '''
CREATE TABLE IF NOT EXISTS script_template(id TEXT PRIMARY KEY,data TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS template_setting(key TEXT PRIMARY KEY,value TEXT NOT NULL);
'''

# (항목, 종류, 최소, 최대) — 숫자 범위는 출력이 깨지지 않을 정도의 넉넉한 제한
NUM = {'margin_top': (0, 60), 'margin_bottom': (0, 60), 'margin_left': (0, 60), 'margin_right': (0, 60),
       'font_pt': (6, 36), 'line_spacing': (80, 300), 'stretch': (50, 200), 'letter_spacing': (-3.0, 10.0),
       'speaker_width': (10, 80), 'scene_gap': (0, 3)}
STYLE_NUM = {'indent': (0, 120)}


def _style(bold=False, italic=False, indent=0, align='left'):
    return {'bold': bold, 'italic': italic, 'indent': indent, 'align': align}


def _base(name, kind):
    return {'name': name, 'type': kind, 'builtin': True, 'paper': 'A4', 'landscape': False,
            'margin_top': 20, 'margin_bottom': 20, 'margin_left': 20, 'margin_right': 20,
            'font': 'Malgun Gothic', 'font_pt': 11, 'line_spacing': 150, 'stretch': 100, 'letter_spacing': 0.0,
            'speaker_layout': 'column', 'speaker_width': 25, 'speaker_bold': True, 'wrap': 'word',
            'heading_format': 'S#{n}. {heading}', 'heading_bold': True, 'scene_gap': 1, 'scene_page_break': False,
            'episode_title': True, 'episode_page_break': True, 'page_number': 'bottom_center', 'header': '', 'footer': '',
            'styles': {'dialogue': _style(), 'action': _style(), 'parenthetical': _style(indent=25), 'transition': _style(align='right'),
                       'other': _style(italic=True)}}


def builtin_templates():
    """08 기본 후보: A4, 여백 20mm, 맑은 고딕 11pt, 줄 간격 150%, 장평 100%, 자간 0, 왼쪽 화자·대사 들여쓰기, 'S#1. 장소 / 내부 / 밤'."""
    out = {}
    for i, t in enumerate(TEMPLATE_TYPES, 1):
        d = _base(f'{t} 기본 (자체 예시)', t)
        if t == '영화 시나리오': d.update(speaker_layout='above_center', heading_format='S#{n}. {heading}')
        if t == '숏드라마': d.update(scene_gap=0, episode_page_break=False)
        if t == '웹드라마': d.update(episode_page_break=True)
        out[f'builtin:{i}'] = d
    return out


def validate(d):
    """양식 하나를 검증해 정리된 복사본을 돌려준다. 모르는 항목은 거부한다."""
    if not isinstance(d, dict): raise ValueError('template must be an object')
    base = _base('', '사용자 정의'); allowed = set(base) - {'builtin'}
    extra = set(d) - allowed - {'builtin', 'format', 'version'}
    if extra: raise ValueError(f'unknown fields: {sorted(extra)[:5]}')
    out = copy.deepcopy(base); out['builtin'] = False
    for k in allowed:
        if k not in d: continue
        v = d[k]
        if k in NUM:
            lo, hi = NUM[k]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi: raise ValueError(f'{k} out of range')
            out[k] = float(v) if k == 'letter_spacing' else int(v) if float(v).is_integer() else float(v)
        elif k in ('landscape', 'speaker_bold', 'heading_bold', 'scene_page_break', 'episode_title', 'episode_page_break'):
            if not isinstance(v, bool): raise ValueError(f'{k} must be true/false')
            out[k] = v
        elif k == 'paper':
            if v not in PAPERS: raise ValueError('paper')
            out[k] = v
        elif k == 'speaker_layout':
            if v not in SPEAKER_LAYOUTS: raise ValueError('speaker_layout')
            out[k] = v
        elif k == 'page_number':
            if v not in PAGE_NUMBERS: raise ValueError('page_number')
            out[k] = v
        elif k == 'wrap':
            if v not in WRAPS: raise ValueError('wrap')
            out[k] = v
        elif k == 'type':
            if v not in TEMPLATE_TYPES: raise ValueError('type')
            out[k] = v
        elif k in ('name', 'font', 'header', 'footer', 'heading_format'):
            lim = {'name': 80, 'font': 64, 'header': 120, 'footer': 120, 'heading_format': 80}[k]
            if not isinstance(v, str) or len(v) > lim or any(ord(c) < 32 for c in v): raise ValueError(k)
            if k == 'name' and not v.strip(): raise ValueError('name')
            if k == 'heading_format' and set(re.findall(r'\{(\w*)\}', v)) - {'n', 'heading'}: raise ValueError('heading_format fields')
            if k == 'heading_format' and re.search(r'\{[^}]*[^\w}][^}]*\}|\{\}', v): raise ValueError('heading_format fields')
            out[k] = v
        elif k == 'styles':
            if not isinstance(v, dict) or set(v) - set(BLOCK_KINDS): raise ValueError('styles')
            for kind, st in v.items():
                if not isinstance(st, dict) or set(st) - {'bold', 'italic', 'indent', 'align'}: raise ValueError('style fields')
                s = out['styles'][kind]
                for sk, sv in st.items():
                    if sk in ('bold', 'italic'):
                        if not isinstance(sv, bool): raise ValueError('style bool')
                    elif sk == 'indent':
                        if isinstance(sv, bool) or not isinstance(sv, (int, float)) or not 0 <= sv <= 120: raise ValueError('indent')
                    elif sv not in ALIGNS: raise ValueError('align')
                    s[sk] = sv
    paper_w = PAPERS[out['paper']][1 if out['landscape'] else 0]
    if out['margin_left'] + out['margin_right'] >= paper_w - 40: raise ValueError('margins too wide')
    return out


def heading_text(t, n, heading):
    """씬 제목 구성. 원고의 씬 제목에 이미 'S#숫자'가 있으면 번호를 다시 붙이지 않는다."""
    h = heading.strip()
    if re.match(r'^\s*S\s*#\s*\d+', h, re.I): return h
    return t['heading_format'].replace('{n}', str(n)).replace('{heading}', h)


def parenthesize(body):
    b = body.strip()
    return b if b.startswith('(') and b.endswith(')') else f'({b})'


class TemplatesMixin:
    def _templates_schema(self):
        self.db.executescript(SCHEMA)

    def templates(self):
        out = builtin_templates()
        for id, data in self.db.execute('SELECT id,data FROM script_template WHERE deleted=0 ORDER BY rowid'):
            out[id] = dict(json.loads(data), builtin=False)
        return out

    def template(self, id):
        t = self.templates().get(id)
        if not t: raise ValueError('missing template')
        return copy.deepcopy(t)

    def save_template(self, data, id=None):
        """새 사용자 양식 저장(id 없음) 또는 사용자 양식 수정. 기본 양식은 고칠 수 없고 복제해서 쓴다."""
        d = validate(data); d.pop('builtin', None)
        if id:
            if id.startswith('builtin:'): raise PermissionError('builtin template is read-only')
            if not self.db.execute('SELECT 1 FROM script_template WHERE id=? AND deleted=0', (id,)).fetchone(): raise ValueError('missing template')
            self.db.execute('UPDATE script_template SET data=? WHERE id=?', (json.dumps(d, ensure_ascii=False), id)); return id
        id = uid(); self.db.execute('INSERT INTO script_template VALUES(?,?,0)', (id, json.dumps(d, ensure_ascii=False))); return id

    def duplicate_template(self, id, name=None):
        d = self.template(id); d['name'] = (name or d['name'].replace(' (자체 예시)', '') + ' 복사본')[:80]
        return self.save_template(d)

    def trash_template(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        if id.startswith('builtin:'): raise PermissionError('builtin template')
        self.db.execute('UPDATE script_template SET deleted=1 WHERE id=?', (id,))
        if self.current_template_id() == id: self.set_current_template(None)

    def current_template_id(self):
        r = self.db.execute("SELECT value FROM template_setting WHERE key='current'").fetchone()
        if r and r[0] in self.templates(): return r[0]
        kind = self.info().get('type') or '사용자 정의'
        return f'builtin:{TEMPLATE_TYPES.index(kind) + 1}' if kind in TEMPLATE_TYPES else 'builtin:6'

    def set_current_template(self, id):
        if id is None: self.db.execute("DELETE FROM template_setting WHERE key='current'"); return
        if id not in self.templates(): raise ValueError('missing template')
        self.db.execute("INSERT INTO template_setting VALUES('current',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (id,))

    # -------------------------------------------------------- 양식 파일 (로컬 파일만, 사용자가 고른 경로)
    def export_template_bytes(self, id):
        d = self.template(id); d.pop('builtin', None); d['format'] = 'drama-studio-template'; d['version'] = 1
        return json.dumps(d, ensure_ascii=False, indent=1).encode('utf-8')

    def import_template_bytes(self, raw):
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_FILE: raise ValueError('template file too large')
        try: d = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError): raise ValueError('not a template file')
        if not isinstance(d, dict) or d.get('format') != 'drama-studio-template' or d.get('version') != 1: raise ValueError('not a template file')
        return self.save_template({k: v for k, v in d.items() if k not in ('format', 'version')})

    # -------------------------------------------------------- 출력 범위
    def output_sections(self, episodes=None, scenes=None):
        """[(episode, [(scene_id, n, heading)])] — 휴지통 제외. episodes/scenes 를 주면 그 범위만 (09: 전체·회차·선택 회차·선택 씬)."""
        out = []
        for e in self.episodes():
            if episodes is not None and e['id'] not in episodes: continue
            sc = [(s['id'], i, s['heading']) for i, s in enumerate(self.scenes(e['id']), 1) if scenes is None or s['id'] in scenes]
            if sc: out.append((e, sc))
        return out

    def script_items(self, t, episodes=None, scenes=None):
        """출력용 단락 목록. 원고·비밀 자료·메모는 바꾸지 않고 포함하지 않는다 (원고 본문만)."""
        items = []
        for ei, (e, sc) in enumerate(self.output_sections(episodes, scenes)):
            if t['episode_title']: items.append(('episode', e['title'], '', ei > 0 and t['episode_page_break']))
            elif ei > 0 and t['episode_page_break']: items.append(('pagebreak', '', '', False))
            for si, (sid, n, h) in enumerate(sc):
                items.append(('heading', heading_text(t, n, h), '', si > 0 and t['scene_page_break']))
                for _id, kind, _sp, label, body, st in self.blocks(sid):
                    if kind == 'dialogue': label += dialogue_types.mark(st)      # 작가가 지정한 대사 유형만 (원고 글자는 그대로)
                    items.append((kind if kind in BLOCK_KINDS else 'other', body, label, False))
                for _ in range(int(t['scene_gap'])): items.append(('gap', '', '', False))
        return items

    def text_with_template(self, t, episodes=None, scenes=None):
        """TXT: UTF-8 글자만. 서식 대신 줄 구성만 양식을 따른다."""
        lines = []
        for kind, body, label, brk in self.script_items(t, episodes, scenes):
            if kind == 'pagebreak' or (brk and lines): lines.append('\f')
            if kind == 'episode': lines += [f'[ {body} ]', '']
            elif kind == 'heading': lines.append(body)
            elif kind == 'gap': lines.append('')
            elif kind == 'dialogue':
                if t['speaker_layout'] == 'column': lines.append(f'{label}\t{body}')
                else: lines += [label, body]
            elif kind == 'parenthetical': lines.append(parenthesize(body))
            else: lines.append(body)
        return '\n'.join(lines).replace('\f\n', '\f') + '\n'

    def docx_with_template(self, t, episodes=None, scenes=None):
        """DOCX: 일반 편집 가능한 문서 (한글 2010 호환은 보장하지 않음, 09)."""
        from docx import Document
        from docx.shared import Mm, Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        d = Document(); cp = d.core_properties; cp.author = ''; cp.last_modified_by = ''; cp.comments = ''; cp.title = ''
        sec = d.sections[0]; pw, ph = PAPERS[t['paper']]
        if t['landscape']: pw, ph = ph, pw
        sec.page_width, sec.page_height = Mm(pw), Mm(ph)
        sec.top_margin, sec.bottom_margin, sec.left_margin, sec.right_margin = (Mm(t['margin_top']), Mm(t['margin_bottom']), Mm(t['margin_left']), Mm(t['margin_right']))
        st = d.styles['Normal']; st.font.name = t['font']; st.font.size = Pt(t['font_pt'])
        st.element.rPr.rFonts.set(qn('w:eastAsia'), t['font'])
        st.paragraph_format.line_spacing = t['line_spacing'] / 100; st.paragraph_format.space_after = Pt(0); st.paragraph_format.space_before = Pt(0)
        rpr = st.element.get_or_add_rPr()
        if t['stretch'] != 100:
            w = OxmlElement('w:w'); w.set(qn('w:val'), str(int(t['stretch']))); rpr.append(w)
        if t['letter_spacing']:
            sp = OxmlElement('w:spacing'); sp.set(qn('w:val'), str(int(round(t['letter_spacing'] * 20)))); rpr.append(sp)
        al = {'left': WD_ALIGN_PARAGRAPH.LEFT, 'center': WD_ALIGN_PARAGRAPH.CENTER, 'right': WD_ALIGN_PARAGRAPH.RIGHT}

        def field_page(par):
            r = par.add_run()
            for tag, text in (('begin', None), (None, 'PAGE'), ('end', None)):
                if tag: e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), tag)
                else: e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = text
                r._r.append(e)
        if t['header'] or t['page_number'] == 'top_right':
            p = sec.header.paragraphs[0]; p.text = t['header']
            if t['page_number'] == 'top_right': p.alignment = WD_ALIGN_PARAGRAPH.RIGHT; p.add_run('   '); field_page(p)
        if t['footer'] or t['page_number'] in ('bottom_center', 'bottom_right'):
            p = sec.footer.paragraphs[0]; p.text = t['footer']
            if t['page_number'] in ('bottom_center', 'bottom_right'):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if t['page_number'] == 'bottom_center' else WD_ALIGN_PARAGRAPH.RIGHT
                if t['footer']: p.add_run('   ')
                field_page(p)
        first = True
        for kind, body, label, brk in self.script_items(t, episodes, scenes):
            if kind == 'pagebreak':
                if not first: d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
                continue
            p = d.add_paragraph(); pf = p.paragraph_format
            if brk and not first: pf.page_break_before = True
            first = False
            if kind == 'episode':
                r = p.add_run(body); r.bold = True; p.alignment = WD_ALIGN_PARAGRAPH.CENTER; continue
            if kind == 'heading':
                r = p.add_run(body); r.bold = t['heading_bold']; pf.keep_with_next = True; continue
            if kind == 'gap': continue
            s = t['styles'][kind]
            if kind == 'dialogue' and t['speaker_layout'] == 'column':
                ind = Mm(t['speaker_width'] + s['indent']); pf.left_indent = ind; pf.first_line_indent = -ind; pf.tab_stops.add_tab_stop(ind)
                r = p.add_run(label); r.bold = t['speaker_bold']; p.add_run('\t')
            elif kind == 'dialogue':
                pf.keep_with_next = True; r = p.add_run(label); r.bold = t['speaker_bold']
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if t['speaker_layout'] == 'above_center' else WD_ALIGN_PARAGRAPH.LEFT
                p = d.add_paragraph(); pf = p.paragraph_format; pf.left_indent = Mm(s['indent'])
            else:
                pf.left_indent = Mm(s['indent']); p.alignment = al[s['align']]
            r = p.add_run(parenthesize(body) if kind == 'parenthetical' else body); r.bold = s['bold']; r.italic = s['italic']
        out = BytesIO(); d.save(out); return out.getvalue()
