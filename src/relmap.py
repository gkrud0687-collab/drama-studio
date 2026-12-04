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

# 3-7 관계 유형 40 (대분류 6 → 소분류). 작가가 직접 고른다(추론 없음). 목록에 없으면 직접 입력.
REL_TYPES = (('가족', ('부모자녀', '형제', '조부모', '친척', '계가족', '입양', '인척', '기타 가족')),
             ('연애', ('연인', '배우자', '약혼', '짝사랑', '전 연인', '전 배우자', '계약 관계', '삼각관계')),
             ('사회', ('친구', '지인', '동료', '상사', '부하', '스승·제자', '고용', '거래')),
             ('긍정', ('신뢰', '존경', '보호', '조력', '동맹')),
             ('부정', ('적대', '라이벌', '질투', '증오', '배신', '복수', '의심')),
             ('특수', ('비밀', '공범', '관심', '기타')))
REL_MAJORS = tuple(k for k, _ in REL_TYPES)
TRUTH = (('public', '공개 관계'), ('actual', '실제 관계(숨김)'), ('disguise', '위장 관계'))
STATES = (('confirmed', '확정'), ('planned', '예정'))
LAYOUTS = (('balanced', '균형(원형)'), ('center', '중심 인물'), ('hierarchy', '계층'), ('grid', '격자'))
TEXT_MAX = 2000
EDGE_HIST_MAX = 30

SCHEMA = '''CREATE TABLE IF NOT EXISTS rel_map(id TEXT PRIMARY KEY,title TEXT NOT NULL,kind TEXT NOT NULL,data TEXT NOT NULL,position INTEGER NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS rel_node(map_id TEXT NOT NULL REFERENCES rel_map(id),cid TEXT NOT NULL REFERENCES character(id),x REAL NOT NULL,y REAL NOT NULL,data TEXT NOT NULL,PRIMARY KEY(map_id,cid));
CREATE TABLE IF NOT EXISTS rel_edge(id TEXT PRIMARY KEY,map_id TEXT NOT NULL REFERENCES rel_map(id),a TEXT NOT NULL REFERENCES character(id),b TEXT NOT NULL REFERENCES character(id),data TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS rel_group(id TEXT PRIMARY KEY,map_id TEXT NOT NULL REFERENCES rel_map(id),data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rel_preset(id TEXT PRIMARY KEY,name TEXT NOT NULL,data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rel_edge_hist(edge_id TEXT NOT NULL REFERENCES rel_edge(id),at TEXT NOT NULL,data TEXT NOT NULL);'''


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
    # 3-7 관계 정보 (모두 작가 직접 입력)
    info = {'rtype': d.get('rtype', ''), 'rsub': str(d.get('rsub', '')), 'mutual': bool(d.get('mutual', False)),
            'state': d.get('state', 'confirmed'), 'truth': d.get('truth', 'public'),
            'desc': str(d.get('desc', '')), 'emotion': str(d.get('emotion', '')), 'intimacy': d.get('intimacy'), 'trust': d.get('trust'),
            'start': str(d.get('start', '')), 'end': str(d.get('end', '')), 'event': str(d.get('event', '')), 'reveal': str(d.get('reveal', '')),
            'episodes': list(d.get('episodes') or []), 'scenes': list(d.get('scenes') or [])}
    if info['rtype'] and info['rtype'] not in REL_MAJORS: raise ValueError('invalid relation type')
    if info['state'] not in dict(STATES) or info['truth'] not in dict(TRUTH): raise ValueError('invalid relation state')
    for k in ('intimacy', 'trust'):
        v = info[k]
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 10): raise ValueError('invalid scale')
    for k in ('rsub', 'desc', 'emotion', 'start', 'end', 'event', 'reveal', 'label', 'memo'):
        if len((info.get(k) if k in info else out[k])) > TEXT_MAX: raise ValueError('text too long')
    for k in ('episodes', 'scenes'):
        if len(info[k]) > 200: raise ValueError('too many links')
        info[k] = [checked_id(x) for x in info[k]]
    out.update(info)
    return out


