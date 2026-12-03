"""2-6 진행 상태·진행률·일정.

- 상태와 진행률은 서로 독립이다. 진행률이 100%가 되어도 상태를 자동으로 바꾸지 않는다(안내만).
- 진행률 기준: 완료 회차/목표 회차, 완료 씬/목표 씬, 글자 수/목표 글자 수, 직접 입력, 사용 안 함.
  '완료'는 작가가 회차·씬 상태를 직접 '완료'로 지정한 것만 센다(글 내용으로 판정하지 않음).
- 목표가 없으면 계산하지 않고(미설정), 목표를 넘으면 실제 수치(100% 초과)를 그대로 보여 준다.
- 상태 이력: 바꾸기 전·후 상태, 시각, 작가가 적은 사유(선택), 유지 기간. 복원·확인 후 삭제.
작품 파일(암호화) 안에서만 계산·저장. 통신·AI 없음."""
import json, math
from datetime import date, datetime, timezone

from core import TYPES

MODES = (('episodes', '완료 회차 ÷ 목표 회차'), ('scenes', '완료 씬 ÷ 목표 씬'), ('chars', '글자 수 ÷ 목표 글자 수'),
         ('manual', '직접 입력'), ('none', '사용 안 함'))
MODE_KEYS = tuple(k for k, _ in MODES)
UNIT = {'episodes': '회차', 'scenes': '씬', 'chars': '자'}
FLAG = 'progress_cfg'
DONE = '완료'


def default_mode(kind):
    """2-6: 일반/숏/웹 회차 기준, 단막/영화 씬 기준, 사용자 정의는 직접 선택(기본 사용 안 함)."""
    if kind in TYPES[:3]: return 'episodes'
    if kind in TYPES[3:5]: return 'scenes'
    return 'none'


def _num(v, hi):
    return v is None or (type(v) is int and 0 <= v <= hi)


def config(w):
    raw = w.flags().get(FLAG) or {}
    c = {'mode': None, 'target_scenes': None, 'target_chars': None, 'manual': None}
    if isinstance(raw, dict): c.update({k: raw[k] for k in c if k in raw})
    if c['mode'] not in MODE_KEYS: c['mode'] = None
    return c


