"""관계도 데이터 (3-7 요약, 12-9 v1.11, 13-4 v1.22).

Stored inside the work vault (synced work data). Node/edge attributes are only what the
user sets; relationships are never inferred or generated. Removing a node removes it from
the map only; characters and manuscripts are never deleted from here.
"""
import json, math
from core import uid, checked_id

NODE_STYLES = ('polaroid', 'production_file', 'character_card', 'circle', 'name_label', 'expanded')
NODE_STYLE_NAMES = dict(zip(NODE_STYLES, ('폴라로이드형', '제작 파일형', '인물 카드형', '원형', '이름 라벨형', '정보 확장형')))
LINE_STYLES = ('straight', 'arrow', 'double_arrow', 'dotted', 'curve', 'zigzag', 'wave_arrow', 'double_wave_arrow')
LINE_STYLE_NAMES = dict(zip(LINE_STYLES, ('직선', '단방향 화살표', '양방향 화살표', '점선', '곡선', '지그재그', '물결 화살표', '이중 물결 화살표')))
ICONS = ('heart', 'family', 'friends', 'briefcase', 'handshake', 'shield', 'star', 'competition', 'conflict', 'breakup', 'lock', 'other', 'flame')
ICON_NAMES = dict(zip(ICONS, ('연애', '가족', '친구', '직장', '협력', '보호', '존경', '경쟁', '갈등', '이별', '비밀', '기타', '증오')))
MAP_KINDS = ('전체', '중심', '가족', '연애', '조직', '세력', '회차', '시기', '사용자 정의')   # 3-7 종류 9
SIZES = {'small': 0.8, 'medium': 1.0, 'large': 1.3}
BACKGROUNDS = ('dots', 'plain')
LABEL_SHAPES = ('rounded', 'capsule', 'text')

SCHEMA = '''CREATE TABLE IF NOT EXISTS rel_map(id TEXT PRIMARY KEY,title TEXT NOT NULL,kind TEXT NOT NULL,data TEXT NOT NULL,position INTEGER NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS rel_node(map_id TEXT NOT NULL REFERENCES rel_map(id),cid TEXT NOT NULL REFERENCES character(id),x REAL NOT NULL,y REAL NOT NULL,data TEXT NOT NULL,PRIMARY KEY(map_id,cid));
CREATE TABLE IF NOT EXISTS rel_edge(id TEXT PRIMARY KEY,map_id TEXT NOT NULL REFERENCES rel_map(id),a TEXT NOT NULL REFERENCES character(id),b TEXT NOT NULL REFERENCES character(id),data TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);'''


def _finite(*v):
    return all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) for n in v)


def _hex(c):
    return isinstance(c, str) and len(c) == 7 and c[0] == '#' and all(x in '0123456789abcdefABCDEF' for x in c[1:])


def clean_node(d):
    out = {'style': d.get('style', 'polaroid'), 'size': d.get('size', 'medium'), 'scale': d.get('scale', 1.0),
           'color': d.get('color', ''), 'locked': bool(d.get('locked', False)), 'memo': str(d.get('memo', ''))}
    if out['style'] not in NODE_STYLES or out['size'] not in SIZES or not _finite(out['scale']) or not 0.3 <= out['scale'] <= 4: raise ValueError('invalid node')
    if out['color'] and not _hex(out['color']): raise ValueError('invalid colour')
    return out


def clean_edge(d):
    out = {'line': d.get('line', 'straight'), 'icon': d.get('icon', ''), 'show_icon': bool(d.get('show_icon', True)),
           'label': str(d.get('label', '')), 'label_shape': d.get('label_shape', 'rounded'), 'color': d.get('color', '#A1A77B'),
           'width': d.get('width', 2.5), 'curvature': d.get('curvature', 0.0), 'reverse': bool(d.get('reverse', False)),
           'secret': bool(d.get('secret', False)), 'memo': str(d.get('memo', ''))}
    if out['line'] not in LINE_STYLES or (out['icon'] and out['icon'] not in ICONS) or out['label_shape'] not in LABEL_SHAPES: raise ValueError('invalid edge')
    if not _hex(out['color']) or not _finite(out['width'], out['curvature']) or not 0.5 <= out['width'] <= 12 or not -1 <= out['curvature'] <= 1: raise ValueError('invalid edge value')
    return out


