"""시기별 프로필(3-2)·말투·호칭·대사 보관(3-6). 작가가 직접 입력한 내용만 저장·표시한다.

금지(3-6 원문): AI 생성·추천·분석·평가·수정·학습, 문체 모방, 반복 표현·단어 빈도 분석, 말투·호칭 자동 일관성 검사.
여기서 하는 '충돌'은 구조 검사뿐이다: 같은 사람이 같은 상대를 같은 범위에서 서로 다른 호칭으로 부르도록 두 번 적은 경우.

* 시기별 프로필: 같은 인물 ID. 시기마다 고른 항목만 따로 적고 나머지는 공통 정보를 그대로 쓴다. 회차 범위를 정하면 씬에 맞는 시기를 찾는다.
* 나이: 작품 안 날짜 기준(PC 날짜를 쓰지 않음). 생일과 씬의 작품 내 날짜가 모두 YYYY-MM-DD 형식일 때만 만 나이를 계산하고, 아니면 None(추측하지 않음).
* 호칭: 방향이 있다(A가 B를 부르는 말). 범위는 작품 전체 / 회차 범위 / 특정 씬 / 작품 내 날짜 범위. 수정 이력을 남긴다.
* 대사 보관: 대표 대사·대체 대사를 작가가 직접 적거나 원고 대사를 골라 보관(원문 연결 선택). 보관을 지워도 원고는 그대로.
  대체 대사로 원고를 바꾸는 것은 미리보기 → 승인 → 실행이며, 바꾼 기록으로 실행 취소할 수 있다.
"""
import dialogue_types
import json, re
from datetime import date, datetime, timezone
from core import uid, checked_id
from characters import KEYS

PERIOD_KEYS = tuple(k for k in KEYS if k in ('A:표시명', 'A:나이', 'A:별명', 'A:한 줄 소개') or k.startswith('B:')
                    or k in ('C:직업', 'C:직급', 'C:조직', 'C:거주지', 'C:사회적 지위', 'C:경제력', 'D:성격', 'D:외적 모습', 'D:내적 모습', 'D:가치관',
                             'F:현재 상황', 'F:연애·결혼', 'G:말투', 'G:자주 쓰는 표현', 'G:존댓말/반말', 'G:행동', 'H:목표', 'H:동기', 'J:생존 상태'))
SCOPES = ('work', 'episode', 'scene', 'date')
SCOPE_NAMES = {'work': '작품 전체', 'episode': '회차 범위', 'scene': '특정 씬', 'date': '작품 내 날짜 범위'}
LINE_KINDS = ('대표', '대체')
MAX_PERIODS = 30
SCHEMA = '''
CREATE TABLE IF NOT EXISTS char_period(id TEXT PRIMARY KEY,cid TEXT NOT NULL REFERENCES character(id),name TEXT NOT NULL,start_ep TEXT NOT NULL DEFAULT '',
  end_ep TEXT NOT NULL DEFAULT '',data TEXT NOT NULL,png BLOB,position INTEGER NOT NULL,created TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS char_tone(id TEXT PRIMARY KEY,cid TEXT NOT NULL REFERENCES character(id),situation TEXT NOT NULL,text TEXT NOT NULL,position INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS char_address(id TEXT PRIMARY KEY,src TEXT NOT NULL REFERENCES character(id),dst TEXT NOT NULL REFERENCES character(id),term TEXT NOT NULL,
  scope TEXT NOT NULL,a TEXT NOT NULL DEFAULT '',b TEXT NOT NULL DEFAULT '',note TEXT NOT NULL DEFAULT '',modified TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS char_address_history(id TEXT PRIMARY KEY,address TEXT NOT NULL,at TEXT NOT NULL,old TEXT NOT NULL,new TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS char_line(id TEXT PRIMARY KEY,cid TEXT NOT NULL REFERENCES character(id),kind TEXT NOT NULL,text TEXT NOT NULL,block TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',position INTEGER NOT NULL,created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS line_swap(id TEXT PRIMARY KEY,block TEXT NOT NULL,old TEXT NOT NULL,new TEXT NOT NULL,at TEXT NOT NULL,undone INTEGER NOT NULL DEFAULT 0);
'''


