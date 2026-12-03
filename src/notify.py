"""알림 규칙 (12-15). 화면과 무관한 판단만 담는다. 네트워크·외부 오류 보고 없음.

* 표시 방식: 상태줄(자동 저장·대기) / 우측 하단 토스트(수동 저장·백업·내보내기 완료) / 상단 배너(확인 필요) /
  지속 중요 알림(저장 실패 등 — 해결되거나 사용자가 확인할 때까지) / 중앙 확인창(삭제·영구 삭제·복원, 기존 confirm).
* 색상 + 아이콘 + 글자를 함께 쓴다 (색만으로 구분하지 않음).
* 같은 알림이 짧은 시간에 반복되면 한 번만 보이고 횟수만 늘린다.
* 알림 기록은 이 실행 동안 메모리에만 둔다(디스크에 쓰지 않음). 알림 문구에 작품 제목·파일 이름이 들어갈 수 있기 때문.
* 소리: 운영체제 기본 알림음만. 중요 오류만 기본 켜짐, 전체 무음·분류별 설정.
"""
import time

LEVELS = {  # level: (아이콘 파일 이름, 색, 앞에 붙는 글자)
    'success': ('check_circle', '#819367', '완료'), 'info': ('info', '#8CA6C5', '정보'), 'wait': ('clock', '#C3AC63', '대기'),
    'warn': ('warning', '#C99B58', '주의'), 'error': ('error', '#B86E62', '오류'), 'delete': ('delete', '#B86E62', '삭제'),
    'offline': ('offline', '#9EADC5', '오프라인')}
SOUND_CATEGORIES = (('error', '중요 오류', True), ('manual_save', '수동 저장 완료', False), ('backup', '백업 완료', False),
                    ('sync', '동기화 완료', False), ('todo', '할 일', False), ('goal', '목표 달성', False))
SOUND_DEFAULTS = {k: d for k, _n, d in SOUND_CATEGORIES}
DURATIONS = (3, 5, 8, 12)
DEDUP_SECONDS = 10
LOG_MAX = 200


class Notice:
    __slots__ = ('level', 'text', 'kind', 'category', 'at', 'count', 'resolved', 'key')

    def __init__(self, level, text, kind, category, at, key):
        self.level, self.text, self.kind, self.category, self.at, self.key = level, text, kind, category, at, key
        self.count = 1; self.resolved = False


class Notifier:
    """kind: 'status' | 'toast' | 'banner' | 'critical'.  반환: 화면에 새로 보일 Notice 또는 None(숨김·중복)."""
    def __init__(self, settings, clock=time.monotonic, wall=time.time):
        self.s = settings; self.clock = clock; self.wall = wall; self.log = []; self._recent = {}

    def sound_on(self, category):
        if self.s.get('sound_mute'): return False
        return bool(dict(SOUND_DEFAULTS, **self.s.get('sound_categories')).get(category, False))

    def post(self, level, text, kind='toast', category=None, focus_mode=False):
        if level not in LEVELS: level = 'info'
        key = (level, kind, text); now = self.clock()
        n = self._recent.get(key)
        if n is not None and now - n[0] < DEDUP_SECONDS and not n[1].resolved:
            n[1].count += 1; self._recent[key] = (now, n[1]); return None          # 중복 알림 제한 (15)
        notice = Notice(level, text, kind, category, self.wall(), key)
        self._recent[key] = (now, notice); self.log.append(notice); del self.log[:-LOG_MAX]
        if focus_mode and kind in ('toast', 'banner') and self.s.get('focus_hide_notices'): return None   # (18) 기록에는 남김
        return notice

    def resolve(self, notice):
        notice.resolved = True

    def clear_log(self):
        self.log = []; self._recent = {}

    def duration_ms(self):
        d = self.s.get('toast_seconds')
        return (d if d in DURATIONS else 5) * 1000
