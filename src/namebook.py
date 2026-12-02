"""이름 모음집 (3-10 v1.2, 12-10 v1.12) — program-wide independent name space.

* Independent name candidates are stored in one encrypted file `namebook.vault` inside the
  user's data folder (same password/envelope as works), written only under the OS lock.
* Character names of works are shown as live references (never copied, never merged).
* Names, meanings and 한자 are entered by the user only. No generation/recommendation.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing
from core import encrypt, decrypt, atomic_write, uid, checked_id, require_guard
from characters import norm, initial, CHO

NAMEBOOK_ID = '0' * 31 + '1'   # fixed lock id for the shared name book (not a work)
FILE = 'namebook.vault'
FIELDS = ('name', 'meaning', 'hanja', 'english', 'display', 'short', 'nickname', 'pseudonym', 'former_names',
          'gender', 'role_major', 'role_minor', 'work', 'genre', 'image', 'status', 'first_used',
          'created', 'modified', 'tags', 'favorite', 'memo')   # 22 items (3-10)
LABELS = dict(zip(FIELDS, ('이름', '뜻', '한자', '영문', '표시명', '약칭', '별명', '가명', '이전 이름', '성별', '대역할', '소역할',
                           '작품', '장르', '이미지', '사용 상태', '최초 사용일', '등록일', '수정일', '태그', '즐겨찾기', '메모')))
STATES = ('사용 중', '미사용', '사용 예정', '과거 사용', '보관', '삭제된 인물')
STATE_COLORS = {'사용 중': '#B6BC9A', '미사용': '#EED583', '사용 예정': '#9EADC5', '과거 사용': '#B5ACD0', '보관': '#C9C5BB', '삭제된 인물': '#B8B8B8', '중복': '#D6A098'}
LIST_FIELDS = {'former_names', 'tags'}
SYSTEM_FIELDS = {'created', 'modified'}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def index_key(name):
    """가나다 인덱스(초성) / 영문 A-Z / 기타 (12-10 (4)(5))."""
    n = norm(name)
    if not n: return '기타'
    c = n[0]
    if c in CHO: return c
    i = initial(c)
    if i in CHO: return {'ㄲ': 'ㄱ', 'ㄸ': 'ㄷ', 'ㅃ': 'ㅂ', 'ㅆ': 'ㅅ', 'ㅉ': 'ㅈ'}.get(i, i)
    if 'a' <= c <= 'z': return c.upper()
    return '기타'


class NameBook:
    def __init__(self, catalog):
        self.cat = catalog
        self.path = catalog.root / FILE
        if self.path.is_symlink(): raise ValueError('linked namebook')
        self.entries = {}
        self.base = None
        if self.path.exists():
            self.base = self.path.read_bytes()
            data = json.loads(decrypt(self.base, catalog.password))
            if not isinstance(data, dict) or data.get('version') != 1: raise ValueError('invalid namebook')
            for e in data['entries']: self.entries[checked_id(e['id'])] = self._clean(e)

    # ---------- validation ----------
    def _clean(self, e):
        out = {'id': e['id'], 'deleted': bool(e.get('deleted', False))}
        for k in FIELDS:
            v = e.get(k)
            if k in LIST_FIELDS: v = [str(x) for x in (v or []) if str(x).strip()]
            elif k == 'favorite': v = bool(v)
            else: v = '' if v is None else str(v)
            out[k] = v
        if not out['name'].strip(): raise ValueError('name required')
        if out['status'] and out['status'] not in STATES[:5]: raise ValueError('invalid status')
        return out

    # ---------- persistence (OS lock, stale check, atomic) ----------
    def save(self):
        with self.cat.write_guard(NAMEBOOK_ID):
            require_guard(self.cat, NAMEBOOK_ID)
            cur = self.path.read_bytes() if self.path.exists() else None
            if cur != self.base: raise RuntimeError('stale namebook')
            raw = encrypt(json.dumps({'version': 1, 'entries': list(self.entries.values())}, ensure_ascii=False).encode('utf-8'), self.cat.password)
            atomic_write(self.path, raw); self.base = raw

    # ---------- independent candidates ----------
    def add(self, name, **fields):
        e = {'id': uid(), 'name': name, 'status': fields.pop('status', '미사용'), 'created': now(), 'modified': now(), **fields}
        e = self._clean(e); self.entries[e['id']] = e; return e['id']

    def add_lines(self, text):
        """줄 단위 일괄 등록. Empty lines ignored; duplicates are added but flagged."""
        return [self.add(l.strip()) for l in text.splitlines() if l.strip()]

    def update(self, id, changes):
        e = dict(self.entries[id])
        for k, v in changes.items():
            if k not in FIELDS or k in SYSTEM_FIELDS: raise ValueError('invalid field')
            e[k] = v
        e['modified'] = now(); self.entries[id] = self._clean(e)

    def trash(self, id, deleted=True):
        self.entries[id]['deleted'] = deleted; self.entries[id]['modified'] = now()

    def copy_reference(self, ref):
        """독립 복제: a character reference becomes an independent candidate (new ID, no link)."""
        return self.add(ref['name'], role_major=ref.get('role', ''), work='', memo='', status='미사용')

    # ---------- view rows: candidates + live character references ----------
    def rows(self, include_trash=False):
        rows = []
        for e in self.entries.values():
            if e['deleted'] != include_trash: continue
            rows.append({**e, 'source': 'candidate', 'status': e['status'] or '미사용'})
        if not include_trash:
            rows += self.references()
        counts = {}
        for r in rows:
            if r['status'] in ('보관', '삭제된 인물'): pass
            counts.setdefault(norm(r['name']), []).append(r)
        for r in rows:
            # 3-3 중복 기준: 휴지통 제외, 보관 포함; deleted characters are not duplicates
            same = [x for x in counts.get(norm(r['name']), []) if x['status'] != '삭제된 인물']
            r['duplicate'] = r['status'] != '삭제된 인물' and len(same) > 1
            r['index'] = index_key(r['name'])
        return sorted(rows, key=lambda r: (norm(r['name']), r['work'], r['id']))

    def references(self):
        out = []
        for p in sorted(self.cat.root.iterdir()):
            if p.suffix != '.vault' or len(p.stem) != 32: continue
            try:
                with closing(self.cat.open(p.stem)) as w:
                    if w.db.execute('SELECT deleted FROM work').fetchone()[0]: continue
                    info = w.info()
                    for c in w.characters(include_deleted=True):
                        pr = w.profile(c['id'])
                        out.append({'id': c['id'], 'work_id': p.stem, 'source': 'character', 'name': c['name'],
                                    'meaning': pr['A:뜻'], 'hanja': pr['A:한자'], 'english': pr['A:영문'], 'display': pr['A:표시명'],
                                    'short': pr['A:약칭'], 'nickname': pr['A:별명'], 'pseudonym': '', 'former_names': [],
                                    'gender': pr['A:성별'], 'role_major': pr['A:역할'], 'role_minor': pr['H:서사 역할'],
                                    'work': info['title'], 'genre': info['main_genre'], 'image': '', 'first_used': '',
                                    'status': '삭제된 인물' if c['deleted'] else '사용 중', 'created': '', 'modified': '',
                                    'tags': [], 'favorite': False, 'memo': '', 'deleted': False})
            except Exception:
                continue   # unreadable works are reported on the home screen, never modified here
        return out

    def search(self, query, rows=None):
        rows = self.rows() if rows is None else rows
        q = norm(query)
        if not q: return rows
        out = []
        for r in rows:
            hay = [r['name'], r['display'], r['nickname'], r['short'], r['pseudonym'], r['meaning'], r['work'], r['role_major'], r['memo']] + r['tags'] + r['former_names']
            if any(q in norm(h) or (all(c in CHO for c in q) and initial(h).replace(' ', '').startswith(q)) for h in hay if h):
                out.append(r)
        return out
