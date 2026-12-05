"""12-14 충돌 비교 · 11-추가 '사용자 비교·선택 후 반영' (v1.91).

두 작품(예: 원래 작품과 충돌 사본)의 원고를 씬별로 맞대어 **글자 단위 차이**를 보여 준다.
* 읽기 전용: 어느 작품도 바꾸지 않는다. 자동 병합·AI 분석 없음(글자 비교만).
* 씬은 같은 씬 ID끼리 맞춘다(충돌 사본·동기화 사본은 씬 ID를 그대로 갖는다). ID가 없으면 '한쪽에만 있음'.
* 원고 외 자료(인물·관계도·메모 등)는 표마다 바뀐 줄 수만 센다.
"""
import difflib, hashlib

MAX_CHARS = 6_000           # 바뀐 줄 묶음 하나에서 글자 비교할 최대 길이(넘으면 줄 단위로 표시)
STATES = {'same': '같음', 'changed': '바뀜', 'only_a': '왼쪽에만 있음', 'only_b': '오른쪽에만 있음'}
GROUPS = (('작품 정보', ('work', 'info', 'work_cover', 'work_custom')),
          ('인물', ('character', 'char_', 'profile', 'name_', 'line_swap')),
          ('관계도', ('relation', 'rel_')),
          ('기획·자료·메모', ('planning_', 'note', 'material', 'todo', 'goal', 'diary', 'journal', 'foreshadow')),
          ('회차·씬 정보', ('episode', 'scene', 'block_extra', 'revmark', 'bookmark')),
          ('대본 양식', ('script_template', 'template_setting', 'section_setting')))
OTHER = '기타 기록(작업 통계 등)'


def group_of(table):
    for name, prefixes in GROUPS:
        if any(table == p or table.startswith(p) for p in prefixes): return name
    return OTHER
_SKIP = {'block', 'meta', 'work_flags', 'manuscript_version'}   # 원고(block)는 씬별로 따로 비교, 나머지는 기록·표시용


def _names(work):
    return {i: n for i, n in work.db.execute('SELECT id,name FROM character')}


def scene_text(work, scene_id, names=None):
    names = names if names is not None else _names(work); out = []
    for _id, kind, sp, lab, body, _st in work.blocks(scene_id):
        who = (names.get(sp) or lab or '') if kind == 'dialogue' else ''
        out.append(f'{who}: {body}' if who else body)
    return '\n'.join(out)


def snapshot(work):
    """[(scene_id, 회차 제목, 씬 제목, 본문)] — 원고 순서대로."""
    names = _names(work); out = []
    for e in work.episodes():
        for s in work.scenes(e['id']):
            out.append((s['id'], e['title'], s['heading'], scene_text(work, s['id'], names)))
    return out


def compare(a, b):
    """두 작품 비교 → 행 목록. 왼쪽(a) 순서를 먼저, 오른쪽에만 있는 씬은 뒤에."""
    A = {r[0]: r for r in snapshot(a)}; B = {r[0]: r for r in snapshot(b)}; rows = []
    for sid in list(A) + [k for k in B if k not in A]:
        x, y = A.get(sid), B.get(sid)
        if x and y:
            state = 'same' if (x[2], x[3]) == (y[2], y[3]) else 'changed'
        else:
            state = 'only_a' if x else 'only_b'
        r = x or y
        rows.append({'scene': sid, 'episode': r[1], 'heading': r[2], 'state': state,
                     'a_heading': x[2] if x else '', 'b_heading': y[2] if y else '', 'a': x[3] if x else '', 'b': y[3] if y else ''})
    return rows


def _push(out, kind, text):
    if not text: return
    if out and out[-1][0] == kind: out[-1] = (kind, out[-1][1] + text)
    else: out.append((kind, text))


def char_diff(a, b):
    """글자 단위 차이 → [(종류, 글자)]. 종류: same / del(왼쪽에만) / ins(오른쪽에만).
    먼저 줄 단위로 맞춘 뒤, 바뀐 줄 묶음 안에서만 글자 단위로 비교한다(긴 원고도 빠르게). 묶음이 너무 크면 줄 단위 그대로."""
    la, lb = a.splitlines(True), b.splitlines(True); out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, la, lb).get_opcodes():
        x, y = ''.join(la[i1:i2]), ''.join(lb[j1:j2])
        if op == 'equal': _push(out, 'same', x); continue
        if x and y and len(x) + len(y) <= MAX_CHARS:
            for o, p1, p2, q1, q2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
                if o == 'equal': _push(out, 'same', x[p1:p2])
                else: _push(out, 'del', x[p1:p2]); _push(out, 'ins', y[q1:q2])
        else:
            _push(out, 'del', x); _push(out, 'ins', y)
    return out


def counts(rows):
    c = {k: 0 for k in STATES}
    for r in rows: c[r['state']] += 1
    return c


def _table_rows(work, t):
    cols = [c[1] for c in work.db.execute(f'PRAGMA table_info("{t}")') if not (t == 'work' and c[1] == 'id')]   # 사본은 작품 ID만 다름
    return {hashlib.sha256(repr(r).encode('utf-8')).hexdigest() for r in work.db.execute(f'SELECT {",".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}"')}


def other_tables(a, b):
    """원고 외 자료: [(구분, 왼쪽에만 있는 항목 수, 오른쪽에만 있는 항목 수)] — 다른 구분만, 순서는 GROUPS. 내용은 보여 주지 않는다."""
    def tables(w): return {n for n, in w.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    ta, tb = tables(a), tables(b); acc = {}
    for t in sorted((ta | tb) - _SKIP):
        ra = _table_rows(a, t) if t in ta else set(); rb = _table_rows(b, t) if t in tb else set()
        if ra != rb:
            g = acc.setdefault(group_of(t), [0, 0]); g[0] += len(ra - rb); g[1] += len(rb - ra)
    order = [n for n, _ in GROUPS] + [OTHER]
    return [(n, *acc[n]) for n in order if n in acc]
