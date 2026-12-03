"""2-9 작품 비교 14항목. 원고 본문 없이 숫자·작가가 정한 값만. 진행률 기준을 함께 보여 준다."""
from datetime import date

ITEMS = ('제목', '유형', '상태', '진행률', '계산 기준', '작성 회차', '완료 회차', '목표 회차', '씬 수', '글자 수', '예상 시간', '작업일', '목표일', '남은 기간')


def compare_row(w, today=None):
    info = w.info(); flags = w.flags(); ep = w.episode_progress()
    scenes = sum(len(w.scenes(e['id'])) for e in w.episodes()); chars = w.work_amount()[0]
    target = ep['target']
    if target: prog, basis = f"{ep['done'] / target * 100:.0f}%", '완료로 지정한 회차 ÷ 목표 회차'
    else: prog, basis = '-', '목표 회차가 없어 계산하지 않음'
    days = sum(1 for d in w.write_log().values() if d['end'][0] != d['start'][0])
    td = info.get('target_date') or ''; left = '-'
    try:
        if td:
            n = (date.fromisoformat(td) - (today or date.today())).days
            left = f'{n}일 남음' if n >= 0 else f'{-n}일 지남'
    except ValueError:
        left = '날짜 형식 확인 필요'
    return dict(zip(ITEMS, (info['title'], info['type'], flags['status'], prog, basis, f"{ep['total']}개", f"{ep['done']}개",
                            f'{target}개' if target else '미정', f'{scenes}개', f'{chars:,}자', '계산 기준 미확정 (표시 안 함)', f'{days}일', td or '미정', left)))


def differs(rows, item):
    vals = [r[item] for r in rows]; return len(set(vals)) > 1
