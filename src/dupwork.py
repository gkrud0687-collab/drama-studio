"""2-7 작품 복제: 전체 / 선택 / 양식 복제.

- 원본은 읽기만 한다(원본 변경 금지). 복제본은 새 작품 ID, 새 생성일을 갖는 별도 작품 파일이다.
- 회차·씬·인물 등 작품 안의 항목 번호는 복제본 파일 안에서만 쓰이므로 그대로 두고 연결을 유지한다.
- 선택 복제는 연결 검사를 한다(원고 → 회차·씬·인물, 관계도 → 인물). 빠진 연결은 알려 주고 작가가 고르게 한다.
- 실패하면 만들다 만 복제본을 지운다. 백업 파일은 복제하지 않는다.
통신·AI 없음. 데이터 폴더 안의 작품 파일만 다룬다."""
import json, shutil, sqlite3
from contextlib import closing

from core import encrypt, decrypt, atomic_write, uid, checked_id
from works import LOCK, FIELDS, LISTS, NUMBERS, now

# (키, 이름, 표, 전체 복제 기본 포함, 필요한 다른 묶음)
GROUPS = (
    ('characters', '등장인물 (프로필·이미지·말투·호칭·대사 메모·시기·별칭)',
     ('character', 'profiles', 'character_image', 'char_address', 'char_tone', 'char_line', 'char_period', 'name_alias', 'char_trash'), True, ()),
    ('relations', '관계도', ('relation', 'rel_map', 'rel_node', 'rel_edge', 'rel_edge_hist', 'rel_group', 'rel_preset'), True, ('characters',)),
    ('planning', '기획·시놉시스·설정·타임라인·복선 자료', ('planning_doc', 'planning_setting', 'material'), True, ()),
    ('sections', '회차·씬과 그 정보 (씬 참고 이미지 포함)', ('episode', 'episode_meta', 'scene', 'scene_meta', 'scene_image', 'section_setting'), True, ()),
    ('manuscript', '원고 (대사 유형·대체 대사 포함)', ('block', 'block_extra', 'line_swap', 'scene_appearance', 'bookmark', 'revmark'), True, ('sections', 'characters')),
    ('notes', '메모·할 일', ('note', 'todo'), True, ()),
    ('names', '이름 모음집', ('name_candidate',), True, ()),
    ('templates', '양식·출력 설정', ('script_template', 'template_setting', 'character_template'), True, ()),
    ('status', '진행 상태·목표·일정', ('goal',), False, ()),
    ('history', '정보 이력·원고 버전·통계·작업일지', ('work_history', 'status_reason', 'profile_history', 'planning_doc_history', 'material_history',
                                         'char_address_history', 'manuscript_version', 'write_log', 'diary', 'journal', 'rest_day'), False, ()),
    ('favorite', '즐겨찾기', (), False, ()),
)
KEYS = tuple(g[0] for g in GROUPS)
NAMES = {g[0]: g[1] for g in GROUPS}
DEFAULT_FULL = tuple(g[0] for g in GROUPS if g[3])
TEMPLATE = ('templates',)
SUFFIX = ' - 복제본'


def default_title(title):
    return f'{title}{SUFFIX}'


def missing_links(selected):
    """선택 복제 연결 검사: [(선택한 묶음, 빠진 묶음)]."""
    sel = set(selected); out = []
    for k, _, _, _, deps in GROUPS:
        if k in sel:
            out += [(k, d) for d in deps if d not in sel]
    return out


def with_links(selected):
    """빠진 연결 묶음을 더한 목록 (순서 유지)."""
    sel = set(selected)
    changed = True
    while changed:
        changed = False
        for k, d in missing_links(sel): sel.add(d); changed = True
    return [k for k in KEYS if k in sel]


def _tables(db):
    return {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _clear_orphans(db):
    """지운 항목을 가리키는 하위 줄(예: 지운 인물의 이력)을 정리한다."""
    for _ in range(20):
        bad = db.execute('PRAGMA foreign_key_check').fetchall()
        if not bad: return
        for table, rowid, *_ in bad: db.execute(f'DELETE FROM "{table}" WHERE rowid=?', (rowid,))
    raise ValueError('links could not be cleaned')


def duplicate_work(store, src_id, title, groups=DEFAULT_FULL, template=False):
    """복제본 ID를 돌려준다. groups: 넣을 묶음 키. template=True 이면 내용 없이 양식·사용자 정의 항목 이름만."""
    checked_id(src_id)
    title = (title or '').strip()
    if not title: raise ValueError('title required')
    groups = set(TEMPLATE if template else groups)
    if any(k not in KEYS for k in groups): raise ValueError('unknown group')
    if missing_links(groups): raise ValueError('missing links')
    src = store.open(src_id)                                       # 원본은 저장된 내용만 읽는다
    try: data = src.db.serialize()
    finally: src.close()
    try: free = shutil.disk_usage(store.root).free
    except OSError: free = None
    if free is not None and free < len(data) * 3 + 10_000_000: raise OSError('not enough space')   # 공간 검사
    new = uid(); path = store.path(new)
    with closing(sqlite3.connect(':memory:')) as db:
        db.deserialize(data); db.execute('PRAGMA foreign_keys=OFF')
        have = _tables(db)
        for k, _, tables, _, _ in GROUPS:
            if k not in groups:
                for t in tables:
                    if t in have: db.execute(f'DELETE FROM "{t}"')
        _clear_orphans(db)
        db.execute('UPDATE work SET id=?, title=?, deleted=0', (new, title))
        flags = {k: json.loads(v) for k, v in db.execute('SELECT key,value FROM work_flags')}
        reset = {'created': now(), 'modified': now(), 'worked': None, 'archived': False, 'trashed_at': None, 'pinned': False}
        if 'favorite' not in groups: reset['favorite'] = False
        if 'status' not in groups:
            reset['status'] = '기획 중'; db.execute("DELETE FROM work_flags WHERE key='progress_cfg'")
        for k, v in reset.items():
            db.execute('INSERT INTO work_flags VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (k, json.dumps(v, ensure_ascii=False)))
        if template:
            for k in FIELDS[2:]:
                v = [] if k in LISTS else None if k in NUMBERS or k == 'has_original' else ''
                db.execute('UPDATE info SET value=? WHERE key=?', (json.dumps(v, ensure_ascii=False), k))
            if 'work_cover_image' in have: db.execute('DELETE FROM work_cover_image')
            if 'work_custom' in have: db.execute("UPDATE work_custom SET value=''")
        if db.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('broken links')
        db.commit(); raw = encrypt(db.serialize(), store.password)
    try:
        with LOCK:
            if path.exists(): raise ValueError('id collision')
            atomic_write(path, raw)
        with closing(store._validate(new, raw)): pass                 # 다시 열어 검사
    except Exception:
        try: path.unlink(missing_ok=True)
        except OSError: pass
        raise
    return new