class RelMapMixin:
    def _relmap_schema(self):
        self.db.executescript(SCHEMA)

    def rel_maps(self):
        return [{'id': i, 'title': t, 'kind': k, 'data': json.loads(d)} for i, t, k, d in
                self.db.execute('SELECT id,title,kind,data FROM rel_map WHERE deleted=0 ORDER BY position')]

    def add_rel_map(self, title, kind='전체', background='dots'):
        if not isinstance(title, str) or not title.strip() or kind not in MAP_KINDS or background not in BACKGROUNDS: raise ValueError('invalid map')
        id = uid()
        self.db.execute('INSERT INTO rel_map VALUES(?,?,?,?,(SELECT COALESCE(MAX(position),0)+1 FROM rel_map),0)', (id, title, kind, json.dumps({'background': background})))
        return id

    def update_rel_map(self, id, title=None, background=None):
        row = self.db.execute('SELECT data FROM rel_map WHERE id=? AND deleted=0', (id,)).fetchone()
        if not row: raise ValueError('missing map')
        d = json.loads(row[0])
        if background is not None:
            if background not in BACKGROUNDS: raise ValueError('invalid background')
            d['background'] = background
        with self.edit():
            if title is not None:
                if not title.strip(): raise ValueError('empty title')
                self.db.execute('UPDATE rel_map SET title=? WHERE id=?', (title, id))
            self.db.execute('UPDATE rel_map SET data=? WHERE id=?', (json.dumps(d), id))

    def trash_rel_map(self, id, *, confirmed=False, deleted=True):
        """관계도 삭제 시 인물/원고 유지 (3-7). Soft delete only."""
        if not confirmed: raise ValueError('confirmation required')
        if self.db.execute('UPDATE rel_map SET deleted=? WHERE id=?', (int(deleted), id)).rowcount != 1: raise ValueError('missing map')

    def duplicate_rel_map(self, id):
        m = next((x for x in self.rel_maps() if x['id'] == id), None)
        if not m: raise ValueError('missing map')
        with self.edit():
            new = self.add_rel_map(m['title'] + ' - 복제본', m['kind'], m['data'].get('background', 'dots'))
            for cid, x, y, d in self.db.execute('SELECT cid,x,y,data FROM rel_node WHERE map_id=?', (id,)).fetchall():
                self.db.execute('INSERT INTO rel_node VALUES(?,?,?,?,?)', (new, cid, x, y, d))
            for a, b, d in self.db.execute('SELECT a,b,data FROM rel_edge WHERE map_id=? AND deleted=0', (id,)).fetchall():
                self.db.execute('INSERT INTO rel_edge VALUES(?,?,?,?,?,0)', (uid(), new, a, b, d))
        return new

    def nodes(self, map_id):
        return [{'cid': c, 'x': x, 'y': y, **json.loads(d)} for c, x, y, d in
                self.db.execute('SELECT cid,x,y,data FROM rel_node WHERE map_id=?', (map_id,))]

    def add_node(self, map_id, cid, x=0.0, y=0.0, **style):
        checked_id(cid)
        if not self.db.execute('SELECT 1 FROM character WHERE id=?', (cid,)).fetchone(): raise ValueError('missing character')
        if not _finite(x, y): raise ValueError('invalid position')
        if self.db.execute('SELECT 1 FROM rel_node WHERE map_id=? AND cid=?', (map_id, cid)).fetchone(): raise ValueError('already on map')
        if not self.db.execute('SELECT 1 FROM rel_map WHERE id=? AND deleted=0', (map_id,)).fetchone(): raise ValueError('missing map')
        self.db.execute('INSERT INTO rel_node VALUES(?,?,?,?,?)', (map_id, cid, float(x), float(y), json.dumps(clean_node(style))))

    def move_node(self, map_id, cid, x, y):
        if not _finite(x, y): raise ValueError('invalid position')
        if self.db.execute('UPDATE rel_node SET x=?,y=? WHERE map_id=? AND cid=?', (float(x), float(y), map_id, cid)).rowcount != 1: raise ValueError('missing node')

    def style_node(self, map_id, cid, **changes):
        row = self.db.execute('SELECT data FROM rel_node WHERE map_id=? AND cid=?', (map_id, cid)).fetchone()
        if not row: raise ValueError('missing node')
        d = json.loads(row[0]); d.update(changes)
        self.db.execute('UPDATE rel_node SET data=? WHERE map_id=? AND cid=?', (json.dumps(clean_node(d)), map_id, cid))

    def remove_node(self, map_id, cid, *, confirmed=False):
        """노드 제거는 화면(관계도)에서만. 연결된 선은 휴지통으로 이동 (복원 가능)."""
        if not confirmed: raise ValueError('confirmation required')
        with self.edit():
            self.db.execute('UPDATE rel_edge SET deleted=1 WHERE map_id=? AND (a=? OR b=?)', (map_id, cid, cid))
            self.db.execute('DELETE FROM rel_node WHERE map_id=? AND cid=?', (map_id, cid))

    def edges(self, map_id, include_secret=True):
        out = [{'id': i, 'a': a, 'b': b, **json.loads(d)} for i, a, b, d in
               self.db.execute('SELECT id,a,b,data FROM rel_edge WHERE map_id=? AND deleted=0', (map_id,))]
        return out if include_secret else [e for e in out if not e['secret']]

    def add_edge(self, map_id, a, b, **attrs):
        if a == b: raise ValueError('self relation')
        nodes = {n['cid'] for n in self.nodes(map_id)}
        if a not in nodes or b not in nodes: raise ValueError('both characters must be on the map')
        id = uid()
        self.db.execute('INSERT INTO rel_edge VALUES(?,?,?,?,?,0)', (id, map_id, a, b, json.dumps(clean_edge(attrs))))
        return id

    def update_edge(self, id, **changes):
        row = self.db.execute('SELECT data FROM rel_edge WHERE id=? AND deleted=0', (id,)).fetchone()
        if not row: raise ValueError('missing edge')
        d = json.loads(row[0]); d.update(changes)
        self.db.execute('UPDATE rel_edge SET data=? WHERE id=?', (json.dumps(clean_edge(d)), id))

    def trash_edge(self, id, *, confirmed=False, deleted=True):
        if not confirmed: raise ValueError('confirmation required')
        if self.db.execute('UPDATE rel_edge SET deleted=? WHERE id=?', (int(deleted), id)).rowcount != 1: raise ValueError('missing edge')
