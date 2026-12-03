"""2-9 시작 화면 '작품 현황' 요약 (12항목 중 목록·화면에 따로 없는 것).

홈 색인(search_index) 줄만 읽는다. 원고 본문은 보지 않고 글자 수 같은 숫자만 쓴다. 통신·AI 없음."""
from datetime import date

CARD_KEYS = ('last', 'recent', 'overview', 'today', 'memo', 'todo')     # 아래쪽 카드(순서 바꾸기 가능)
TOP_KEYS = ('status', 'detail')                                          # 위쪽 고정 카드
MAX_TITLES = 3


def _titles(rows):
    names = [r['title'] for r in rows[:MAX_TITLES]]
    return ', '.join(names) + (f' 외 {len(rows) - MAX_TITLES}개' if len(rows) > MAX_TITLES else '')


def _date(s):
    try: return date.fromisoformat((s or '')[:10])
    except ValueError: return None


def summary(rows, today=None, last_backup_text='', free_text='', used_text=''):
    """[(key, 제목, 내용, 작품 ID 또는 None)] — 화면 목록 한 줄씩. 휴지통 제외 색인 줄을 받는다."""
    today = today or date.today()
    live = [r for r in rows if not r.get('archived')]
    out = []
    chars = sum((r['num'].get('chars') or 0) for r in live); eps = sum((r['num'].get('episodes') or 0) for r in live)
    out.append(('stats', '전체 통계', f'작품 {len(live)}개 (보관함 {len(rows) - len(live)}개) · 회차 {eps}개 · 글자 {chars:,}자', None))
    for key, name, pick in (('writing', '집필 중', lambda r: r.get('status') == '집필 중'), ('favorite', '즐겨찾기', lambda r: r.get('favorite')),
                            ('pinned', '상단 고정', lambda r: r.get('pinned'))):
        sel = [r for r in live if pick(r)]
        out.append((key, name, f'{len(sel)}개' + (f' · {_titles(sel)}' if sel else ''), sel[0]['id'] if len(sel) == 1 else None))
    pr = [r for r in live if (r.get('prog') or {}).get('percent') is not None]
    if pr:
        avg = sum(r['prog']['percent'] for r in pr) / len(pr); top = max(pr, key=lambda r: (r['prog']['percent'], r['title']))
        out.append(('progress', '진행률', f"평균 {avg:.0f}% ({len(pr)}개 작품) · 가장 높은 작품 {top['title']} {top['prog']['percent']:.0f}%", top['id']))
    else:
        out.append(('progress', '진행률', '진행률을 계산하는 작품이 없습니다', None))
    due = sorted(((d, r) for r in live for d in [_date((r.get('search') or {}).get('target_date'))] if d and r.get('status') != '완결'), key=lambda x: (x[0], x[1]['title']))
    if due:
        d, r = due[0]; n = (d - today).days
        when = f'D-{n}' if n > 0 else 'D-day' if n == 0 else f'{-n}일 지남'
        more = f' · 목표일 있는 작품 {len(due)}개' if len(due) > 1 else ''
        out.append(('deadline', '가까운 목표일', f"{r['title']} {d.isoformat()} ({when}){more}", r['id']))
    else:
        out.append(('deadline', '가까운 목표일', '목표일을 정한 작품이 없습니다', None))
    out.append(('backup', '최근 백업', last_backup_text or '아직 백업이 없습니다', None))
    out.append(('storage', '저장 공간', f'작품 파일 {used_text} · 남은 공간 {free_text}', None))
    return out


def clean_order(v):
    """기기 설정의 카드 순서: 알려진 키만, 중복 없이, 빠진 키는 뒤에 기본 순서로."""
    seen = [k for i, k in enumerate(v or []) if k in CARD_KEYS and k not in (v or [])[:i]]
    return seen + [k for k in CARD_KEYS if k not in seen]
