"""2-8/09 일반 문서 가져오기(TXT·DOCX): 작가가 직접 고른 파일 한 개의 글자만 읽어 지금 작품 뒤에 새 회차·씬으로 붙인다.

* 원본 파일은 읽기만 한다(수정·이동·복사·실행 없음). 같은 폴더의 다른 파일도 보지 않는다.
* 구분은 작가가 고른 단순 글자 규칙(줄 머리 'S#', '1회', '이름:' 등)으로만 한다. 문맥 추론·AI·자동 교정 없음.
* 화자 이름이 등장인물 이름과 정확히 같고 한 명뿐일 때만 연결한다. 나머지는 '미등록 화자'로 두고 자동 등록하지 않는다.
* HWP·HWPX·PDF 등은 지원하지 않는다(명확히 안내).
"""
import re, zipfile
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024          # 원본 파일
MAX_UNZIPPED = 200 * 1024 * 1024      # DOCX 압축 해제 총량 (압축 폭탄 방지)
MAX_LINES = 60000
MAX_SCENES = 3000
MAX_EPISODES = 300
SUPPORTED = ('.txt', '.docx')
UNSUPPORTED = {'.hwp': 'HWP', '.hwpx': 'HWPX', '.pdf': 'PDF', '.doc': '옛 Word(DOC)', '.rtf': 'RTF', '.odt': 'ODT'}

SCENE_RULES = {
    'sharp': ('S# 또는 #으로 시작', re.compile(r'^\s*(S\s*#|＃|#)\s*\S')),
    'scene_word': ('씬 + 숫자로 시작', re.compile(r'^\s*(씬|신|SCENE|Scene)\s*\d+')),
}
EPISODE_RULE = re.compile(r'^\s*(제\s*)?\d{1,4}\s*(회|화|부)(\s|$|[.:·\-])|^\s*(EP|Ep|ep)\.?\s*\d{1,4}(\s|$)')
DIALOGUE_RULES = {
    'colon': ('이름: 대사', re.compile(r'^\s*([^\s:：()（）][^:：]{0,19}?)\s*[:：]\s*(.+)$')),
    'tab': ('이름(탭)대사', re.compile(r'^\s*([^\t]{1,20})\t+(.+)$')),
    'none': ('대사 구분 안 함(모두 지문)', None),
}
PAREN = re.compile(r'^\s*[(（].*[)）]\s*$')
DEFAULT_OPTS = {'scene': ['sharp', 'scene_word'], 'episode': True, 'dialogue': 'colon', 'paren': True, 'skip_blank': True}


class ImportError_(ValueError):
    pass


def read_lines(path):
    """작가가 고른 파일 하나만 읽는다. 반환: (줄 목록, 인코딩/형식 설명)."""
    p = Path(path); ext = p.suffix.lower()
    if ext in UNSUPPORTED: raise ImportError_(f'{UNSUPPORTED[ext]} 파일은 가져올 수 없습니다. 원래 프로그램에서 TXT나 DOCX로 저장한 뒤 가져와 주세요.')
    if ext not in SUPPORTED: raise ImportError_('TXT 또는 DOCX 파일만 가져올 수 있습니다.')
    if p.is_symlink() or not p.is_file(): raise ImportError_('파일을 찾을 수 없습니다.')
    size = p.stat().st_size
    if size > MAX_BYTES: raise ImportError_('파일이 너무 큽니다 (20MB 이하만 가져올 수 있습니다).')
    if ext == '.txt':
        raw = p.read_bytes()
        for enc, name in (('utf-8-sig', 'UTF-8'), ('cp949', 'CP949(한글 Windows)')):
            try: text = raw.decode(enc); break
            except UnicodeDecodeError: continue
        else: raise ImportError_('글자 인코딩을 읽을 수 없습니다. UTF-8로 저장해서 다시 시도해 주세요.')
        lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n'); kind = f'TXT · {name}'
    else:
        try:
            with zipfile.ZipFile(p) as z:
                infos = z.infolist()
                if len(infos) > 5000 or sum(i.file_size for i in infos) > MAX_UNZIPPED: raise ImportError_('DOCX 내부 크기가 너무 큽니다.')
                if 'word/document.xml' not in z.namelist(): raise ImportError_('올바른 DOCX 파일이 아닙니다.')
        except zipfile.BadZipFile: raise ImportError_('올바른 DOCX 파일이 아닙니다.')
        from docx import Document
        try: doc = Document(str(p))
        except Exception: raise ImportError_('DOCX 파일을 읽지 못했습니다.')
        lines = []
        for para in doc.paragraphs: lines.extend(para.text.replace('\r', '').split('\n'))
        for t in doc.tables:                                     # 표는 칸을 탭으로 이어 한 줄씩
            for row in t.rows: lines.append('\t'.join(c.text.replace('\n', ' ') for c in row.cells))
        kind = 'DOCX'
    if len(lines) > MAX_LINES: raise ImportError_(f'줄이 너무 많습니다 ({MAX_LINES:,}줄 이하).')
    return [l.replace('\x00', '') for l in lines], kind