# 3-7 노드 표시 항목 (작가가 고른 프로필 칸만 보여 줌; 직함 전용 칸은 아직 없음)
NODE_FIELDS = (('role', '역할', 'A:역할'), ('narrative', '서사 역할', 'H:서사 역할'), ('gender', '성별', 'A:성별'), ('age', '나이', 'A:나이'),
               ('job', '직업', 'C:직업'), ('org', '조직', 'C:조직'), ('family', '가족', 'F:가족'), ('alive', '생존 상태', 'J:생존 상태'),
               ('intro', '한 줄 소개', 'A:한 줄 소개'), ('memo', '관계도 메모', None))
NODE_NAMES = (('name', '본명'), ('display', '표시명'), ('short', '약칭'))
NODE_FIELD_KEYS = tuple(k for k, _, _ in NODE_FIELDS)


def clean_node_fields(v):
    return [x for x in dict.fromkeys(v if isinstance(v, list) else []) if x in NODE_FIELD_KEYS]


def node_name(name, profile, basis='name'):
    """노드 이름 기준: 본명/표시명/약칭 (비어 있으면 본명)."""
    key = {'display': 'A:표시명', 'short': 'A:약칭'}.get(basis)
    return ((profile.get(key) or '').strip() if key else '') or name


def node_sub(profile, node, fields):
    """노드 둘째 줄: 고른 항목 값(빈 값은 건너뜀, 한 줄 소개 제외). 반환 (둘째 줄, 소개)."""
    vals = []
    for k, _n, pk in NODE_FIELDS:
        if k not in fields or k == 'intro': continue
        v = (node.get('memo') if k == 'memo' else profile.get(pk)) or ''
        v = ' '.join(str(v).split())
        if v: vals.append(v)
    return ' · '.join(vals), ((profile.get('A:한 줄 소개') or '').strip() if 'intro' in fields else '')


GROUP_MAX = 50
PRESET_KEYS = ('line', 'icon', 'show_icon', 'label_shape', 'color', 'width', 'curvature')


def clean_group(d):
    """그룹 영역 (3-7·12-9): 반투명 배경·점선 테두리. 이름·색·위치·크기·잠금·접기. 인물은 영역 안에 놓인 노드로 센다."""
    out = {'name': str(d.get('name', '')).strip()[:60] or '그룹', 'color': d.get('color', '#A1A77B'), 'x': d.get('x', 0.0), 'y': d.get('y', 0.0),
           'w': d.get('w', 420.0), 'h': d.get('h', 300.0), 'locked': bool(d.get('locked', False)), 'collapsed': bool(d.get('collapsed', False))}
    if not _hex(out['color']) or not _finite(out['x'], out['y'], out['w'], out['h']) or not (80 <= out['w'] <= 6000 and 60 <= out['h'] <= 6000):
        raise ValueError('invalid group')
    return out


def group_members(group, nodes):
    """그룹 영역 안에 중심이 있는 노드 cid (여러 그룹에 동시에 속할 수 있음)."""
    g = group
    return [n['cid'] for n in nodes if g['x'] <= n['x'] <= g['x'] + g['w'] and g['y'] <= n['y'] <= g['y'] + g['h']]


def edge_summary(e):
    """이력 목록용 한 줄 요약 (관계 데이터만)."""
    parts = [x for x in (e.get('rtype'), e.get('rsub'), e.get('label')) if x]
    parts.append(dict(STATES)[e.get('state', 'confirmed')]); parts.append(dict(TRUTH)[e.get('truth', 'public')])
    for k, n in (('intimacy', '친밀도'), ('trust', '신뢰')):
        if e.get(k) is not None: parts.append(f'{n} {e[k]}')
    return ' · '.join(parts)


