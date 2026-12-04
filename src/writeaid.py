"""10 집필 보조 (읽기 전용 집계 + 북마크·러닝타임 설정).

모든 수치는 원고에 적힌 화자·글자와 작가가 직접 입력한 씬 정보·설정 자료에서 센다.
문체·감정·말투 분석, 단어 빈도, 추천, 키 입력·행동 기록은 하지 않는다.
예상 러닝타임은 '대사 글자 수 ÷ 작가가 정한 분당 글자 수 + 작가가 정한 지문·장면 시간'이며, 값을 정하지 않으면 산정하지 않는다(실제 상영 시간 아님).
"""
import json
from core import checked_id, uid
from works import now

RUNTIME_FLAG = 'runtime_cfg'
BOOKMARK_MAX = 300
SCHEMA = ('CREATE TABLE IF NOT EXISTS bookmark(id TEXT PRIMARY KEY,scene_id TEXT NOT NULL,pos INTEGER NOT NULL DEFAULT 0,'
          "label TEXT NOT NULL DEFAULT '',created TEXT NOT NULL)")


def _order(w, episode=None):
    """[(회차 dict, 씬 dict)] 원고 순서."""
    out = []
    for e in w.episodes():
        if episode and e['id'] != episode: continue
        for s in w.scenes(e['id']): out.append((e, s))
    return out


def _nospace(t):
    return sum(1 for c in t if not c.isspace())


def line_stats(w, episode=None):
    """인물별 대사 수·글자 수(공백 포함/제외)·등장 씬 수·대사 비중(%, 공백 제외 글자 기준).
    화자 ID가 없는 대사(직접 적은 이름)는 '미등록'으로 따로 센다."""
    names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
    rows = {}
    for e, s in _order(w, episode):
        for _bid, kind, cid, label, body, _style in w.blocks(s['id']):
            if kind != 'dialogue': continue
            key = cid or 'label:' + (label or '').strip()
            r = rows.setdefault(key, {'key': key, 'cid': cid, 'name': names.get(cid, label) if cid else (label or '').strip(), 'registered': bool(cid),
                                      'lines': 0, 'chars': 0, 'chars_ns': 0, 'scenes': set(), 'first': None})
            r['lines'] += 1; r['chars'] += len(body); r['chars_ns'] += _nospace(body); r['scenes'].add(s['id'])
            if r['first'] is None: r['first'] = (e['title'], s['heading'])
    total = sum(r['chars_ns'] for r in rows.values())
    out = []
    for r in rows.values():
        r['scenes'] = len(r['scenes']); r['share'] = round(r['chars_ns'] * 100 / total, 1) if total else 0.0; out.append(r)
    return sorted(out, key=lambda r: (-r['chars_ns'], r['name']))


def lines_of(w, key, query=''):
    """한 인물(또는 미등록 이름)의 대사 모아보기: [(회차 제목, 씬 제목, 씬 id, 대사)]. query는 단순 글자 일치."""
    q = (query or '').casefold(); out = []
    for e, s in _order(w):
        for _bid, kind, cid, label, body, _style in w.blocks(s['id']):
            if kind != 'dialogue': continue
            k = cid or 'label:' + (label or '').strip()
            if k == key and (not q or q in body.casefold()): out.append((e['title'], s['heading'], s['id'], body))
    return out


def place_usage(w):
    """장소 사용 현황: 씬 정보의 '장소' 값별 씬 목록. registered = 설정 자료 '장소' 분류에 같은 제목이 있음."""
    try: known = {m['title'].strip().casefold() for m in w.materials('장소')}
    except Exception: known = set()
    out = {}
    for e, s in _order(w):
        p = (s['meta'].get('place') or '').strip()
        key = p or ''
        r = out.setdefault(key, {'place': p or '(장소 미입력)', 'registered': bool(p) and p.casefold() in known, 'blank': not p, 'scenes': []})
        r['scenes'].append((e['title'], s['heading'], s['id']))
    return sorted(out.values(), key=lambda r: (r['blank'], -len(r['scenes']), r['place']))


def unregistered(w):
    """미등록 인물(화자 ID 없이 이름만 적은 대사)과 미등록 장소(설정 자료에 없는 장소)."""
    ppl = [r for r in line_stats(w) if not r['registered']]
    places = [r for r in place_usage(w) if not r['registered'] and not r['blank']]
    return ppl, places


# ------------------------------------------------------------ 예상 러닝타임
def runtime_config(w):
    raw = w.flags().get(RUNTIME_FLAG) or {}
    c = {'cpm': None, 'action_sec': 0, 'scene_sec': 0}
    if isinstance(raw, dict): c.update({k: raw[k] for k in c if k in raw})
    return c