def clean_opts(o):
    o = dict(DEFAULT_OPTS, **(o or {}))
    o['scene'] = [k for k in o['scene'] if k in SCENE_RULES]
    if o['dialogue'] not in DIALOGUE_RULES: o['dialogue'] = 'colon'
    return o


def parse(lines, opts=None, characters=(), fallback_title='가져온 원고'):
    """줄 → [{'title', 'scenes': [{'heading', 'rows'}]}]. characters: [(id, name)].
    첫 씬 구분 전의 줄은 '도입' 씬에 넣는다. 회차 구분이 없으면 회차 하나(fallback_title)."""
    o = clean_opts(opts)
    names = {}
    for cid, n in characters: names.setdefault(n.strip(), []).append(cid)
    eps = []; stats = {'lines': 0, 'dialogue': 0, 'linked': 0, 'unregistered': set(), 'action': 0, 'parenthetical': 0}
    def ep(title):
        if len(eps) >= MAX_EPISODES: raise ImportError_(f'회차가 너무 많습니다 ({MAX_EPISODES}개 이하).')
        eps.append({'title': title[:100], 'scenes': []}); return eps[-1]
    def scene(heading):
        cur = eps[-1] if eps else ep(fallback_title)
        if sum(len(e['scenes']) for e in eps) >= MAX_SCENES: raise ImportError_(f'씬이 너무 많습니다 ({MAX_SCENES:,}개 이하).')
        cur['scenes'].append({'heading': heading[:200], 'rows': []}); return cur['scenes'][-1]
    drx = DIALOGUE_RULES[o['dialogue']][1]
    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            continue
        stats['lines'] += 1; s = line.strip()
        if o['episode'] and EPISODE_RULE.match(s) and len(s) <= 60:
            ep(s); continue
        if any(SCENE_RULES[k][1].match(s) for k in o['scene']):
            if not eps: ep(fallback_title)
            scene(s); continue
        cur_ep = eps[-1] if eps else ep(fallback_title)
        sc = cur_ep['scenes'][-1] if cur_ep['scenes'] else scene('도입')
        if o['paren'] and PAREN.match(s) and sc['rows'] and sc['rows'][-1]['kind'] in ('dialogue', 'parenthetical'):
            sc['rows'].append({'kind': 'parenthetical', 'body': s}); stats['parenthetical'] += 1; continue
        m = drx.match(line) if drx else None
        if m:
            who, body = m.group(1).strip(), m.group(2).strip()
            ids = names.get(who, [])
            if len(ids) == 1: sc['rows'].append({'kind': 'dialogue', 'body': body, 'speaker': ids[0], 'label': ''}); stats['linked'] += 1
            else: sc['rows'].append({'kind': 'dialogue', 'body': body, 'speaker': None, 'label': who}); stats['unregistered'].add(who)
            stats['dialogue'] += 1; continue
        sc['rows'].append({'kind': 'action', 'body': s}); stats['action'] += 1
    stats['episodes'] = len(eps); stats['scenes'] = sum(len(e['scenes']) for e in eps)
    stats['unregistered'] = sorted(stats['unregistered'])
    return eps, stats


def apply(w, eps):
    """지금 작품 뒤에 새 회차·씬으로 추가한다. 기존 회차·씬·원고는 건드리지 않는다. 반환: 새 회차 id 목록."""
    new = []
    for e in eps:
        eid = w.add_episode(e['title']); new.append(eid)
        for sc in e['scenes']:
            sid = w.add_scene(eid, sc['heading'])
            if sc['rows']: w.sync_scene(sid, [dict(r, id=None) for r in sc['rows']])
    return new
