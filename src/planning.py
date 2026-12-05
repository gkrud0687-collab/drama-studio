"""작품 기획·설정 자료·타임라인·복선·메모·할 일 (07 기획설정, 12-12, 12-4). Synthetic data only.

* 자료(material) 하나 = 고유 ID·분류·제목·본문·태그·연결(인물/씬/회차/자료)·비밀·즐겨찾기·상단 고정·순서·작성/수정일.
* 작품 기본 정보와 같은 항목(로그라인·작품 소개)과 회차 줄거리는 복사하지 않고 원본을 참조한다(07: 원본 참조, 중복 입력 방지).
* 비밀 자료·메모는 기본 출력 제외. 자료 작성·연결은 사용자가 직접 한다 (AI 생성·추론·평가 없음).
* 타임라인 날짜는 사용자가 입력한 글자 그대로 둔다. PC 날짜로 추론하지 않는다. 불명확한 날짜 허용.
* 복선 상태(미회수·회수·보류)는 수동, 집계만 자동.
"""
import json, re
from datetime import datetime, timezone
from core import uid, checked_id

DOCS = ('기획안', '기획 의도', '전체 줄거리', '시놉시스')            # 고정 기획 문서 (로그라인은 작품 기본 정보 원본 참조)
CATEGORIES = ('장소', '설정 자료', '자유 메모', '사건', '복선', '아이디어')   # 기본 분류 (+사용자 정의)
FORESHADOW = ('미회수', '회수', '보류')
LINK_KINDS = ('character', 'scene', 'episode', 'material')
SCHEMA = '''
CREATE TABLE IF NOT EXISTS material(id TEXT PRIMARY KEY,category TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,data TEXT NOT NULL,
  secret INTEGER NOT NULL DEFAULT 0,favorite INTEGER NOT NULL DEFAULT 0,pinned INTEGER NOT NULL DEFAULT 0,position INTEGER NOT NULL,
  created TEXT NOT NULL,modified TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS material_history(id TEXT PRIMARY KEY,material TEXT NOT NULL REFERENCES material(id),at TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS planning_doc(name TEXT PRIMARY KEY,body TEXT NOT NULL,modified TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS planning_doc_history(id TEXT PRIMARY KEY,name TEXT NOT NULL,at TEXT NOT NULL,body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS todo(id TEXT PRIMARY KEY,text TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0,due TEXT NOT NULL DEFAULT '',link TEXT NOT NULL DEFAULT '{}',
  position INTEGER NOT NULL,created TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS planning_setting(key TEXT PRIMARY KEY,value TEXT NOT NULL);
'''
DATA_TEXT = ('alias', 'io', 'date', 'time', 'payoff_plan', 'color')
DATA_INT = ('order',)
MATERIAL_SORTS = ('manual', 'title', 'modified', 'created')         # 07 정렬: 사용자 순서(기본)·제목·수정일·작성일
MAX_FIELDS = 30                                                      # 07 사용자 정의 항목: 자료 하나에 이름·값 30개까지


def field_lines(m):
    """사용자 정의 항목을 '이름: 값' 줄로 (전체 기획서·출력용). 값이 빈 항목은 뺀다."""
    return [f"{f['name']}: {f['value']}" for f in m['data'].get('fields', []) if f['value'].strip()]
MAX_TEXT = 200_000


def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _text(v, name, limit=MAX_TEXT, required=False):
    if not isinstance(v, str) or len(v) > limit or (required and not v.strip()): raise ValueError(f'invalid {name}')
    return v