def set_config(w, mode=None, target_scenes=None, target_chars=None, manual=None):
    """mode=None 이면 유형 기본값을 따른다."""
    if mode is not None and mode not in MODE_KEYS: raise ValueError('invalid mode')
    if not (_num(target_scenes, 100000) and _num(target_chars, 100_000_000) and _num(manual, 100)): raise ValueError('invalid number')
    v = json.dumps({'mode': mode, 'target_scenes': target_scenes, 'target_chars': target_chars, 'manual': manual}, ensure_ascii=False)
    w.db.execute('INSERT INTO work_flags VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (FLAG, v))


def compute(w, chars=None):
    """{'mode','name','done','target','percent','basis','unit'} — percent는 목표가 없으면 None, 초과 시 100 넘는 실제 값."""
    c = config(w); info = w.info(); mode = c['mode'] or default_mode(info['type'])
    out = {'mode': mode, 'name': dict(MODES)[mode], 'done': None, 'target': None, 'percent': None, 'unit': UNIT.get(mode, '')}
    if mode == 'none':
        out['basis'] = '진행률을 사용하지 않음'; return out
    if mode == 'manual':
        out['percent'] = c['manual']; out['basis'] = '작가가 직접 입력' if c['manual'] is not None else '아직 입력하지 않음'; return out
    if mode == 'episodes':
        eps = w.episodes(); out['done'] = sum(1 for e in eps if e['meta'].get('status') == DONE); out['target'] = info.get('target_episodes')
    elif mode == 'scenes':
        out['done'] = sum(1 for e in w.episodes() for s in w.scenes(e['id']) if s['meta'].get('status') == DONE); out['target'] = c['target_scenes']
    else:
        out['done'] = w.work_amount()[0] if chars is None else chars; out['target'] = c['target_chars']
    if out['target']:
        out['percent'] = out['done'] / out['target'] * 100
        out['basis'] = f"{out['name']} = {out['done']:,}{out['unit']} ÷ {out['target']:,}{out['unit']}"
    else:
        out['basis'] = '목표가 없어 계산하지 않음 (미설정)'
    return out


def fmt_percent(p):
    return '미설정' if p is None else f'{p:.0f}%'


def schedule(info, prog, today=None):
    """2-6 일정: 시작/목표일, 경과·남은 날짜, 남은 목표량, 하루 평균 필요량. 날짜가 없거나 잘못되면 그 칸만 비운다."""
    today = today or date.today(); out = {'elapsed': None, 'left': None, 'remaining': None, 'per_day': None, 'error': ''}
    def d(s):
        if not s: return None
        try: return date.fromisoformat(s)
        except ValueError: out['error'] = '날짜 형식 확인 필요 (예: 2026-12-31)'; return None
    s, t = d(info.get('start_date')), d(info.get('target_date'))
    if s: out['elapsed'] = (today - s).days
    if t: out['left'] = (t - today).days
    if prog.get('target') and prog.get('done') is not None:
        out['remaining'] = max(0, prog['target'] - prog['done'])
        if out['left'] is not None and out['left'] > 0 and out['remaining']:
            out['per_day'] = math.ceil(out['remaining'] / out['left'])
    return out


def schedule_lines(info, prog, today=None):
    s = schedule(info, prog, today); unit = prog.get('unit', ''); lines = []
    if s['elapsed'] is not None: lines.append(f"시작 후 {s['elapsed']}일" if s['elapsed'] >= 0 else f"시작까지 {-s['elapsed']}일")
    if s['left'] is not None: lines.append(f"목표일까지 {s['left']}일" if s['left'] >= 0 else f"목표일 {-s['left']}일 지남")
    if s['remaining'] is not None: lines.append(f"남은 목표량 {s['remaining']:,}{unit}")
    if s['per_day'] is not None: lines.append(f"하루 평균 {s['per_day']:,}{unit} 필요")
    if s['error']: lines.append(s['error'])
    return ' · '.join(lines) or '일정 미설정'


# ------------------------------------------------------------------ 상태 이력
def _reason_schema(w):
    w.db.execute('CREATE TABLE IF NOT EXISTS status_reason(history_id TEXT PRIMARY KEY,reason TEXT NOT NULL)')


def status_history(w, query='', now=None):
    """[{id, at, before, after, reason, kept}] 오래된 것부터. kept = 그 상태를 유지한 기간(일, 다음 변경 또는 지금까지)."""
    _reason_schema(w)
    reasons = dict(w.db.execute('SELECT history_id,reason FROM status_reason'))
    rows = [h for h in w.history() if h[2] == 'status']
    now = now or datetime.now(timezone.utc); out = []
    for i, (hid, at, _, before, after) in enumerate(rows):
        end = datetime.fromisoformat(rows[i + 1][1]) if i + 1 < len(rows) else now
        kept = max(0, (end - datetime.fromisoformat(at)).days)
        out.append({'id': hid, 'at': at, 'before': before, 'after': after, 'reason': reasons.get(hid, ''), 'kept': kept})
    q = (query or '').strip().casefold()
    if q: out = [r for r in out if q in f"{r['before']} {r['after']} {r['reason']} {r['at']}".casefold()]
    return out


def set_reason(w, history_id, reason):
    if not isinstance(reason, str) or len(reason) > 500: raise ValueError('invalid reason')
    if not w.db.execute("SELECT 1 FROM work_history WHERE id=? AND field='status'", (history_id,)).fetchone(): raise ValueError('missing history')
    _reason_schema(w)
    if reason.strip(): w.db.execute('INSERT INTO status_reason VALUES(?,?) ON CONFLICT(history_id) DO UPDATE SET reason=excluded.reason', (history_id, reason.strip()))
    else: w.db.execute('DELETE FROM status_reason WHERE history_id=?', (history_id,))


def delete_history(w, history_id, *, confirmed=False):
    """확인 후 상태 이력 한 줄만 삭제. 현재 상태와 다른 정보 이력은 그대로."""
    if not confirmed: raise PermissionError('confirmation required')
    if not w.db.execute("SELECT 1 FROM work_history WHERE id=? AND field='status'", (history_id,)).fetchone(): raise ValueError('missing history')
    _reason_schema(w)
    w.db.execute('DELETE FROM status_reason WHERE history_id=?', (history_id,)); w.db.execute('DELETE FROM work_history WHERE id=?', (history_id,))


def restore_status(w, history_id):
    """그 변경 이전 상태로 되돌린다(되돌린 것도 새 이력으로 남는다)."""
    row = w.db.execute("SELECT before FROM work_history WHERE id=? AND field='status'", (history_id,)).fetchone()
    if not row: raise ValueError('missing history')
    w.set_status(json.loads(row[0]))