def filter_map(nodes, edges, chars, f):
    """보기 필터 (3-7): 등록된 관계만 대상. 반환 (보일 노드 cid 집합, 보일 선 id 집합).
    nodes: [cid], edges: [edge dict], chars: {cid: {'name', 'role', 'deleted'}}, f: 필터 dict."""
    f = f or {}
    q = (f.get('text') or '').strip().lower(); roles = set(f.get('roles') or []); majors = set(f.get('types') or [])
    ep = f.get('episode') or ''
    vis_e = set()
    for e in edges:
        if majors and e.get('rtype') not in majors: continue
        if not f.get('show_secret', True) and (e.get('secret') or e.get('truth') in ('actual', 'disguise')): continue
        if not f.get('show_planned', True) and e.get('state') == 'planned': continue
        if ep and ep not in (e.get('episodes') or []): continue
        vis_e.add(e['id'])
    linked = {c for e in edges if e['id'] in vis_e for c in (e['a'], e['b'])}
    vis_n = set()
    for cid in nodes:
        c = chars.get(cid, {})
        if q and q not in (c.get('name') or '').lower(): continue
        if roles and c.get('role') not in roles: continue
        if f.get('only_unlinked') and cid in {x for e in edges for x in (e['a'], e['b'])}: continue
        if (majors or ep) and not f.get('only_unlinked') and cid not in linked: continue
        vis_n.add(cid)
    vis_e = {e['id'] for e in edges if e['id'] in vis_e and e['a'] in vis_n and e['b'] in vis_n}
    return vis_n, vis_e