class PlanningMixin:
    def _planning_schema(self):
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute('PRAGMA table_info(todo)')}      # v1.55 (03-11): 우선순위·숨김
        if 'priority' not in cols: self.db.execute('ALTER TABLE todo ADD COLUMN priority INTEGER NOT NULL DEFAULT 0')
        if 'hidden' not in cols: self.db.execute('ALTER TABLE todo ADD COLUMN hidden INTEGER NOT NULL DEFAULT 0')

    # ------------------------------------------------------------------ categories (사용자 정의 + 색상 + 순서)
    def _pset(self, key, default):
        row = self.db.execute('SELECT value FROM planning_setting WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def _pput(self, key, value):
        self.db.execute('INSERT INTO planning_setting VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (key, json.dumps(value, ensure_ascii=False)))

    def categories(self):
        return self._pset('categories', list(CATEGORIES))

    def set_categories(self, names):
        """사용자 정의 분류 추가·순서 변경. 자료가 남아 있는 분류는 목록에서 뺄 수 없다 (자료 보호)."""
        if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() and len(n) <= 40 for n in names) or len(set(names)) != len(names): raise ValueError('invalid categories')
        used = {c for c, in self.db.execute('SELECT DISTINCT category FROM material WHERE deleted=0')}
        if used - set(names): raise ValueError('category in use')
        self._pput('categories', names)

    def category_colors(self):
        base = {'장소': '#9EADC5', '설정 자료': '#B6BC9A', '자유 메모': '#EED583', '사건': '#D7B9A0', '복선': '#B5ACD0', '아이디어': '#D6A5B2'}
        return dict(base, **self._pset('category_colors', {}))

    def set_category_color(self, name, color):
        if name not in self.categories() or not re.fullmatch(r'#[0-9A-Fa-f]{6}', color or ''): raise ValueError('invalid colour')
        c = self._pset('category_colors', {}); c[name] = color.upper(); self._pput('category_colors', c)

    # ------------------------------------------------------------------ fixed planning documents
    def planning_doc(self, name):
        if name == '로그라인': return self.info()['logline']           # 작품 기본 정보 원본
        if name == '작품 소개': return self.info()['introduction']
        if name not in DOCS: raise ValueError('unknown document')
        row = self.db.execute('SELECT body FROM planning_doc WHERE name=?', (name,)).fetchone()
        return row[0] if row else ''

    def set_planning_doc(self, name, body):
        _text(body, 'body')
        if name == '로그라인': return self.update_info({'logline': body})
        if name == '작품 소개': return self.update_info({'introduction': body})
        if name not in DOCS: raise ValueError('unknown document')
        old = self.planning_doc(name)
        if old == body: return
        self.db.execute('SAVEPOINT pdoc')
        try:
            if old: self.db.execute('INSERT INTO planning_doc_history VALUES(?,?,?,?)', (uid(), name, now(), old))   # 수정 이력 (22)
            self.db.execute('INSERT INTO planning_doc VALUES(?,?,?) ON CONFLICT(name) DO UPDATE SET body=excluded.body,modified=excluded.modified', (name, body, now()))
            self.db.execute('RELEASE pdoc')
        except Exception:
            self.db.execute('ROLLBACK TO pdoc'); self.db.execute('RELEASE pdoc'); raise

    def planning_doc_history(self, name):
        return [{'id': i, 'at': a, 'body': b} for i, a, b in self.db.execute('SELECT id,at,body FROM planning_doc_history WHERE name=? ORDER BY rowid DESC', (name,))]

    def episode_summaries(self):
        """회차 줄거리: 회차 정보의 요약을 원본으로 참조 (06: 기획 자료와 원본 공유)."""
        return [(e['id'], e['title'], e['meta'].get('summary', '')) for e in self.episodes()]

    # ------------------------------------------------------------------ materials
    def _clean_data(self, data):
        if not isinstance(data, dict): raise ValueError('data required')
        out = {}
        for k, v in data.items():
            if k in DATA_TEXT: out[k] = _text(v, k, 2000)
            elif k in DATA_INT:
                if v is not None and type(v) is not int: raise ValueError(f'invalid {k}')
                out[k] = v
            elif k == 'tags':
                if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v): raise ValueError('invalid tags')
                out[k] = list(dict.fromkeys(x.strip() for x in v))
            elif k == 'links':
                out[k] = self._clean_links(v)
            elif k == 'fields':
                if not isinstance(v, list) or len(v) > MAX_FIELDS: raise ValueError('invalid fields')
                fs = []
                for f in v:
                    if not isinstance(f, dict) or set(f) != {'name', 'value'}: raise ValueError('invalid field')
                    n = _text(f['name'], 'field name', 40, required=True).strip(); val = _text(f['value'], 'field value', 2000)
                    if '\n' in n: raise ValueError('invalid field name')
                    fs.append({'name': n, 'value': val})
                out[k] = fs
            elif k == 'status':
                if v not in FORESHADOW: raise ValueError('invalid status')
                out[k] = v
            elif k in ('planted', 'payoff'):      # 복선 등록 위치 / 실제 회수 위치 (씬 ID 또는 None)
                if v is not None: self._active_scene(v)
                out[k] = v
            elif k == 'board':                     # 아이디어 보드 위치·크기 (24, 25)
                if not isinstance(v, dict) or not all(isinstance(v.get(x), (int, float)) for x in ('x', 'y', 'w', 'h')): raise ValueError('invalid board')
                if not (60 <= v['w'] <= 800 and 40 <= v['h'] <= 800) or not all(abs(v[x]) < 1e6 for x in ('x', 'y')): raise ValueError('invalid board size')
                out[k] = {x: float(v[x]) for x in ('x', 'y', 'w', 'h')}
            else:
                raise ValueError(f'unknown field {k}')
        return out

    def _clean_links(self, links):
        if not isinstance(links, list): raise ValueError('links required')
        out = []
        for l in links:
            if not isinstance(l, dict) or l.get('kind') not in LINK_KINDS: raise ValueError('invalid link')
            checked_id(l.get('id'))
            table = {'character': 'character', 'scene': 'scene', 'episode': 'episode', 'material': 'material'}[l['kind']]
            if not self.db.execute(f'SELECT 1 FROM {table} WHERE id=?', (l['id'],)).fetchone(): raise ValueError('unknown link target')
            key = (l['kind'], l['id'])
            if key not in [(x['kind'], x['id']) for x in out]: out.append({'kind': l['kind'], 'id': l['id']})
        return out

    def add_material(self, category, title, body='', *, secret=False, data=None):
        if category not in self.categories(): raise ValueError('unknown category')
        _text(title, 'title', 300, required=True); _text(body, 'body')
        d = self._clean_data(data or {}); id = uid(); t = now()
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM material').fetchone()[0]
        self.db.execute('INSERT INTO material VALUES(?,?,?,?,?,?,0,0,?,?,?,0)', (id, category, title, body, json.dumps(d, ensure_ascii=False), int(bool(secret)), pos, t, t))
        return id

    def material(self, id):
        r = self.db.execute('SELECT id,category,title,body,data,secret,favorite,pinned,position,created,modified,deleted FROM material WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing material')
        return {'id': r[0], 'category': r[1], 'title': r[2], 'body': r[3], 'data': json.loads(r[4]), 'secret': bool(r[5]), 'favorite': bool(r[6]),
                'pinned': bool(r[7]), 'position': r[8], 'created': r[9], 'modified': r[10], 'deleted': bool(r[11])}

    def materials(self, category=None, *, include_secret=True, query='', trash=False, sort='manual', desc=False):
        """26: 검색·필터. 12: 상단 고정 먼저, 그다음 사용자 순서. 07: 정렬 고르기(제목·수정일·작성일, 고정 자료는 늘 위)."""
        if sort not in MATERIAL_SORTS: raise ValueError('invalid sort')
        rows = [self.material(i) for i, in self.db.execute('SELECT id FROM material WHERE deleted=? AND (? IS NULL OR category=?) ORDER BY pinned DESC, position', (int(trash), category, category))]
        q = (query or '').casefold()
        out = []
        for m in rows:
            if m['secret'] and not include_secret: continue
            fields = ' '.join(f"{f['name']} {f['value']}" for f in m['data'].get('fields', []))
            if q and q not in ' '.join([m['title'], m['body'], ' '.join(m['data'].get('tags', [])), m['data'].get('alias', ''), fields]).casefold(): continue
            out.append(m)
        if sort != 'manual':
            key = {'title': lambda m: m['title'].casefold(), 'modified': lambda m: m['modified'], 'created': lambda m: m['created']}[sort]
            pinned = [m for m in out if m['pinned']]; rest = [m for m in out if not m['pinned']]
            out = sorted(pinned, key=key, reverse=desc) + sorted(rest, key=key, reverse=desc)
        return out

    def category_field_names(self, category):
        """같은 분류 자료에서 쓴 사용자 정의 항목 이름 (처음 쓴 순서). 새 자료에 같은 항목을 불러올 때 쓴다."""
        out = []
        for m in self.materials(category):
            for f in m['data'].get('fields', []):
                if f['name'] not in out: out.append(f['name'])
        return out

    def update_material(self, id, *, title=None, body=None, category=None, secret=None, favorite=None, pinned=None, data=None):
        m = self.material(id)
        if m['deleted']: raise ValueError('material in trash')
        if category is not None and category not in self.categories(): raise ValueError('unknown category')
        if title is not None: _text(title, 'title', 300, required=True)
        if body is not None: _text(body, 'body')
        d = dict(m['data'], **self._clean_data(data)) if data is not None else m['data']
        if data is not None and 'links' in d and any(l['kind'] == 'material' and l['id'] == id for l in d['links']): raise ValueError('self link')
        self.db.execute('SAVEPOINT mat')
        try:
            if (title is not None and title != m['title']) or (body is not None and body != m['body']):
                self.db.execute('INSERT INTO material_history VALUES(?,?,?,?,?)', (uid(), id, now(), m['title'], m['body']))
            self.db.execute('UPDATE material SET category=?,title=?,body=?,data=?,secret=?,favorite=?,pinned=?,modified=? WHERE id=?',
                            (category if category is not None else m['category'], title if title is not None else m['title'], body if body is not None else m['body'],
                             json.dumps(d, ensure_ascii=False), int(m['secret'] if secret is None else bool(secret)), int(m['favorite'] if favorite is None else bool(favorite)),
                             int(m['pinned'] if pinned is None else bool(pinned)), now(), id))
            self.db.execute('RELEASE mat')
        except Exception:
            self.db.execute('ROLLBACK TO mat'); self.db.execute('RELEASE mat'); raise

    def material_history(self, id):
        return [{'id': i, 'at': a, 'title': t, 'body': b} for i, a, t, b in self.db.execute('SELECT id,at,title,body FROM material_history WHERE material=? ORDER BY rowid DESC', (id,))]

    def reorder_materials(self, ids):
        active = [i for i, in self.db.execute('SELECT id FROM material WHERE deleted=0')]
        if sorted(ids) != sorted(active): raise ValueError('must list every active material once')
        for i, x in enumerate(ids, 1): self.db.execute('UPDATE material SET position=? WHERE id=?', (i, x))

    def duplicate_material(self, id):
        m = self.material(id)
        d = dict(m['data']); d.pop('board', None)
        return self.add_material(m['category'], m['title'] + ' (복제)', m['body'], secret=m['secret'], data=d)

    def trash_material(self, id, *, confirmed=False, deleted=True):
        if not confirmed: raise PermissionError('confirmation required')
        self.material(id)
        self.db.execute('UPDATE material SET deleted=?,modified=? WHERE id=?', (int(deleted), now(), id))

    def backlinks(self, kind, id):
        """연결 자료 역참조: 이 인물/씬/회차/자료를 연결한 자료 목록 (17, 18)."""
        return [m for m in self.materials() if any(l['kind'] == kind and l['id'] == id for l in m['data'].get('links', []))]

    # ------------------------------------------------------------------ timeline / foreshadowing views
    def timeline(self, include_secret=True):
        """사건 자료를 사용자 순서(order) → 입력 순서로. 날짜는 글자 그대로 (추론·정렬 변환 없음)."""
        ev = self.materials('사건', include_secret=include_secret)
        return sorted(ev, key=lambda m: (m['data'].get('order') is None, m['data'].get('order') or 0, m['position']))

    def foreshadow_summary(self):
        fs = self.materials('복선')
        out = {s: 0 for s in FORESHADOW}
        for m in fs: out[m['data'].get('status', '미회수')] += 1
        return out

    # ------------------------------------------------------------------ todo (메모와 할 일 공통 참조)
    def add_todo(self, text, *, due='', link=None, priority=0):
        _text(text, 'text', 2000, required=True); _text(due, 'due', 40)
        if priority not in (0, 1, 2): raise ValueError('invalid priority')
        l = self._clean_links([link])[0] if link else {}
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM todo').fetchone()[0]
        id = uid(); self.db.execute('INSERT INTO todo(id,text,done,due,link,position,created,deleted,priority) VALUES(?,?,0,?,?,?,?,0,?)', (id, text, due, json.dumps(l), pos, now(), priority)); return id

    def todos(self, include_done=True, include_hidden=False):
        """priority: 0 보통·1 높음·2 낮음. 숨긴 할 일은 기본 목록에서 빠진다."""
        return [{'id': i, 'text': t, 'done': bool(d), 'due': u, 'link': json.loads(l), 'priority': p, 'hidden': bool(h)} for i, t, d, u, l, p, h in
                self.db.execute('SELECT id,text,done,due,link,priority,hidden FROM todo WHERE deleted=0 AND (?=1 OR done=0) AND (?=1 OR hidden=0) ORDER BY done, position',
                                (int(include_done), int(include_hidden)))]

    def set_todo(self, id, *, text=None, done=None, due=None, priority=None, hidden=None):
        if not self.db.execute('SELECT 1 FROM todo WHERE id=? AND deleted=0', (id,)).fetchone(): raise ValueError('missing todo')
        if priority is not None:
            if priority not in (0, 1, 2): raise ValueError('invalid priority')
            self.db.execute('UPDATE todo SET priority=? WHERE id=?', (priority, id))
        if hidden is not None: self.db.execute('UPDATE todo SET hidden=? WHERE id=?', (int(bool(hidden)), id))
        if text is not None: _text(text, 'text', 2000, required=True); self.db.execute('UPDATE todo SET text=? WHERE id=?', (text, id))
        if done is not None: self.db.execute('UPDATE todo SET done=? WHERE id=?', (int(bool(done)), id))
        if due is not None: _text(due, 'due', 40); self.db.execute('UPDATE todo SET due=? WHERE id=?', (due, id))

    def trash_todo(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('UPDATE todo SET deleted=1 WHERE id=?', (id,))

    # ------------------------------------------------------------------ editorial whole document (A안, 2)
    def editorial_text(self, include_secret=False):
        """전체 기획서 보기용 문자열. 비밀 자료는 기본 제외. 원본을 바꾸지 않는다."""
        i = self.info(); parts = [i['title'], '']
        for name in ('로그라인', '작품 소개') + DOCS:
            body = self.planning_doc(name)
            if body.strip(): parts += [f'■ {name}', body, '']
        eps = [(t, s) for _, t, s in self.episode_summaries() if s.strip()]
        if eps: parts += ['■ 회차 줄거리'] + [f'{t}: {s}' for t, s in eps] + ['']
        for c in self.categories():
            ms = [m for m in self.materials(c, include_secret=include_secret) if c != '자유 메모']   # 메모는 기본 출력 제외
            if ms:
                parts.append(f'■ {c}')
                for m in ms: parts += [f"- {m['title']}" + (f": {m['body']}" if m['body'] else '')] + [f'  {x}' for x in field_lines(m)]
                parts.append('')
        return '\n'.join(parts).strip() + '\n'
