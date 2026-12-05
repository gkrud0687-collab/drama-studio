"""회차·씬 관리 데이터 (05-1, 05-2, 05-3, 06, 12-11). Synthetic data only.

* 실제 순서(position)와 표시 번호는 분리한다. 표시 번호는 자동(순서대로 1, 2, 3…)이 기본이고,
  사용자가 직접 정한 번호/접미사(예: '3A')는 meta['number']에 따로 둔다. 순서 변경 시 자동 번호만 다시 계산.
* 진행 상태는 작가가 직접 지정한다. 글자 수로 완료를 자동 판정하지 않는다.
* 순서 이동·회차 간 이동·복제는 원고 블록 ID와 화자(인물 ID) 연결을 그대로 유지한다.
"""
import json, re
from core import uid

EP_STATES = ('기획 중', '작성 예정', '집필 중', '초고 완료', '수정 중', '검토 중', '완료', '보류')       # 12-11 색상 표
SCENE_STATES = ('미작성', '집필 중', '초고', '수정 중', '완료', '보류')                               # 05-3 (+사용자 정의)
DEFAULT_COLORS = {'기획 중': '#9EADC5', '작성 예정': '#C9C5BB', '집필 중': '#EED583', '초고 완료': '#C5D1AB',
                  '수정 중': '#B5ACD0', '검토 중': '#D7B9A0', '완료': '#A1A77B', '보류': '#C58F82',
                  # 씬 상태는 12-11 기본 색상 표의 대응 상태 색을 쓴다 (미작성→작성 예정, 초고→초고 완료)
                  '미작성': '#C9C5BB', '초고': '#C5D1AB'}
SPECIAL = ('', '회상', '상상', '몽타주', '전환', '꿈', 'Insert', '사용자 정의')
SCENE_TEXT = ('place', 'io', 'time', 'story_date', 'special', 'memo', 'summary', 'number', 'status')
SCENE_LIST = ('tags', 'planned')          # planned = 예정 등장인물 ID 목록 (실제 등장은 원고 화자에서 집계)
EP_TEXT = ('summary', 'memo', 'number', 'status')
EP_LIST = ('tags',)
EP_INT = ('target_chars', 'target_minutes')
SCHEMA = 'CREATE TABLE IF NOT EXISTS section_setting(key TEXT PRIMARY KEY,value TEXT NOT NULL);'
_HEX = re.compile(r'#[0-9A-Fa-f]{6}')


def _clean(meta, text, lists, ints=()):
    if not isinstance(meta, dict): raise ValueError('meta required')
    out = {}
    for k, v in meta.items():
        if k in text:
            if not isinstance(v, str) or len(v) > 20000: raise ValueError(f'invalid {k}')
        elif k in lists:
            if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v): raise ValueError(f'invalid {k}')
            v = list(dict.fromkeys(v))
        elif k in ints:
            if v is not None and (type(v) is not int or v < 0): raise ValueError(f'invalid {k}')
        else:
            raise ValueError(f'unknown field {k}')
        out[k] = v
    if 'number' in out and out['number'] and not re.fullmatch(r'[0-9A-Za-z가-힣\-_.]{1,12}', out['number']): raise ValueError('invalid number')
    return out


