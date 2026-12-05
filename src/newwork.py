"""2-2 작품 생성 공통 처리 (빠른 생성·상세 생성이 같은 함수를 쓴다 — 두 방식의 기능 차이 없음).

- 같은 작품명은 허용하되 미리 알려 준다(제목 비교는 띄어쓰기·대소문자만 무시).
- 목표 회차만큼 빈 회차를 미리 만들지 선택할 수 있다.
- 저장 도중 실패하면 만들다 만 작품 파일과 그 백업을 지워 불완전한 작품이 남지 않게 한다.
통신·AI·자동 작성 없음."""
from core import TYPES

UNTITLED = '제목 미정'
MAX_PRECREATE = 200
SINGLE_KINDS = ('단막극', '영화 시나리오')       # 06: 단막·영화는 회차 없이 '단일 원고 컨테이너' 하나로 시작 (필요하면 회차를 더 추가)
SINGLE_TITLE = '본편'
AFTER = (('write', '대본 집필'), ('planning', '작품 기획'), ('characters', '등장인물'), ('info', '작품 상세 정보'))


def norm_title(t):
    return ' '.join((t or '').split()).casefold()


def same_titles(store, title):
    """같은 작품명을 가진 작품 [(id, 휴지통 여부)]. 원고 본문은 읽지 않는다."""
    key = norm_title(title); out = []
    if not key: return out
    for trash in (False, True):
        try: rows = store.search_index(trash=trash)[0]
        except Exception: continue
        out += [(r['id'], trash) for r in rows if norm_title(r.get('title')) == key]
    return out


def create_work(store, title, kind, info=None, custom=None, episodes=0):
    """작품을 만들고 (선택) 상세 정보·사용자 정의 항목·빈 회차를 넣어 한 번 저장한다. 실패하면 흔적을 지우고 예외를 다시 낸다."""
    title = (title or '').strip() or UNTITLED
    if kind not in TYPES: raise ValueError('invalid type')
    if not isinstance(episodes, int) or isinstance(episodes, bool) or not 0 <= episodes <= MAX_PRECREATE: raise ValueError('invalid episode count')
    id = store.create(title, kind)
    try:
        w = store.open(id)
        try:
            extra = {k: v for k, v in (info or {}).items() if k not in ('title', 'type')}
            if extra:
                w.update_info(extra)
                w.db.execute('DELETE FROM work_history')        # 생성 때 넣은 값은 '변경'이 아니다
            if custom: w.set_custom_fields(custom)
            if kind in SINGLE_KINDS and episodes == 0: w.add_episode(SINGLE_TITLE); episodes = 1
            else:
                for i in range(episodes): w.add_episode(f'{i + 1}회')
            if extra or custom or episodes: w.save()
        finally: w.close()
    except Exception:
        for name in [id + '.vault', id + '.backup'] + list(_safe_backups(store, id)):
            try: (store.root / name).unlink(missing_ok=True)
            except OSError: pass
        raise
    return id


def _safe_backups(store, id):
    try: return store.backups(id)
    except Exception: return []
