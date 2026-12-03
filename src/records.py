"""집필 기록·목표·통계 (10 집필보조, 12-13). Synthetic data only.

* 집필량은 '문서의 현재 분량'만으로 계산한다 (10: 행동 추적·키 입력 로그·집필 패턴 수집 금지).
  하루에 한 줄(날짜, 그날 처음 연 때의 분량, 마지막 저장 때의 분량)만 작품 암호화 파일 안에 남긴다.
  타자 시각·입력 간격·작업 시간은 기록하지 않는다. 집필 시간은 측정하지 않고, 일지에 작가가 직접 적은 값만 보인다.
* 오늘 집필량 = 오늘 마지막 저장 분량 − (이전 기록일의 마지막 분량, 없으면 오늘 처음 분량). 지운 글이 많으면 음수(순증)로 그대로 보인다.
* 목표·일지·휴식일은 작가가 직접 입력한다. 미달성은 실패로 표현하지 않는다 (12-13 (22)). 축하 팝업·애니메이션 없음, 완료 도장만.
* AI 분석·평가·생성 없음. 외부 전송 없음.
"""
from datetime import date, timedelta, datetime, timezone
from core import uid

GOAL_KINDS = ('daily', 'total', 'episodes', 'check')        # 하루 분량 / 누적 분량 / 완료 회차 수 / 체크리스트
GOAL_STYLES = ('ring', 'bar', 'check', 'grass')              # 원형 / 가로형 / 체크리스트 / 잔디형 (12-13 목표 디자인 4종)
UNITS = ('chars', 'nonspace')                                # 공백 포함 / 공백 제외
DONE_EPISODE = '완료'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS write_log(day TEXT PRIMARY KEY,start_chars INTEGER NOT NULL,start_ns INTEGER NOT NULL,end_chars INTEGER NOT NULL,end_ns INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rest_day(day TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS diary(day TEXT PRIMARY KEY,body TEXT NOT NULL,minutes INTEGER,modified TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS goal(id TEXT PRIMARY KEY,kind TEXT NOT NULL,title TEXT NOT NULL,target INTEGER NOT NULL,unit TEXT NOT NULL,style TEXT NOT NULL,
  start_day TEXT NOT NULL,end_day TEXT NOT NULL DEFAULT '',done INTEGER NOT NULL DEFAULT 0,position INTEGER NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
'''


def _day(d):
    if isinstance(d, date): return d.isoformat()
    if not isinstance(d, str): raise ValueError('invalid day')
    return date.fromisoformat(d).isoformat()


def today(): return date.today()


class RecordsMixin:
    def _records_schema(self):
        self.db.executescript(SCHEMA)

    # ------------------------------------------------------------ current amount (문서의 현재 분량)
    def work_amount(self):
        chars = ns = 0
        for e in self.episodes():
            for s in self.scenes(e['id']):
                for b in self.blocks(s['id']):
                    chars += len(b[4]); ns += sum(not c.isspace() for c in b[4])
        return chars, ns

    def note_amount(self, on=None):
        """작품을 열 때와 저장할 때 부른다. 오늘 줄이 없으면 시작 분량을, 있으면 마지막 분량을 갱신한다."""
        d = _day(on or today()); c, n = self.work_amount()
        if self.db.execute('SELECT 1 FROM write_log WHERE day=?', (d,)).fetchone():
            self.db.execute('UPDATE write_log SET end_chars=?,end_ns=? WHERE day=?', (c, n, d))
        else:
            self.db.execute('INSERT INTO write_log VALUES(?,?,?,?,?)', (d, c, n, c, n))

    def save(self):
        try: self.note_amount()
        except Exception: pass       # 기록 실패가 원고 저장을 막지 않는다
        return super().save()

    def write_log(self):
        return {d: {'start': (sc, sn), 'end': (ec, en)} for d, sc, sn, ec, en in self.db.execute('SELECT * FROM write_log ORDER BY day')}

    def daily_amounts(self, first, last, unit='chars', on=None):
        """[(day, amount|None, rest, future)] — 기록 없는 날은 None(미기록), 휴식일·미래는 따로 표시 (12-13 (23))."""
        if unit not in UNITS: raise ValueError('invalid unit')
        i = 0 if unit == 'chars' else 1
        first, last = date.fromisoformat(_day(first)), date.fromisoformat(_day(last))
        if last < first or (last - first).days > 3660: raise ValueError('invalid range')
        log = self.write_log(); rests = self.rest_days(); now_d = date.fromisoformat(_day(on or today()))
        days = sorted(log); out = []
        d = first
        while d <= last:
            k = d.isoformat(); amt = None
            if k in log:
                prev = [x for x in days if x < k]
                base = log[prev[-1]]['end'][i] if prev else log[k]['start'][i]
                amt = log[k]['end'][i] - base
            out.append((k, amt, k in rests, d > now_d)); d += timedelta(days=1)
        return out

    def today_amount(self, unit='chars', on=None):
        d = on or today(); return self.daily_amounts(d, d, unit, on=d)[0][1] or 0

    def week(self, on=None, unit='chars'):
        """이번 주 월~일 (12-13 기타 요청: 기본 화면의 주간 잔디형 기록)."""
        d = date.fromisoformat(_day(on or today())); mon = d - timedelta(days=d.weekday())
        return self.daily_amounts(mon, mon + timedelta(days=6), unit, on=d)

    def cumulative(self, first, last, unit='chars'):
        """기간별 누적 분량(그날 마지막 저장 기준). 기록 없는 날은 직전 값을 잇는다."""
        i = 0 if unit == 'chars' else 1; log = self.write_log(); out = []; cur = None
        prev = [k for k in sorted(log) if k < _day(first)]
        if prev: cur = log[prev[-1]]['end'][i]
        for k, *_ in self.daily_amounts(first, last, unit):
            if k in log: cur = log[k]['end'][i]
            out.append((k, cur))
        return out

    # ------------------------------------------------------------ rest days / diary
    def rest_days(self):
        return {d for d, in self.db.execute('SELECT day FROM rest_day')}

    def set_rest_day(self, day, rest=True):
        d = _day(day)
        if rest: self.db.execute('INSERT OR IGNORE INTO rest_day VALUES(?)', (d,))
        else: self.db.execute('DELETE FROM rest_day WHERE day=?', (d,))

    def diary(self, day):
        r = self.db.execute('SELECT body,minutes,modified FROM diary WHERE day=?', (_day(day),)).fetchone()
        return {'body': r[0], 'minutes': r[1], 'modified': r[2]} if r else {'body': '', 'minutes': None, 'modified': ''}

    def set_diary(self, day, body, minutes=None):
        """집필 일지: 작가가 직접 적는 글과 (원하면) 직접 적는 작업 시간(분). 프로그램이 시간을 재지 않는다."""
        if not isinstance(body, str) or len(body) > 100_000: raise ValueError('invalid body')
        if minutes is not None and (not isinstance(minutes, int) or not 0 <= minutes <= 1440): raise ValueError('invalid minutes')
        d = _day(day)
        if not body.strip() and minutes is None: self.db.execute('DELETE FROM diary WHERE day=?', (d,)); return
        self.db.execute('INSERT INTO diary VALUES(?,?,?,?) ON CONFLICT(day) DO UPDATE SET body=excluded.body,minutes=excluded.minutes,modified=excluded.modified',
                        (d, body, minutes, datetime.now(timezone.utc).isoformat(timespec='seconds')))

    def diary_days(self):
        return [d for d, in self.db.execute('SELECT day FROM diary ORDER BY day')]

    # ------------------------------------------------------------ goals
    def add_goal(self, kind, title, target=0, *, unit='chars', style='bar', start=None, end=''):
        if kind not in GOAL_KINDS or style not in GOAL_STYLES or unit not in UNITS: raise ValueError('invalid goal')
        if not isinstance(title, str) or not title.strip() or len(title) > 200: raise ValueError('invalid title')
        if not isinstance(target, int) or not 0 <= target <= 100_000_000 or (kind != 'check' and target <= 0): raise ValueError('invalid target')
        s = _day(start or today()); e = _day(end) if end else ''
        if e and e < s: raise ValueError('end before start')
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM goal').fetchone()[0]; id = uid()
        self.db.execute('INSERT INTO goal VALUES(?,?,?,?,?,?,?,?,0,?,0)', (id, kind, title.strip(), target, unit, style, s, e, pos)); return id

    def goals(self, include_deleted=False):
        cols = ('id', 'kind', 'title', 'target', 'unit', 'style', 'start', 'end', 'done', 'position', 'deleted')
        return [dict(zip(cols, r)) for r in self.db.execute('SELECT * FROM goal WHERE ?=1 OR deleted=0 ORDER BY position', (int(include_deleted),))]

    def update_goal(self, id, **kw):
        g = next((x for x in self.goals() if x['id'] == id), None)
        if not g: raise ValueError('missing goal')
        allowed = {'title', 'target', 'style', 'done', 'end'}
        if set(kw) - allowed: raise ValueError('invalid field')
        if 'style' in kw and kw['style'] not in GOAL_STYLES: raise ValueError('invalid style')
        if 'title' in kw and (not isinstance(kw['title'], str) or not kw['title'].strip()): raise ValueError('invalid title')
        if 'target' in kw and (not isinstance(kw['target'], int) or not 0 <= kw['target'] <= 100_000_000): raise ValueError('invalid target')
        if 'end' in kw and kw['end']: kw['end'] = _day(kw['end'])
        for k, v in kw.items():
            col = {'end': 'end_day'}.get(k, k)
            self.db.execute(f'UPDATE goal SET {col}=? WHERE id=?', (int(v) if k == 'done' else v, id))

    def trash_goal(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('UPDATE goal SET deleted=1 WHERE id=?', (id,))

    def episode_progress(self):
        """완료 회차 = 작가가 상태를 '완료'로 지정한 회차 (글자 수로 자동 판정하지 않음)."""
        eps = self.episodes()
        return {'done': sum(1 for e in eps if e['meta'].get('status') == DONE_EPISODE), 'total': len(eps),
                'target': self.info().get('target_episodes')}

    def goal_progress(self, g, on=None):
        """(현재 값, 목표, 비율 0~1, 달성 여부). 체크리스트형은 작가가 직접 체크한 값."""
        d = on or today()
        if g['kind'] == 'daily': v = max(0, self.today_amount(g['unit'], d))
        elif g['kind'] == 'total': v = self.work_amount()[0 if g['unit'] == 'chars' else 1]
        elif g['kind'] == 'episodes': v = self.episode_progress()['done']
        else: v = 1 if g['done'] else 0
        t = g['target'] if g['kind'] != 'check' else 1
        return v, t, (min(1.0, v / t) if t else 0.0), v >= t

    def stamps(self, first, last, on=None):
        """완료 도장: 하루 분량 목표를 넘긴 날 (12-13 (20)). 휴식일·미래에는 찍지 않는다."""
        daily = [g for g in self.goals() if g['kind'] == 'daily']
        if not daily: return set()
        out = set()
        for g in daily:
            for k, amt, rest, fut in self.daily_amounts(first, last, g['unit'], on=on):
                if amt is not None and not fut and k >= g['start'] and (not g['end'] or k <= g['end']) and amt >= g['target']: out.add(k)
        return out

    def records_summary(self, on=None):
        """작품 목록·전체 작품 통계용 요약 (원고 본문 없이 숫자만)."""
        d = date.fromisoformat(_day(on or today()))
        c, n = self.work_amount()
        return {'chars': c, 'nonspace': n, 'today': self.today_amount('chars', d),
                'days': {k: a for k, a, *_ in self.daily_amounts(d - timedelta(days=365), d, 'chars', on=d) if a is not None}}