def set_runtime_config(w, cpm=None, action_sec=0, scene_sec=0):
    """cpm: 분당 대사 글자 수(공백 제외, 1~2000, None=미설정). action_sec: 지문 블록 하나당 초, scene_sec: 씬 하나당 초(0~600)."""
    for v, hi in ((cpm, 2000), (action_sec, 600), (scene_sec, 600)):
        if v is not None and (type(v) is not int or not 0 <= v <= hi): raise ValueError('invalid runtime value')
    if cpm == 0: raise ValueError('invalid runtime value')
    w.db.execute('INSERT INTO work_flags VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                 (RUNTIME_FLAG, json.dumps({'cpm': cpm, 'action_sec': action_sec or 0, 'scene_sec': scene_sec or 0})))


def runtime(w, cfg=None):
    """회차별 예상 러닝타임(분). 분당 글자 수를 정하지 않았으면 None(미산정)."""
    cfg = cfg or runtime_config(w)
    rows = []
    for e in w.episodes():
        d = a = n = 0
        for s in w.scenes(e['id']):
            n += 1
            for _bid, kind, _cid, _label, body, _style in w.blocks(s['id']):
                if kind == 'dialogue': d += _nospace(body)
                elif kind in ('action', 'parenthetical', 'transition'): a += 1
        mins = None if not cfg['cpm'] else round(d / cfg['cpm'] + (a * cfg['action_sec'] + n * cfg['scene_sec']) / 60, 1)
        rows.append({'episode': e['id'], 'title': e['title'], 'dialogue_chars': d, 'action_blocks': a, 'scenes': n, 'minutes': mins})
    total = None if not cfg['cpm'] else round(sum(r['minutes'] for r in rows), 1)
    return rows, total


# ------------------------------------------------------------ 분량 비교 (10)
def volume_compare(w):
    """회차별 분량: 씬 수·블록 수·글자(공백 포함/제외)·대사/지문 글자·대사 비율·평균 대비(%).
    평균은 글자가 있는 회차만으로 낸다. 좋고 나쁨 판정·권장 분량은 없다."""
    rows = []
    for e in w.episodes():
        r = {'episode': e['id'], 'title': e['title'], 'scenes': 0, 'blocks': 0, 'chars': 0, 'chars_ns': 0, 'dialogue_ns': 0, 'action_ns': 0}
        for sc in w.scenes(e['id']):
            r['scenes'] += 1
            for _bid, kind, _cid, _label, body, _style in w.blocks(sc['id']):
                r['blocks'] += 1; r['chars'] += len(body); n = _nospace(body); r['chars_ns'] += n
                if kind == 'dialogue': r['dialogue_ns'] += n
                else: r['action_ns'] += n
        r['dialogue_pct'] = round(r['dialogue_ns'] * 100 / r['chars_ns'], 1) if r['chars_ns'] else 0.0
        rows.append(r)
    filled = [r['chars_ns'] for r in rows if r['chars_ns']]
    avg = round(sum(filled) / len(filled), 1) if filled else 0.0
    for r in rows: r['vs_avg'] = round(r['chars_ns'] * 100 / avg) if avg and r['chars_ns'] else None
    return rows, avg


# ------------------------------------------------------------ 복선 집계 (07, 10)
def _scene_index(w):
    """scene id -> (원고 순번, 회차 순번, 회차 제목, 씬 제목)"""
    idx = {}; ei = -1; last = None
    for n, (e, sc) in enumerate(_order(w)):
        if e['id'] != last: ei += 1; last = e['id']
        idx[sc['id']] = (n, ei, e['title'], sc['heading'])
    return idx


def foreshadow_report(w, include_secret=True):
    """복선 목록과 집계. 상태(미회수·회수·보류)는 작가가 정한 그대로 쓰고, 아래 '확인' 문구만 규칙으로 붙인다(자동 변경 없음).
    - 상태 '회수'인데 실제 회수 위치 미지정 / 실제 회수 위치가 있는데 상태 '미회수'
    - 등록·회수 위치의 씬이 지워짐 / 회수 위치가 등록 위치보다 앞"""
    from planning import FORESHADOW
    idx = _scene_index(w); rows = []
    for m in w.materials('복선', include_secret=include_secret):
        d = m['data']; st = d.get('status') if d.get('status') in FORESHADOW else '미회수'
        pl, po = d.get('planted') or None, d.get('payoff') or None
        notes = []
        if pl and pl not in idx: notes.append('등록 위치의 씬이 지워짐')
        if po and po not in idx: notes.append('회수 위치의 씬이 지워짐')
        if st == '회수' and not po: notes.append('회수 위치 미지정')
        if st == '미회수' and po: notes.append('회수 위치가 있는데 상태가 미회수')
        gap = None
        if pl in idx and po in idx:
            gap = idx[po][1] - idx[pl][1]
            if idx[po][0] < idx[pl][0]: notes.append('회수 위치가 등록 위치보다 앞')
        lab = lambda sid: (f'{idx[sid][2]} · {idx[sid][3]}' if sid in idx else '(지워진 씬)') if sid else ''
        rows.append({'id': m['id'], 'title': m['title'], 'status': st, 'secret': m['secret'], 'planted': pl if pl in idx else None, 'payoff': po if po in idx else None,
                     'planted_label': lab(pl), 'payoff_label': lab(po), 'plan': d.get('payoff_plan', ''), 'gap': gap, 'notes': notes,
                     'order': (idx[pl][0] if pl in idx else 10 ** 9, len(rows))})
    rows.sort(key=lambda r: r['order'])   # 등록 위치 원고 순, 같으면 자료 순서
    summary = {s: sum(1 for r in rows if r['status'] == s) for s in FORESHADOW}
    by_ep = {}
    for r in rows:
        if r['planted']:
            i = idx[r['planted']]; e = by_ep.setdefault(i[1], dict({s: 0 for s in FORESHADOW}, title=i[2])); e[r['status']] += 1
    summary['unplaced'] = sum(1 for r in rows if not r['planted']); summary['notes'] = sum(1 for r in rows if r['notes'])
    return rows, summary, [by_ep[k] for k in sorted(by_ep)]


# ------------------------------------------------------------ 북마크
def _schema(w): w.db.execute(SCHEMA)


def add_bookmark(w, scene, pos=0, label=''):
    checked_id(scene); _schema(w)
    if not w.db.execute('SELECT 1 FROM scene WHERE id=?', (scene,)).fetchone(): raise ValueError('missing scene')
    if type(pos) is not int or pos < 0 or not isinstance(label, str) or len(label) > 100: raise ValueError('invalid bookmark')
    if w.db.execute('SELECT COUNT(*) FROM bookmark').fetchone()[0] >= BOOKMARK_MAX: raise ValueError('too many bookmarks')
    id = uid(); w.db.execute('INSERT INTO bookmark VALUES(?,?,?,?,?)', (id, scene, pos, label.strip(), now())); return id


def bookmarks(w):
    """[{'id','scene','pos','label','created','episode_title','heading'}] 원고 순서. 지워진 씬의 북마크는 'missing'=True."""
    _schema(w); where = {s['id']: (i, e['title'], s['heading']) for i, (e, s) in enumerate(_order(w))}
    out = []
    for id, sid, pos, label, created in w.db.execute('SELECT id,scene_id,pos,label,created FROM bookmark ORDER BY created'):
        i, et, h = where.get(sid, (10 ** 9, '', '(지워진 씬)'))
        out.append({'id': id, 'scene': sid, 'pos': pos, 'label': label, 'created': created, 'episode_title': et, 'heading': h, 'missing': sid not in where, '_i': i})
    return sorted(out, key=lambda b: (b['_i'], b['pos']))


def rename_bookmark(w, id, label):
    _schema(w)
    if not isinstance(label, str) or len(label) > 100: raise ValueError('invalid bookmark')
    if w.db.execute('UPDATE bookmark SET label=? WHERE id=?', (label.strip(), id)).rowcount != 1: raise ValueError('missing bookmark')


def delete_bookmark(w, id):
    _schema(w)
    if w.db.execute('DELETE FROM bookmark WHERE id=?', (id,)).rowcount != 1: raise ValueError('missing bookmark')


# ------------------------------------------------------------ 수정 표시 (10, 2-5)
REVMARK_MAX = 1000
REV_SCHEMA = ('CREATE TABLE IF NOT EXISTS revmark(id TEXT PRIMARY KEY,scene_id TEXT NOT NULL,pos INTEGER NOT NULL DEFAULT 0,'
              "length INTEGER NOT NULL DEFAULT 0,note TEXT NOT NULL DEFAULT '',excerpt TEXT NOT NULL DEFAULT '',done INTEGER NOT NULL DEFAULT 0,created TEXT NOT NULL)")


def _rev_schema(w): w.db.execute(REV_SCHEMA)


def add_revmark(w, scene, pos=0, length=0, note='', excerpt=''):
    """작가가 고칠 곳을 표시한다(원고 글자는 바꾸지 않음). excerpt는 표시할 때의 글자 일부(목록 안내용, 작품 파일 안 암호화)."""
    checked_id(scene); _rev_schema(w)
    if not w.db.execute('SELECT 1 FROM scene WHERE id=?', (scene,)).fetchone(): raise ValueError('missing scene')
    if type(pos) is not int or type(length) is not int or pos < 0 or length < 0 or length > 100000: raise ValueError('invalid mark')
    if not isinstance(note, str) or len(note) > 500 or not isinstance(excerpt, str): raise ValueError('invalid mark')
    if w.db.execute('SELECT COUNT(*) FROM revmark').fetchone()[0] >= REVMARK_MAX: raise ValueError('too many marks')
    id = uid(); w.db.execute('INSERT INTO revmark VALUES(?,?,?,?,?,?,?,?)', (id, scene, pos, length, note.strip(), excerpt.strip()[:80], 0, now())); return id


def revmarks(w, include_done=True, scene=None):
    """원고 순서. 지워진 씬의 표시는 missing=True."""
    _rev_schema(w); where = {s['id']: (i, e['title'], s['heading']) for i, (e, s) in enumerate(_order(w))}
    out = []
    for id, sid, pos, ln, note, ex, done, created in w.db.execute('SELECT id,scene_id,pos,length,note,excerpt,done,created FROM revmark'):
        if (not include_done and done) or (scene and sid != scene): continue
        i, et, h = where.get(sid, (10 ** 9, '', '(지워진 씬)'))
        out.append({'id': id, 'scene': sid, 'pos': pos, 'length': ln, 'note': note, 'excerpt': ex, 'done': bool(done), 'created': created,
                    'episode_title': et, 'heading': h, 'missing': sid not in where, '_i': i})
    return sorted(out, key=lambda b: (b['_i'], b['pos']))


def update_revmark(w, id, *, note=None, done=None):
    _rev_schema(w)
    if not w.db.execute('SELECT 1 FROM revmark WHERE id=?', (id,)).fetchone(): raise ValueError('missing mark')
    if note is not None:
        if not isinstance(note, str) or len(note) > 500: raise ValueError('invalid mark')
        w.db.execute('UPDATE revmark SET note=? WHERE id=?', (note.strip(), id))
    if done is not None: w.db.execute('UPDATE revmark SET done=? WHERE id=?', (int(bool(done)), id))


def delete_revmark(w, id):
    _rev_schema(w)
    if w.db.execute('DELETE FROM revmark WHERE id=?', (id,)).rowcount != 1: raise ValueError('missing mark')


def mark_counts(w):
    """2-5 자동 집계: 수정 표시(남은/전체)·북마크 수. 표를 만들지 않고 읽기만 한다(목록 화면에서도 안전)."""
    have = {t for (t,) in w.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('revmark','bookmark')")}
    t, d = w.db.execute('SELECT COUNT(*), COALESCE(SUM(done),0) FROM revmark').fetchone() if 'revmark' in have else (0, 0)
    b = w.db.execute('SELECT COUNT(*) FROM bookmark').fetchone()[0] if 'bookmark' in have else 0
    return {'revmarks': t, 'revmarks_open': t - d, 'bookmarks': b}


# ------------------------------------------------------------ 대체 대사 보관함 (10, 3-6)
def kept_lines(w, kind=None, query=''):
    """모든 인물의 대표·대체 대사 보관(작가가 직접 넣은 것)을 한곳에서. 원문 대사가 있으면 그 씬으로 갈 수 있다."""
    try: w._speech_schema()
    except Exception: pass
    names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
    q = (query or '').casefold(); out = []
    try: rows = w.db.execute('SELECT id,cid,kind,text,block,note FROM char_line ORDER BY cid,kind DESC,position').fetchall()
    except Exception: rows = []
    for id, cid, k, text, block, note in rows:
        if kind and k != kind: continue
        if q and q not in (text + ' ' + note + ' ' + names.get(cid, '')).casefold(): continue
        sc = w.db.execute('SELECT scene_id,body FROM block WHERE id=?', (block,)).fetchone() if block else None
        out.append({'id': id, 'cid': cid, 'name': names.get(cid, '(지워진 인물)'), 'kind': k, 'text': text, 'note': note, 'block': block or '',
                    'scene': sc[0] if sc else '', 'source': sc[1] if sc else '', 'source_missing': bool(block) and not sc})
    return out