class SectionsMixin:
    def _sections_schema(self):
        self.db.executescript(SCHEMA)

    # ------------------------------------------------------------ settings (작품 데이터에 저장: 상태 색상)
    def status_colors(self):
        row = self.db.execute("SELECT value FROM section_setting WHERE key='status_colors'").fetchone()
        return dict(DEFAULT_COLORS, **(json.loads(row[0]) if row else {}))

    def set_status_color(self, status, color):
        if not isinstance(status, str) or not status.strip() or not isinstance(color, str) or not _HEX.fullmatch(color): raise ValueError('invalid colour')
        row = self.db.execute("SELECT value FROM section_setting WHERE key='status_colors'").fetchone()
        cur = json.loads(row[0]) if row else {}; cur[status] = color.upper()
        self.db.execute("INSERT INTO section_setting VALUES('status_colors',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(cur, ensure_ascii=False),))

    def reset_status_colors(self):
        self.db.execute("DELETE FROM section_setting WHERE key='status_colors'")

    # ------------------------------------------------------------ meta
    def episode_meta(self, episode):
        row = self.db.execute('SELECT data FROM episode_meta WHERE id=?', (episode,)).fetchone()
        return json.loads(row[0]) if row else {}

    def update_episode(self, episode, title=None, meta=None):
        if not self.db.execute('SELECT 1 FROM episode WHERE id=?', (episode,)).fetchone(): raise ValueError('missing episode')
        meta = _clean(meta or {}, EP_TEXT, EP_LIST, EP_INT)
        with self.edit():
            if title is not None: self.rename_episode(episode, title)
            if meta:
                m = self.episode_meta(episode); m.update(meta); self.set_meta('episode', episode, m)

    def update_scene_info(self, scene, heading=None, meta=None):
        """05-1 씬 정보. 제목 변경은 원고 본문을 바꾸지 않는다 (05-2)."""
        self._active_scene(scene)
        meta = _clean(meta or {}, SCENE_TEXT, SCENE_LIST)
        if 'planned' in meta:
            known = {r[0] for r in self.db.execute('SELECT id FROM character')}
            if not set(meta['planned']) <= known: raise ValueError('unknown character')
        with self.edit():
            if heading is not None:
                if not isinstance(heading, str) or not heading.strip(): raise ValueError('empty heading')
                self.db.execute('UPDATE scene SET heading=? WHERE id=?', (heading, scene))
            if meta:
                m = self.scene_meta(scene); m.update(meta); self.set_meta('scene', scene, m)

    # ------------------------------------------------------------ numbering (05-2 / 06)
    def numbering(self, episode=None):
        """표시 번호. episode=None이면 회차 번호. 반환: [(id, 표시 번호, 자동 번호, 사용자 지정 여부)], 경고 목록."""
        items = self.episodes() if episode is None else self.scenes(episode)
        out, seen, warnings = [], {}, []
        for i, it in enumerate(items, 1):
            user = (it['meta'].get('number') or '').strip()
            shown = user or str(i)
            out.append((it['id'], shown, i, bool(user)))
            seen.setdefault(shown, []).append(it['id'])
        for n, ids in seen.items():
            if len(ids) > 1: warnings.append(('duplicate', n, ids))
        nums = sorted(int(n) for n in seen if n.isdigit())
        if nums:
            missing = sorted(set(range(1, nums[-1] + 1)) - set(nums))
            if missing: warnings.append(('missing', ','.join(map(str, missing)), []))
        return out, warnings

    # ------------------------------------------------------------ ordering
    def _reposition(self, table, ids, where=None):
        # UNIQUE(position) 충돌을 피하려고 음수로 옮긴 뒤 1부터 다시 매긴다
        for i, id in enumerate(ids, 1): self.db.execute(f'UPDATE {table} SET position=? WHERE id=?', (-i, id))
        for i, id in enumerate(ids, 1): self.db.execute(f'UPDATE {table} SET position=? WHERE id=?', (i, id))

    def _all_scene_ids(self, episode):
        return [r[0] for r in self.db.execute('SELECT id FROM scene WHERE episode_id=? ORDER BY position', (episode,))]

    def reorder_episodes(self, ids):
        """활성 회차의 새 순서. 휴지통 회차는 상대 위치 그대로 뒤에 둔다."""
        active = [e['id'] for e in self.episodes()]
        if sorted(ids) != sorted(active) or len(set(ids)) != len(ids): raise ValueError('must list every active episode once')
        rest = [r[0] for r in self.db.execute('SELECT id FROM episode ORDER BY position') if r[0] not in active]
        with self.edit(): self._reposition('episode', list(ids) + rest)

    def reorder_scenes(self, episode, ids):
        active = [s['id'] for s in self.scenes(episode)]
        if sorted(ids) != sorted(active) or len(set(ids)) != len(ids): raise ValueError('must list every active scene once')
        rest = [i for i in self._all_scene_ids(episode) if i not in active]
        with self.edit(): self._reposition('scene', list(ids) + rest)

    def move_scene_to(self, scene, episode, index=None, *, confirmed=False):
        """회차 간 이동 (05-2: 사전 영향 확인). 원고·인물·설정 참조는 씬 ID를 따라가므로 그대로 보존된다."""
        self._active_scene(scene)
        if not any(e['id'] == episode for e in self.episodes()): raise ValueError('inactive episode')
        src = self.db.execute('SELECT episode_id FROM scene WHERE id=?', (scene,)).fetchone()[0]
        if src != episode and not confirmed: raise PermissionError('confirmation required')
        with self.edit():
            if src != episode:
                self.db.execute('UPDATE scene SET episode_id=?,position=(SELECT COALESCE(MAX(position),0)+1 FROM scene WHERE episode_id=?) WHERE id=?', (episode, episode, scene))
                self._reposition('scene', self._all_scene_ids(src))
            order = [s['id'] for s in self.scenes(episode) if s['id'] != scene]
            order.insert(len(order) if index is None else max(0, min(index, len(order))), scene)
            self.reorder_scenes(episode, order)

    # ------------------------------------------------------------ duplicate (05-3 / 06)
    def duplicate_scene_into(self, scene, episode=None, *, body=True, info=True, planned=True):
        """새 씬 ID. 원본 유지. 포함할 원고·정보·예정 인물 선택. 복제본은 원본 바로 뒤에 놓는다."""
        self._active_scene(scene)
        src_ep = self.db.execute('SELECT episode_id FROM scene WHERE id=?', (scene,)).fetchone()[0]
        episode = episode or src_ep
        with self.edit():
            heading = self.db.execute('SELECT heading FROM scene WHERE id=?', (scene,)).fetchone()[0]
            new = self.add_scene(episode, heading)
            m = self.scene_meta(scene)
            keep = {}
            if info: keep = {k: v for k, v in m.items() if k not in ('planned', 'number')}
            if planned and m.get('planned'): keep['planned'] = list(m['planned'])
            if keep: self.set_meta('scene', new, keep)
            if body:
                for id, kind, speaker, text in self.db.execute('SELECT id,kind,speaker,body FROM block WHERE scene_id=? ORDER BY position', (scene,)).fetchall():
                    b = self.add_block(new, kind, text, speaker)
                    x = self.db.execute('SELECT kind,label,style FROM block_extra WHERE id=?', (id,)).fetchone()
                    if x: self.db.execute('INSERT INTO block_extra VALUES(?,?,?,?)', (b, *x))
            if episode == src_ep:
                order = [s['id'] for s in self.scenes(episode) if s['id'] != new]
                order.insert(order.index(scene) + 1, new); self.reorder_scenes(episode, order)
        return new

    def insert_episode(self, title, after=None):
        """06: 선택한 회차 바로 뒤에 새 회차. after가 없거나 휴지통 회차면 맨 뒤."""
        with self.edit():
            new = self.add_episode(title)
            order = [e['id'] for e in self.episodes() if e['id'] != new]
            if after in order:
                order.insert(order.index(after) + 1, new); self.reorder_episodes(order)
        return new

    def search_episodes(self, query='', status=None):
        """06: 회차 검색·필터. 제목·표시 번호·요약·메모·태그 문자 일치, 띄어 쓴 낱말은 모두 포함 (AI 검색 없음)."""
        words = [x.casefold() for x in (query or '').split()]; out = []
        for e in self.episodes():
            m = e['meta']
            if status and (m.get('status') or '기획 중') != status: continue
            hay = ' '.join([e['title'], m.get('number', ''), m.get('summary', ''), m.get('memo', ''), ' '.join(m.get('tags', []))]).casefold()
            if all(w in hay for w in words): out.append(e['id'])
        return out

    def bulk_scene_meta(self, scenes, *, status=None, add_tags=(), remove_tags=()):
        """06/05-3: 여러 씬의 상태·태그를 한 번에. 원고·순서·다른 정보는 그대로. 바뀐 씬 수."""
        scenes = list(dict.fromkeys(scenes or []))
        for x in scenes: self._active_scene(x)
        if status is not None and (not isinstance(status, str) or not status.strip() or len(status) > 40): raise ValueError('invalid status')
        add = [t.strip() for t in add_tags if isinstance(t, str) and t.strip()]; rem = {t.strip() for t in remove_tags if isinstance(t, str) and t.strip()}
        n = 0
        with self.edit():
            for x in scenes:
                m = self.scene_meta(x); before = json.dumps(m, sort_keys=True, ensure_ascii=False)
                if status is not None: m['status'] = status.strip()
                if add or rem:
                    tags = [t for t in m.get('tags', []) if t not in rem]
                    m['tags'] = list(dict.fromkeys(tags + add))
                    if not m['tags']: m.pop('tags')
                if json.dumps(m, sort_keys=True, ensure_ascii=False) != before: self.set_meta('scene', x, m); n += 1
        return n

    def duplicate_episode(self, episode, *, body=True, info=True):
        """06: 회차 전체 복제. 회차·씬·블록 모두 새 ID, 원본 바로 뒤에 놓는다. body=원고 포함, info=회차·씬 정보 포함 (씬 제목·번호는 항상)."""
        if not any(e['id'] == episode for e in self.episodes()): raise ValueError('inactive episode')
        with self.edit():
            title = self.db.execute('SELECT title FROM episode WHERE id=?', (episode,)).fetchone()[0]
            new = self.add_episode(title + ' (복제)')
            m = {k: v for k, v in self.episode_meta(episode).items() if k != 'number'} if info else {}
            if m: self.set_meta('episode', new, m)
            for s in self.scenes(episode):
                c = self.duplicate_scene_into(s['id'], new, body=body, info=info, planned=info)
                n = self.scene_meta(s['id']).get('number')
                if n: m2 = self.scene_meta(c); m2['number'] = n; self.set_meta('scene', c, m2)
            order = [e['id'] for e in self.episodes() if e['id'] != new]
            order.insert(order.index(episode) + 1, new); self.reorder_episodes(order)
        return new

    # ------------------------------------------------------------ impact / stats
    def scene_stats(self, scene):
        """05-3: 씬별 글자 수·대사 수·실제 등장 인물(원고 화자 기준). 예상 시간은 기준 미확정이라 계산하지 않음."""
        blocks = self.blocks(scene)
        speakers = list(dict.fromkeys(b[2] for b in blocks if b[2]))
        return {'chars': sum(len(b[4]) for b in blocks), 'nonspace': sum(sum(not c.isspace() for c in b[4]) for b in blocks),
                'dialogues': sum(b[1] == 'dialogue' for b in blocks), 'blocks': len(blocks), 'actual': speakers}

    def episode_stats(self, episode):
        sc = self.scenes(episode); per = [self.scene_stats(s['id']) for s in sc]
        actual = list(dict.fromkeys(c for p in per for c in p['actual']))   # 중복 집계 방지
        return {'scenes': len(sc), 'chars': sum(p['chars'] for p in per), 'dialogues': sum(p['dialogues'] for p in per), 'actual': actual,
                'done_scenes': sum(1 for s in sc if s['meta'].get('status') == '완료')}

    def episode_target(self, episode, minutes=None):
        """06: 목표 대비. 목표가 없으면 None. minutes는 예상 러닝타임(미산정이면 None). 좋고 나쁨 판정 없음."""
        m = self.episode_meta(episode); es = self.episode_stats(episode)
        tc, tm = m.get('target_chars'), m.get('target_minutes')
        return {'chars': es['chars'], 'target_chars': tc, 'chars_pct': round(es['chars'] * 100 / tc) if tc else None,
                'minutes': minutes, 'target_minutes': tm, 'minutes_pct': round(minutes * 100 / tm) if tm and minutes is not None else None}

    def trash_impact(self, kind, id):
        """삭제 전 영향 안내 (05-3/06): 포함된 씬·블록·글자 수. 실제 삭제가 아니라 휴지통 이동."""
        scenes = [s['id'] for s in self.scenes(id)] if kind == 'episode' else [id]
        st = [self.scene_stats(s) for s in scenes]
        return {'scenes': len(scenes), 'blocks': sum(x['blocks'] for x in st), 'chars': sum(x['chars'] for x in st)}

    def search_sections(self, query='', status=None, place=None):
        """23: 상단 검색·필터. 제목·장소·요약·메모·태그 문자 일치 (AI 검색 없음)."""
        q = (query or '').casefold(); out = []
        for e in self.episodes():
            for s in self.scenes(e['id']):
                m = s['meta']
                if status and m.get('status', '미작성') != status: continue
                if place and m.get('place', '') != place: continue
                hay = ' '.join([s['heading'], m.get('place', ''), m.get('summary', ''), m.get('memo', ''), ' '.join(m.get('tags', []))]).casefold()
                if q and q not in hay: continue
                out.append(s['id'])
        return out