def _now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _t(v, n, required=False):
    if not isinstance(v, str) or len(v) > n or (required and not v.strip()): raise ValueError('invalid text')
    return v


def parse_date(s):
    """YYYY-MM-DD (또는 YYYY.MM.DD, YYYY/MM/DD)만 날짜로 본다. 그 밖은 None — 추측하지 않는다."""
    m = re.fullmatch(r'\s*(\d{4})[-./](\d{1,2})[-./](\d{1,2})\s*', s or '')
    if not m: return None
    try: return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError: return None


def full_age(birth, on):
    return on.year - birth.year - ((on.month, on.day) < (birth.month, birth.day))


class SpeechMixin:
    def _speech_schema(self):
        self.db.executescript(SCHEMA)

    # ------------------------------------------------------------ helpers
    def _ep_pos(self, ep):
        row = self.db.execute('SELECT position FROM episode WHERE id=?', (ep,)).fetchone()
        if row is None: raise ValueError('unknown episode')
        return row[0]

    def _scene_ep(self, scene):
        row = self.db.execute('SELECT s.episode_id,e.position FROM scene s JOIN episode e ON e.id=s.episode_id WHERE s.id=?', (scene,)).fetchone()
        if row is None: raise ValueError('unknown scene')
        return row

    # ------------------------------------------------------------ periods (3-2)
    def periods(self, cid):
        return [{'id': i, 'name': n, 'start_ep': a, 'end_ep': b, 'data': json.loads(d), 'has_image': png is not None} for i, n, a, b, d, png in
                self.db.execute('SELECT id,name,start_ep,end_ep,data,png FROM char_period WHERE cid=? AND deleted=0 ORDER BY position', (cid,))]

    def _clean_period(self, data, start_ep, end_ep):
        if not isinstance(data, dict) or any(k not in PERIOD_KEYS or not isinstance(v, str) or len(v) > 20000 for k, v in data.items()): raise ValueError('invalid period field')
        for ep in (start_ep, end_ep):
            if ep: self._ep_pos(ep)
        if start_ep and end_ep and self._ep_pos(start_ep) > self._ep_pos(end_ep): raise ValueError('range reversed')
        return {k: v for k, v in data.items() if v.strip()}

    def add_period(self, cid, name, data=None, start_ep='', end_ep=''):
        self.profile(cid); _t(name, 60, True)
        if self.db.execute('SELECT COUNT(*) FROM char_period WHERE cid=? AND deleted=0', (cid,)).fetchone()[0] >= MAX_PERIODS: raise ValueError('too many periods')
        data = self._clean_period(data or {}, start_ep, end_ep)
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM char_period WHERE cid=?', (cid,)).fetchone()[0]
        id = uid(); self.db.execute('INSERT INTO char_period(id,cid,name,start_ep,end_ep,data,position,created) VALUES(?,?,?,?,?,?,?,?)',
                                    (id, cid, name.strip(), start_ep, end_ep, json.dumps(data, ensure_ascii=False), pos, _now()))
        return id

    def update_period(self, id, *, name=None, data=None, start_ep=None, end_ep=None):
        row = self.db.execute('SELECT start_ep,end_ep,data FROM char_period WHERE id=? AND deleted=0', (id,)).fetchone()
        if not row: raise ValueError('missing period')
        a = row[0] if start_ep is None else start_ep; b = row[1] if end_ep is None else end_ep
        d = json.loads(row[2]) if data is None else data
        d = self._clean_period(d, a, b)
        if name is not None: _t(name, 60, True); self.db.execute('UPDATE char_period SET name=? WHERE id=?', (name.strip(), id))
        self.db.execute('UPDATE char_period SET start_ep=?,end_ep=?,data=? WHERE id=?', (a, b, json.dumps(d, ensure_ascii=False), id))

    def set_period_image(self, id, png):
        if png is not None and (not isinstance(png, bytes) or not png.startswith(b'\x89PNG') or len(png) > 20_000_000): raise ValueError('invalid image')
        if not self.db.execute('SELECT 1 FROM char_period WHERE id=? AND deleted=0', (id,)).fetchone(): raise ValueError('missing period')
        self.db.execute('UPDATE char_period SET png=? WHERE id=?', (png, id))

    def period_image(self, id):
        row = self.db.execute('SELECT png FROM char_period WHERE id=?', (id,)).fetchone(); return row[0] if row else None

    def trash_period(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('UPDATE char_period SET deleted=1 WHERE id=?', (id,))

    def move_period(self, id, step):
        row = self.db.execute('SELECT cid FROM char_period WHERE id=?', (id,)).fetchone()
        if not row: raise ValueError('missing period')
        ids = [p['id'] for p in self.periods(row[0])]; i = ids.index(id); j = max(0, min(len(ids) - 1, i + step))
        ids.insert(j, ids.pop(i))
        for n, x in enumerate(ids, 1): self.db.execute('UPDATE char_period SET position=? WHERE id=?', (n, x))

    def profile_at(self, cid, period=None):
        """공통 정보 + 그 시기에 따로 적은 항목. period가 없으면 공통 정보만."""
        p = self.profile(cid)
        if period:
            row = self.db.execute('SELECT data FROM char_period WHERE id=? AND cid=? AND deleted=0', (period, cid)).fetchone()
            if not row: raise ValueError('missing period')
            p.update(json.loads(row[0]))
        return p

    def period_for_scene(self, cid, scene):
        """씬이 속한 회차가 범위 안에 드는 첫 시기 (목록 순서). 범위를 비운 쪽은 열린 범위로 본다. 없으면 None."""
        _ep, pos = self._scene_ep(scene)
        for p in self.periods(cid):
            if not p['start_ep'] and not p['end_ep']: continue
            lo = self._ep_pos(p['start_ep']) if p['start_ep'] else -10 ** 9
            hi = self._ep_pos(p['end_ep']) if p['end_ep'] else 10 ** 9
            if lo <= pos <= hi: return p['id']
        return None

    def age_at(self, cid, scene, period=None):
        """작품 내 날짜 기준 만 나이. 직접 적은 나이(시기·공통)가 있으면 그것을, 없으면 생일+씬 날짜로 계산. 둘 다 안 되면 None."""
        period = period or self.period_for_scene(cid, scene)
        p = self.profile_at(cid, period)
        if period and self._period_has(period, 'A:나이'):
            return {'age': p['A:나이'], 'source': '시기별 직접 입력'}
        b = parse_date(p.get('A:생일', '')); d = parse_date(self.scene_meta(scene).get('story_date', ''))
        if b and d and d >= b: return {'age': f'만 {full_age(b, d)}세', 'source': '생일과 씬 날짜로 계산'}
        if p.get('A:나이', '').strip(): return {'age': p['A:나이'], 'source': '공통 정보 직접 입력'}
        return None

    def _period_has(self, period, key):
        row = self.db.execute('SELECT data FROM char_period WHERE id=?', (period,)).fetchone()
        return bool(row and json.loads(row[0]).get(key, '').strip())

    def duplicate_character(self, cid):
        """복제 시 시기별 프로필·말투도 함께 (새 ID). 호칭·대사 보관은 다른 인물·원고를 가리키므로 복제하지 않는다."""
        new = super().duplicate_character(cid)
        for n, a, b, d, png, pos in self.db.execute('SELECT name,start_ep,end_ep,data,png,position FROM char_period WHERE cid=? AND deleted=0', (cid,)).fetchall():
            self.db.execute('INSERT INTO char_period(id,cid,name,start_ep,end_ep,data,png,position,created) VALUES(?,?,?,?,?,?,?,?,?)', (uid(), new, n, a, b, d, png, pos, _now()))
        for sit, text, pos in self.db.execute('SELECT situation,text,position FROM char_tone WHERE cid=?', (cid,)).fetchall():
            self.db.execute('INSERT INTO char_tone VALUES(?,?,?,?,?)', (uid(), new, sit, text, pos))
        return new

    # ------------------------------------------------------------ tones (3-6)
    def tones(self, cid):
        return [{'id': i, 'situation': s, 'text': t} for i, s, t in self.db.execute('SELECT id,situation,text FROM char_tone WHERE cid=? ORDER BY position', (cid,))]

    def add_tone(self, cid, situation, text):
        self.profile(cid); _t(situation, 60); _t(text, 5000, True)
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM char_tone WHERE cid=?', (cid,)).fetchone()[0]
        id = uid(); self.db.execute('INSERT INTO char_tone VALUES(?,?,?,?,?)', (id, cid, situation.strip(), text, pos)); return id

    def update_tone(self, id, situation=None, text=None):
        if not self.db.execute('SELECT 1 FROM char_tone WHERE id=?', (id,)).fetchone(): raise ValueError('missing tone')
        if situation is not None: _t(situation, 60); self.db.execute('UPDATE char_tone SET situation=? WHERE id=?', (situation.strip(), id))
        if text is not None: _t(text, 5000, True); self.db.execute('UPDATE char_tone SET text=? WHERE id=?', (text, id))

    def delete_tone(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('DELETE FROM char_tone WHERE id=?', (id,))

    # ------------------------------------------------------------ addresses (3-6, 방향 있는 호칭)
    def _clean_scope(self, scope, a, b):
        if scope not in SCOPES: raise ValueError('invalid scope')
        if scope == 'work': return '', ''
        if scope == 'episode':
            if not a: raise ValueError('episode required')
            self._ep_pos(a)
            if b: self._ep_pos(b)
            if b and self._ep_pos(a) > self._ep_pos(b): raise ValueError('range reversed')
            return a, b
        if scope == 'scene':
            self._scene_ep(a); return a, ''
        da, db_ = parse_date(a), parse_date(b) if b else None
        if not da or (b and not db_) or (db_ and da > db_): raise ValueError('invalid date range (YYYY-MM-DD)')
        return da.isoformat(), db_.isoformat() if db_ else ''

    def _addr(self, row):
        i, s, d, t, sc, a, b, n, m = row
        return {'id': i, 'src': s, 'dst': d, 'term': t, 'scope': sc, 'a': a, 'b': b, 'note': n, 'modified': m}

    def addresses(self, cid=None):
        q = 'SELECT id,src,dst,term,scope,a,b,note,modified FROM char_address WHERE deleted=0'
        rows = self.db.execute(q + (' AND (src=? OR dst=?)' if cid else '') + ' ORDER BY rowid', (cid, cid) if cid else ()).fetchall()
        return [self._addr(r) for r in rows]

    def add_address(self, src, dst, term, scope='work', a='', b='', note=''):
        self.profile(src); self.profile(dst)
        if src == dst: raise ValueError('self address')
        _t(term, 60, True); _t(note, 2000); a, b = self._clean_scope(scope, a, b)
        id = uid(); self.db.execute('INSERT INTO char_address VALUES(?,?,?,?,?,?,?,?,?,0)', (id, src, dst, term.strip(), scope, a, b, note, _now()))
        self.db.execute('INSERT INTO char_address_history VALUES(?,?,?,?,?)', (uid(), id, _now(), '{}', json.dumps(self._addr_by_id(id), ensure_ascii=False)))
        return id

    def _addr_by_id(self, id):
        row = self.db.execute('SELECT id,src,dst,term,scope,a,b,note,modified FROM char_address WHERE id=?', (id,)).fetchone()
        if not row: raise ValueError('missing address')
        return self._addr(row)

    def update_address(self, id, *, term=None, scope=None, a=None, b=None, note=None):
        old = self._addr_by_id(id)
        t = old['term'] if term is None else _t(term, 60, True).strip(); n = old['note'] if note is None else _t(note, 2000)
        sc = old['scope'] if scope is None else scope
        aa, bb = self._clean_scope(sc, old['a'] if a is None else a, old['b'] if b is None else b)
        self.db.execute('UPDATE char_address SET term=?,scope=?,a=?,b=?,note=?,modified=? WHERE id=?', (t, sc, aa, bb, n, _now(), id))
        self.db.execute('INSERT INTO char_address_history VALUES(?,?,?,?,?)', (uid(), id, _now(), json.dumps(old, ensure_ascii=False), json.dumps(self._addr_by_id(id), ensure_ascii=False)))

    def delete_address(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        old = self._addr_by_id(id)
        self.db.execute('UPDATE char_address SET deleted=1 WHERE id=?', (id,))
        self.db.execute('INSERT INTO char_address_history VALUES(?,?,?,?,?)', (uid(), id, _now(), json.dumps(old, ensure_ascii=False), '{"deleted": true}'))

    def address_history(self, id):
        return [{'at': at, 'old': json.loads(o), 'new': json.loads(n)} for at, o, n in
                self.db.execute('SELECT at,old,new FROM char_address_history WHERE address=? ORDER BY rowid', (id,))]

    def _range(self, x):
        """비교용 범위: (종류, 시작, 끝) — 회차는 위치 번호, 날짜는 날짜."""
        if x['scope'] == 'work': return ('work', None, None)
        if x['scope'] == 'scene': return ('scene', x['a'], x['a'])
        if x['scope'] == 'episode':
            lo = self._ep_pos(x['a']); return ('episode', lo, self._ep_pos(x['b']) if x['b'] else lo)
        lo = parse_date(x['a']); return ('date', lo, parse_date(x['b']) if x['b'] else lo)

    def address_conflicts(self):
        """같은 방향(A→B), 같은 종류의 범위가 겹치는데 호칭이 다른 쌍. 말투·호칭의 '내용'은 검사하지 않는다."""
        out = []; rows = self.addresses()
        for i, x in enumerate(rows):
            for y in rows[i + 1:]:
                if (x['src'], x['dst']) != (y['src'], y['dst']) or x['term'] == y['term']: continue
                rx, ry = self._range(x), self._range(y)
                if rx[0] != ry[0]: continue
                if rx[0] == 'work' or (rx[0] == 'scene' and rx[1] == ry[1]) or (rx[0] in ('episode', 'date') and rx[1] <= ry[2] and ry[1] <= rx[2]):
                    out.append((x['id'], y['id']))
        return out

    def address_at(self, src, dst, scene):
        """그 씬에 맞는 호칭: 특정 씬 > 회차 범위 > 작품 내 날짜 > 작품 전체. 같은 단계에 여러 개면 나중에 적은 것(충돌 표시는 따로)."""
        _ep, pos = self._scene_ep(scene); d = parse_date(self.scene_meta(scene).get('story_date', ''))
        best = None
        for x in self.addresses(src):
            if x['src'] != src or x['dst'] != dst: continue
            r = self._range(x)
            rank = {'scene': 0, 'episode': 1, 'date': 2, 'work': 3}[r[0]]
            ok = (r[0] == 'work' or (r[0] == 'scene' and r[1] == scene) or (r[0] == 'episode' and r[1] <= pos <= r[2]) or (r[0] == 'date' and d is not None and r[1] <= d <= r[2]))
            if ok and (best is None or rank <= best[0]): best = (rank, x)
        return best[1] if best else None

    def scope_text(self, x):
        if x['scope'] == 'work': return '작품 전체'
        if x['scope'] == 'scene':
            row = self.db.execute('SELECT heading FROM scene WHERE id=?', (x['a'],)).fetchone(); return '씬: ' + (row[0] if row else '?')
        if x['scope'] == 'episode':
            t = lambda e: (self.db.execute('SELECT title FROM episode WHERE id=?', (e,)).fetchone() or ('?',))[0]
            return t(x['a']) + (f' ~ {t(x["b"])}' if x['b'] and x['b'] != x['a'] else '')
        return x['a'] + (f' ~ {x["b"]}' if x['b'] else '')

    def address_table(self):
        """호칭표 출력용 행: (부르는 사람, 듣는 사람, 호칭, 범위, 메모) — 휴지통 인물 제외."""
        live = {c['id']: c['name'] for c in self.characters()}
        return [(live[x['src']], live[x['dst']], x['term'], self.scope_text(x), x['note']) for x in self.addresses() if x['src'] in live and x['dst'] in live]

    # ------------------------------------------------------------ dialogue list & line archive (3-6)
    def dialogues(self, cid, query='', episode=None, dtype=None):
        """기존 대사 읽기·검색·필터(작가가 입력한 글자 그대로 찾기만 함). episode: 회차 ID, dtype: 대사 유형 키('' = 일반)."""
        _t(query, 200)
        if dtype is not None and not dialogue_types.valid(dtype): raise ValueError('invalid dialogue type')
        rows = self.db.execute('SELECT b.id,b.body,sc.id,sc.heading,e.title,e.id,COALESCE(x.style,\'\') FROM block b JOIN scene sc ON sc.id=b.scene_id JOIN episode e ON e.id=sc.episode_id '
                               'LEFT JOIN block_extra x ON x.id=b.id WHERE b.speaker=? ORDER BY e.position,sc.position,b.position', (cid,)).fetchall()
        q = query.strip(); out = []
        for i, body, s, h, et, eid, st in rows:
            dt = dialogue_types.clean(st)
            if (q and q not in body) or (episode and eid != episode) or (dtype is not None and dt != dtype): continue
            out.append({'block': i, 'body': body, 'scene': s, 'heading': h, 'episode': et, 'episode_id': eid, 'dtype': dt})
        return out

    def block_context(self, block, around=2):
        row = self.db.execute('SELECT scene_id,position FROM block WHERE id=?', (block,)).fetchone()
        if not row: raise ValueError('missing block')
        return [{'block': i, 'speaker': sp, 'body': body, 'current': i == block} for i, sp, body in self.db.execute(
            'SELECT id,speaker,body FROM block WHERE scene_id=? AND position BETWEEN ? AND ? ORDER BY position', (row[0], row[1] - around, row[1] + around))]

    def lines(self, cid):
        return [{'id': i, 'kind': k, 'text': t, 'block': b, 'note': n} for i, k, t, b, n in
                self.db.execute('SELECT id,kind,text,block,note FROM char_line WHERE cid=? ORDER BY kind DESC,position', (cid,))]

    def add_line(self, cid, kind, text, block='', note=''):
        self.profile(cid)
        if kind not in LINE_KINDS: raise ValueError('invalid kind')
        _t(text, 5000, True); _t(note, 2000)
        if block:
            checked_id(block)
            if not self.db.execute('SELECT 1 FROM block WHERE id=?', (block,)).fetchone(): raise ValueError('missing block')
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM char_line WHERE cid=?', (cid,)).fetchone()[0]
        id = uid(); self.db.execute('INSERT INTO char_line VALUES(?,?,?,?,?,?,?,?)', (id, cid, kind, text, block, note, pos, _now())); return id

    def delete_line(self, id, *, confirmed=False):
        """보관 삭제는 원고를 지우지 않는다."""
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('DELETE FROM char_line WHERE id=?', (id,))

    def swap_preview(self, block, new_text):
        row = self.db.execute("SELECT body,kind FROM block WHERE id=?", (block,)).fetchone()
        if not row: raise ValueError('missing block')
        if row[1] != 'dialogue': raise ValueError('not a dialogue')
        _t(new_text, 200_000, True)
        return {'block': block, 'old': row[0], 'new': new_text}

    def swap_line(self, block, new_text, *, approved=False):
        """작가가 미리보기를 보고 승인했을 때만 원고 대사 한 개를 바꾼다. 바꾼 기록 ID를 돌려준다(실행 취소용)."""
        if not approved: raise PermissionError('approval required')
        p = self.swap_preview(block, new_text)
        self.db.execute('UPDATE block SET body=? WHERE id=?', (new_text, block))
        id = uid(); self.db.execute('INSERT INTO line_swap VALUES(?,?,?,?,?,0)', (id, block, p['old'], new_text, _now())); return id

    def undo_swap(self, id):
        row = self.db.execute('SELECT block,old,new,undone FROM line_swap WHERE id=?', (id,)).fetchone()
        if not row or row[3]: raise ValueError('nothing to undo')
        cur = self.db.execute('SELECT body FROM block WHERE id=?', (row[0],)).fetchone()
        if not cur or cur[0] != row[2]: raise ValueError('changed since swap')     # 그 뒤 원고가 바뀌었으면 덮어쓰지 않음
        self.db.execute('UPDATE block SET body=? WHERE id=?', (row[1], row[0])); self.db.execute('UPDATE line_swap SET undone=1 WHERE id=?', (id,))