def auto_layout(nodes, edges, mode, center=None, gap=260):
    """자동 배치 (3-7): 잠긴 노드는 그대로. nodes: [{'cid','x','y','locked'}]. 반환 {cid: (x, y)} (움직일 노드만).
    관계 데이터는 바꾸지 않고 화면 위치만 계산한다."""
    free = [n['cid'] for n in nodes if not n.get('locked')]
    if not free: return {}
    deg = {n['cid']: 0 for n in nodes}
    for e in edges:
        for c in (e['a'], e['b']):
            if c in deg: deg[c] += 1
    order = sorted(free, key=lambda c: (-deg[c], c))
    cx = sum(n['x'] for n in nodes) / len(nodes); cy = sum(n['y'] for n in nodes) / len(nodes)
    out = {}
    if mode == 'grid':
        cols = max(1, math.ceil(math.sqrt(len(order))))
        for i, c in enumerate(order): out[c] = (cx + (i % cols - (cols - 1) / 2) * gap, cy + (i // cols - (len(order) - 1) // cols / 2) * gap * 0.8)
        return out
    if mode == 'balanced':
        r = max(gap, gap * len(order) / (2 * math.pi))
        for i, c in enumerate(order):
            a = 2 * math.pi * i / len(order) - math.pi / 2; out[c] = (cx + r * math.cos(a), cy + r * math.sin(a))
        return out
    root = center if center in deg else max(deg, key=lambda c: (deg[c], c))
    adj = {c: set() for c in deg}
    for e in edges:
        if e['a'] in adj and e['b'] in adj: adj[e['a']].add(e['b']); adj[e['b']].add(e['a'])
    level = {root: 0}; queue = [root]
    while queue:
        c = queue.pop(0)
        for n in sorted(adj[c]):
            if n not in level: level[n] = level[c] + 1; queue.append(n)
    far = max(level.values()) + 1
    for c in deg: level.setdefault(c, far)
    rings = {}
    for c in sorted(deg, key=lambda c: (level[c], -deg[c], c)): rings.setdefault(level[c], []).append(c)
    rootpos = next(((n['x'], n['y']) for n in nodes if n['cid'] == root), (cx, cy))
    for lv, cs in rings.items():
        for i, c in enumerate(cs):
            if c not in free: continue
            if mode == 'hierarchy':
                out[c] = (rootpos[0] + (i - (len(cs) - 1) / 2) * gap, rootpos[1] + lv * gap * 0.75)
            elif lv == 0:
                out[c] = rootpos
            else:
                a = 2 * math.pi * i / len(cs) - math.pi / 2; r = gap * lv
                out[c] = (rootpos[0] + r * math.cos(a), rootpos[1] + r * math.sin(a))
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
            for (d,) in self.db.execute('SELECT data FROM rel_group WHERE map_id=?', (id,)).fetchall():
                self.db.execute('INSERT INTO rel_group VALUES(?,?,?)', (uid(), new, d))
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
        out = [{'id': i, 'a': a, 'b': b, **clean_edge(json.loads(d))} for i, a, b, d in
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
        d = json.loads(row[0]); new = clean_edge({**d, **changes})
        if new == clean_edge(d): return
        from datetime import datetime
        with self.edit():
            self.db.execute('INSERT INTO rel_edge_hist VALUES(?,?,?)', (id, datetime.now().isoformat(timespec='seconds'), row[0]))
            keep = [r[0] for r in self.db.execute('SELECT rowid FROM rel_edge_hist WHERE edge_id=? ORDER BY rowid DESC', (id,)).fetchall()[EDGE_HIST_MAX:]]
            for r in keep: self.db.execute('DELETE FROM rel_edge_hist WHERE rowid=?', (r,))
            self.db.execute('UPDATE rel_edge SET data=? WHERE id=?', (json.dumps(new), id))

    def edge_history(self, id):
        """관계 수정 이력 (최근 것부터, 최대 30). [{'n', 'at', 'data'}]"""
        return [{'n': r, 'at': at, 'data': clean_edge(json.loads(d))} for r, at, d in
                self.db.execute('SELECT rowid,at,data FROM rel_edge_hist WHERE edge_id=? ORDER BY rowid DESC', (id,))]

    def restore_edge(self, id, n):
        """이력의 한 시점으로 되돌린다(현재 값은 다시 이력에 남음)."""
        row = self.db.execute('SELECT data FROM rel_edge_hist WHERE edge_id=? AND rowid=?', (id, n)).fetchone()
        if not row: raise ValueError('missing history')
        self.update_edge(id, **json.loads(row[0]))

    # ---------------------------------------------------------------- 그룹 영역·디자인 프리셋 (3-7·12-9)
    def groups(self, map_id):
        return [{'id': i, **clean_group(json.loads(d))} for i, d in self.db.execute('SELECT id,data FROM rel_group WHERE map_id=? ORDER BY rowid', (map_id,))]

    def add_group(self, map_id, **d):
        if not self.db.execute('SELECT 1 FROM rel_map WHERE id=? AND deleted=0', (map_id,)).fetchone(): raise ValueError('missing map')
        if self.db.execute('SELECT COUNT(*) FROM rel_group WHERE map_id=?', (map_id,)).fetchone()[0] >= GROUP_MAX: raise ValueError('too many groups')
        id = uid(); self.db.execute('INSERT INTO rel_group VALUES(?,?,?)', (id, map_id, json.dumps(clean_group(d)))); return id

    def update_group(self, id, **changes):
        row = self.db.execute('SELECT data FROM rel_group WHERE id=?', (id,)).fetchone()
        if not row: raise ValueError('missing group')
        self.db.execute('UPDATE rel_group SET data=? WHERE id=?', (json.dumps(clean_group({**json.loads(row[0]), **changes})), id))

    def delete_group(self, id, *, confirmed=False):
        """그룹 영역만 지운다. 안에 있던 인물·노드·관계는 그대로."""
        if not confirmed: raise ValueError('confirmation required')
        if self.db.execute('DELETE FROM rel_group WHERE id=?', (id,)).rowcount != 1: raise ValueError('missing group')

    def rel_presets(self):
        return [{'id': i, 'name': n, 'data': json.loads(d)} for i, n, d in self.db.execute('SELECT id,name,data FROM rel_preset ORDER BY name')]

    def save_rel_preset(self, name, edge):
        """관계선 디자인(선 종류·아이콘·라벨 모양·색·굵기·곡률)만 저장한다. 관계 내용은 넣지 않는다."""
        name = (name or '').strip()
        if not name or len(name) > 40: raise ValueError('invalid preset name')
        d = {k: clean_edge(edge)[k] for k in PRESET_KEYS}
        if self.db.execute('SELECT COUNT(*) FROM rel_preset').fetchone()[0] >= 50: raise ValueError('too many presets')
        id = uid(); self.db.execute('INSERT INTO rel_preset VALUES(?,?,?)', (id, name, json.dumps(d))); return id

    def apply_rel_preset(self, preset_id, edge_ids):
        row = self.db.execute('SELECT data FROM rel_preset WHERE id=?', (preset_id,)).fetchone()
        if not row: raise ValueError('missing preset')
        d = json.loads(row[0])
        with self.edit():
            for e in edge_ids: self.update_edge(e, **{k: d[k] for k in PRESET_KEYS if k in d})

    def delete_rel_preset(self, preset_id):
        if self.db.execute('DELETE FROM rel_preset WHERE id=?', (preset_id,)).rowcount != 1: raise ValueError('missing preset')

    def move_nodes(self, map_id, positions):
        """여러 노드 위치를 한 번에 (자동 배치 확정). 잠긴 노드는 건너뛴다. 이전 위치를 돌려줘 되돌릴 수 있게 한다."""
        old = {}
        with self.edit():
            for n in self.nodes(map_id):
                if n['cid'] in positions and not n.get('locked'):
                    x, y = positions[n['cid']]; old[n['cid']] = (n['x'], n['y']); self.move_node(map_id, n['cid'], x, y)
        return old

    def trash_edge(self, id, *, confirmed=False, deleted=True):
        if not confirmed: raise ValueError('confirmation required')
        if self.db.execute('UPDATE rel_edge SET deleted=? WHERE id=?', (int(deleted), id)).rowcount != 1: raise ValueError('missing edge')


# ------------------------------------------------------------ 정렬·간격·스냅 (3-7)
GRIDS = (10, 20, 40)
ALIGNS = (('left', '왼쪽 맞춤'), ('hcenter', '가로 가운데 맞춤'), ('right', '오른쪽 맞춤'), ('top', '위쪽 맞춤'), ('vcenter', '세로 가운데 맞춤'), ('bottom', '아래쪽 맞춤'))


def snap(v, grid):
    """격자에 맞춘 값. grid가 0이면 그대로."""
    return float(round(v / grid) * grid) if grid else float(v)


def align(nodes, mode):
    """선택 노드 정렬. nodes: [{'cid','x','y','locked'}] (노드 기준점 좌표). 잠긴 노드는 움직이지 않고 기준으로만 쓴다.
    반환 {cid: (x, y)} — 움직일 노드만."""
    if mode not in dict(ALIGNS) or len(nodes) < 2: return {}
    xs = [n['x'] for n in nodes]; ys = [n['y'] for n in nodes]
    tx = {'left': min(xs), 'right': max(xs), 'hcenter': (min(xs) + max(xs)) / 2}.get(mode)
    ty = {'top': min(ys), 'bottom': max(ys), 'vcenter': (min(ys) + max(ys)) / 2}.get(mode)
    out = {}
    for n in nodes:
        if n.get('locked'): continue
        p = (tx if tx is not None else n['x'], ty if ty is not None else n['y'])
        if p != (n['x'], n['y']): out[n['cid']] = (float(p[0]), float(p[1]))
    return out


def distribute(nodes, axis):
    """선택 노드 간격을 고르게: 양 끝 노드는 그대로, 사이 노드만 같은 간격으로. 잠긴 노드는 그대로(간격 계산에는 포함)."""
    if axis not in ('h', 'v') or len(nodes) < 3: return {}
    k = 'x' if axis == 'h' else 'y'
    ns = sorted(nodes, key=lambda n: (n[k], n['cid'])); a, b = ns[0][k], ns[-1][k]; step = (b - a) / (len(ns) - 1)
    out = {}
    for i, n in enumerate(ns[1:-1], 1):
        if n.get('locked'): continue
        v = a + step * i
        if abs(v - n[k]) > 1e-9: out[n['cid']] = (float(v), float(n['y'])) if axis == 'h' else (float(n['x']), float(v))
    return out
