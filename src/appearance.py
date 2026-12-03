"""3-8 출연 현황표·등장 방식 (작가가 직접 지정, 지문 의미 분석·등장 추론 없음).

등장 방식 10: 직접 대사 있음(원고 화자에서 자동 집계) / 직접 대사 없음·목소리·전화·통신·회상·사진·영상·상상·언급·사용자 정의(수동)
/ 예정(씬 정보의 예정 등장인물). '언급'과 '예정'은 실제 등장으로 세지 않는다.
목소리·전화·회상·상상은 그 인물 대사의 대사 유형(작가가 지정한 V.O.·O.S.·전화·회상·상상 등)에서도 표시한다(원고에 적힌 지정만 사용)."""
from core import checked_id

MANUAL = (('silent', '직접 대사 없음'), ('voice', '목소리'), ('phone', '전화·통신'), ('flashback', '회상'), ('photo', '사진·영상'),
          ('imagine', '상상'), ('mention', '언급'), ('custom', '사용자 정의'))
MODES = (('direct', '직접 대사'),) + MANUAL + (('planned', '예정'),)
NAMES = dict(MODES)
SHORT = {'direct': '대', 'silent': '무', 'voice': '목', 'phone': '전', 'flashback': '회', 'photo': '사', 'imagine': '상', 'mention': '언', 'custom': '기', 'planned': '예'}
NOT_ACTUAL = ('mention', 'planned')
DTYPE_MODE = {'vo': 'voice', 'os': 'voice', 'narr': 'voice', 'phone': 'phone', 'text': 'phone', 'broadcast': 'photo', 'flash': 'flashback', 'imagine': 'imagine'}
SCHEMA = 'CREATE TABLE IF NOT EXISTS scene_appearance(scene_id TEXT NOT NULL REFERENCES scene(id),cid TEXT NOT NULL REFERENCES character(id),mode TEXT NOT NULL,note TEXT NOT NULL DEFAULT \'\',PRIMARY KEY(scene_id,cid,mode))'


def _schema(w): w.db.execute(SCHEMA)


def set_modes(w, scene, cid, modes, note=''):
    """그 씬에서 그 인물의 수동 등장 방식을 통째로 바꾼다(직접 대사·예정은 여기서 바꾸지 않음)."""
    checked_id(scene); checked_id(cid); _schema(w)
    if any(m not in dict(MANUAL) for m in modes) or len(note) > 200: raise ValueError('invalid appearance')
    if not w.db.execute('SELECT 1 FROM scene WHERE id=?', (scene,)).fetchone() or not w.db.execute('SELECT 1 FROM character WHERE id=?', (cid,)).fetchone():
        raise ValueError('missing scene or character')
    with w.edit():
        w.db.execute('DELETE FROM scene_appearance WHERE scene_id=? AND cid=?', (scene, cid))
        for m in dict.fromkeys(modes): w.db.execute('INSERT INTO scene_appearance VALUES(?,?,?,?)', (scene, cid, m, note if m == 'custom' else ''))


def scene_cells(w, scene):
    """{cid: {'lines': 대사 수, 'modes': set(방식 키), 'note': 사용자 정의 메모}}"""
    _schema(w); out = {}
    for _bid, kind, cid, _label, _body, style in w.blocks(scene):
        if kind != 'dialogue' or not cid: continue
        c = out.setdefault(cid, {'lines': 0, 'modes': set(), 'note': ''}); c['lines'] += 1; c['modes'].add('direct')
        if style in DTYPE_MODE: c['modes'].add(DTYPE_MODE[style])
    for cid, mode, note in w.db.execute('SELECT cid,mode,note FROM scene_appearance WHERE scene_id=?', (scene,)):
        c = out.setdefault(cid, {'lines': 0, 'modes': set(), 'note': ''}); c['modes'].add(mode)
        if mode == 'custom': c['note'] = note
    meta = w.db.execute('SELECT 1 FROM scene WHERE id=?', (scene,)).fetchone() and w.scene_meta(scene) or {}
    for cid in meta.get('planned', []) or []:
        out.setdefault(cid, {'lines': 0, 'modes': set(), 'note': ''})['modes'].add('planned')
    return out


def actual(cell):
    return bool(cell['modes'] - set(NOT_ACTUAL))


def table(w, episode=None):
    """출연 현황표. episode가 없으면 열=회차, 있으면 열=그 회차의 씬.
    반환 {'cols': [(id, 이름)], 'rows': [{'cid','name','role','cells': {col: {'lines','modes'}}, 'actual_cols', 'lines'}]}"""
    eps = w.episodes()
    if episode:
        cols = [(s['id'], s['heading']) for s in w.scenes(episode)]; groups = {s: [s] for s, _ in cols}
    else:
        cols = [(e['id'], e['title']) for e in eps]; groups = {e['id']: [s['id'] for s in w.scenes(e['id'])] for e in eps}
    chars = {c['id']: c for c in w.characters(include_deleted=True)}
    cells = {}
    for col, scenes in groups.items():
        for s in scenes:
            for cid, c in scene_cells(w, s).items():
                d = cells.setdefault(cid, {}).setdefault(col, {'lines': 0, 'modes': set()}); d['lines'] += c['lines']; d['modes'] |= c['modes']
    rows = []
    for cid, per in cells.items():
        if cid not in chars: continue
        c = chars[cid]
        rows.append({'cid': cid, 'name': c['name'] + (' (휴지통)' if c['deleted'] else ''), 'role': c['role'], 'cells': per,
                     'actual_cols': sum(1 for x in per.values() if actual(x)), 'lines': sum(x['lines'] for x in per.values())})
    for c in w.characters():
        if c['id'] not in cells: rows.append({'cid': c['id'], 'name': c['name'], 'role': c['role'], 'cells': {}, 'actual_cols': 0, 'lines': 0})
    rows.sort(key=lambda r: (-r['actual_cols'], -r['lines'], r['name']))
    return {'cols': cols, 'rows': rows}


def cell_text(cell):
    if not cell: return ''
    parts = [f"대{cell['lines']}" if 'direct' in cell['modes'] else '']
    parts += [SHORT[m] for m, _ in MODES[1:] if m in cell['modes']]
    return '·'.join(p for p in parts if p)


def planned_missing(w):
    """예정했지만 실제로 등장하지 않은 (씬, 인물) — 실제 등장은 언급·예정을 뺀 방식."""
    out = []
    for e in w.episodes():
        for s in w.scenes(e['id']):
            for cid, c in scene_cells(w, s['id']).items():
                if 'planned' in c['modes'] and not actual(c): out.append((e['title'], s['heading'], s['id'], cid))
    return out
