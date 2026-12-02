"""찾기·바꾸기 (04-2: 정확/부분/대소문자/범위, 미리보기·승인·사전 백업·undo). 문자 일치만, AI·추론 없음.

* 범위: 현재 씬 / 현재 회차 / 작품 전체(휴지통 제외)
* 대상: 원고 블록 본문만. 인물 이름·ID·씬 제목은 바꾸지 않는다 (이름 변경으로 본문 자동 수정 금지 원칙).
* 바꾸기는 사용자가 승인한 일치 항목만, 블록 단위 하나의 savepoint로 적용하고 되돌리기 기록을 돌려준다.
"""
import re

SCOPES = ('scene', 'episode', 'work')


def _pattern(query, *, whole_word=False, case=False):
    if not isinstance(query, str) or not query: raise ValueError('query required')
    if len(query) > 500: raise ValueError('query too long')
    p = re.escape(query)
    if whole_word: p = r'(?<![\w])' + p + r'(?![\w])'   # 정확 일치 = 앞뒤가 글자·숫자가 아닌 단어 단위 [해석]
    return re.compile(p, 0 if case else re.IGNORECASE)


class FindReplaceMixin:
    def _scope_scenes(self, scope, scene=None, episode=None):
        if scope not in SCOPES: raise ValueError('invalid scope')
        if scope == 'scene':
            if not scene: raise ValueError('scene required')
            self._active_scene(scene); return [scene]
        if scope == 'episode':
            if not episode: raise ValueError('episode required')
            return [s['id'] for s in self.scenes(episode)]
        return [s['id'] for e in self.episodes() for s in self.scenes(e['id'])]

    def find_text(self, query, scope='work', *, scene=None, episode=None, whole_word=False, case=False, limit=5000):
        """일치 목록: dict(n, scene, heading, block, start, end, before, match, after). 원고는 바꾸지 않는다."""
        rx = _pattern(query, whole_word=whole_word, case=case); out = []
        for sid in self._scope_scenes(scope, scene, episode):
            heading = self.db.execute('SELECT heading FROM scene WHERE id=?', (sid,)).fetchone()[0]
            for bid, _k, _sp, _lab, body, _st in self.blocks(sid):
                for m in rx.finditer(body):
                    out.append({'n': len(out), 'scene': sid, 'heading': heading, 'block': bid, 'start': m.start(), 'end': m.end(),
                                'before': body[max(0, m.start() - 20):m.start()], 'match': m.group(0), 'after': body[m.end():m.end() + 20]})
                    if len(out) >= limit: return out
        return out

    def replace_matches(self, matches, replacement):
        """승인된 일치 항목만 바꾼다. 일치 위치의 글자가 그 사이 달라졌으면 전체를 취소한다 (원고 보호).
        반환: undo 기록 [(block, 이전 본문, 새 본문)]."""
        if not isinstance(replacement, str) or len(replacement) > 5000: raise ValueError('invalid replacement')
        by_block = {}
        for m in matches: by_block.setdefault(m['block'], []).append(m)
        undo = []
        self.db.execute('SAVEPOINT find_replace')
        try:
            for bid, ms in by_block.items():
                row = self.db.execute('SELECT body FROM block WHERE id=?', (bid,)).fetchone()
                if not row: raise ValueError('block changed')
                body = row[0]; new = body
                for m in sorted(ms, key=lambda x: x['start'], reverse=True):
                    if new[m['start']:m['end']] != m['match']: raise ValueError('text changed since preview')
                    new = new[:m['start']] + replacement + new[m['end']:]
                if sorted((m['start'], m['end']) for m in ms) != sorted(set((m['start'], m['end']) for m in ms)): raise ValueError('duplicate match')
                self.db.execute('UPDATE block SET body=? WHERE id=?', (new, bid)); undo.append((bid, body, new))
            self.db.execute('RELEASE find_replace')
        except Exception:
            self.db.execute('ROLLBACK TO find_replace'); self.db.execute('RELEASE find_replace'); raise
        return undo

    def undo_replace(self, undo):
        """바꾸기 한 번을 통째로 되돌린다. 그 뒤 다시 편집된 블록이 있으면 전체를 거부한다."""
        self.db.execute('SAVEPOINT undo_replace')
        try:
            for bid, old, new in undo:
                row = self.db.execute('SELECT body FROM block WHERE id=?', (bid,)).fetchone()
                if not row or row[0] != new: raise ValueError('edited after replace')
                self.db.execute('UPDATE block SET body=? WHERE id=?', (old, bid))
            self.db.execute('RELEASE undo_replace')
        except Exception:
            self.db.execute('ROLLBACK TO undo_replace'); self.db.execute('RELEASE undo_replace'); raise
