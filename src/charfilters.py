"""3-5 저장 필터: 인물 목록 필터 조합에 이름을 붙여 작품 안(암호화)에 저장. 이름 바꾸기·복제·삭제·순서.
기기 설정에는 남기지 않는다. 필터 값은 charsearch.EMPTY_FILTERS의 키·형식만 허용한다."""
import json
from core import uid
import charsearch

MAX_FILTERS = 30
SCHEMA = 'CREATE TABLE IF NOT EXISTS char_filter(id TEXT PRIMARY KEY,name TEXT NOT NULL,data TEXT NOT NULL,position INTEGER NOT NULL)'


def clean_filters(f):
    """검사한 필터 사본. 모르는 키·잘못된 형식은 오류."""
    if not isinstance(f, dict): raise ValueError('invalid filter')
    out = {}
    for k, base in charsearch.EMPTY_FILTERS.items():
        v = f.get(k, base)
        if isinstance(base, list):
            if not isinstance(v, list) or len(v) > 40 or not all(isinstance(x, str) and len(x) <= 40 for x in v): raise ValueError('invalid filter')
        elif k in ('age_min', 'age_max'):
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 1000): raise ValueError('invalid filter')
        elif not isinstance(v, str) or len(v) > 40: raise ValueError('invalid filter')
        out[k] = v
    if set(f) - set(charsearch.EMPTY_FILTERS): raise ValueError('invalid filter')
    return out


class CharFiltersMixin:
    def _charfilters_schema(self):
        self.db.execute(SCHEMA)

    def saved_filters(self):
        out = []
        for i, n, d in self.db.execute('SELECT id,name,data FROM char_filter ORDER BY position'):
            try: out.append({'id': i, 'name': n, 'filters': clean_filters(json.loads(d))})
            except Exception: continue
        return out

    def save_filter(self, name, filters):
        name = (name or '').strip()
        if not name or len(name) > 40 or '\n' in name: raise ValueError('invalid name')
        data = clean_filters(filters)
        with self.edit():
            n = self.db.execute('SELECT COUNT(*) FROM char_filter').fetchone()[0]
            if n >= MAX_FILTERS: raise ValueError('too many')
            if self.db.execute('SELECT 1 FROM char_filter WHERE name=?', (name,)).fetchone(): raise ValueError('duplicate name')
            fid = uid(); self.db.execute('INSERT INTO char_filter VALUES(?,?,?,?)', (fid, name, json.dumps(data, ensure_ascii=False), n + 1))
        return fid

    def update_filter(self, fid, filters):
        data = clean_filters(filters)
        with self.edit():
            if not self.db.execute('UPDATE char_filter SET data=? WHERE id=?', (json.dumps(data, ensure_ascii=False), fid)).rowcount: raise ValueError('missing')

    def rename_filter(self, fid, name):
        name = (name or '').strip()
        if not name or len(name) > 40 or '\n' in name: raise ValueError('invalid name')
        with self.edit():
            if self.db.execute('SELECT 1 FROM char_filter WHERE name=? AND id<>?', (name, fid)).fetchone(): raise ValueError('duplicate name')
            if not self.db.execute('UPDATE char_filter SET name=? WHERE id=?', (name, fid)).rowcount: raise ValueError('missing')

    def duplicate_filter(self, fid):
        row = self.db.execute('SELECT name,data FROM char_filter WHERE id=?', (fid,)).fetchone()
        if not row: raise ValueError('missing')
        names = {n for (n,) in self.db.execute('SELECT name FROM char_filter')}; base = (row[0] + ' 사본')[:40]; name = base; i = 2
        while name in names: name = f'{base[:36]} {i}'; i += 1
        return self.save_filter(name, json.loads(row[1]))

    def delete_filter(self, fid):
        with self.edit():
            self.db.execute('DELETE FROM char_filter WHERE id=?', (fid,))
            for i, (x,) in enumerate(self.db.execute('SELECT id FROM char_filter ORDER BY position').fetchall(), 1): self.db.execute('UPDATE char_filter SET position=? WHERE id=?', (i, x))

    def move_filter(self, fid, delta):
        ids = [x for (x,) in self.db.execute('SELECT id FROM char_filter ORDER BY position')]
        if fid not in ids: raise ValueError('missing')
        i = ids.index(fid); j = i + (1 if delta > 0 else -1)
        if not 0 <= j < len(ids): return
        ids[i], ids[j] = ids[j], ids[i]
        with self.edit():
            for k, x in enumerate(ids, 1): self.db.execute('UPDATE char_filter SET position=? WHERE id=?', (k, x))
