"""회차·씬 영구 삭제 (06: 휴지통 보관 후, 작가가 제목을 직접 입력해 확인할 때만). 통신·AI 없음.

* 휴지통에 있는 회차·씬만 지울 수 있다. 회차를 지우면 그 안의 씬·원고 블록·씬 이미지·등장 방식·북마크·수정 표시가 함께 지워진다.
* 다른 자료의 연결(작품 기획 자료·할 일·복선 위치·인물 시기 범위)은 지워진 대상만 조용히 끊는다. 연결된 자료 자체는 그대로 둔다.
* 대사 보관함의 원본 대사 연결과 대사 교체 기록은 해당 블록 연결만 끊는다. 대사 글자는 보관함에 남는다.
* 작가가 따로 저장해 둔 원고 버전(스냅샷)은 바뀌지 않는다. 그 안에는 지운 원고가 남아 있다.
* 모든 변경은 한 묶음(실패하면 전부 되돌림)이다. 사전 백업은 화면 쪽에서 만든다.
"""
import json


class SectionPurgeMixin:
    def _has_table(self, name):
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None

    def purge_impact(self, kind, id):
        """영구 삭제 전 안내: 지워질 씬·블록·글자 수와 끊어질 연결 수. 읽기만 한다."""
        imp = self.trash_impact(kind, id)
        scenes = self._purge_scene_ids(kind, id)
        gone = set(scenes) | ({id} if kind == 'episode' else set())
        imp['links'] = sum(1 for _ in self._linked_materials(gone)) + sum(1 for (l,) in self.db.execute('SELECT link FROM todo') if json.loads(l or '{}').get('id') in gone)
        return imp

    def _purge_scene_ids(self, kind, id):
        if kind == 'episode': return [r[0] for r in self.db.execute('SELECT id FROM scene WHERE episode_id=?', (id,))]
        return [id]

    def _linked_materials(self, ids):
        for mid, data in self.db.execute('SELECT id,data FROM material'):
            d = json.loads(data)
            if any(l.get('id') in ids for l in d.get('links', [])) or d.get('planted') in ids or d.get('payoff') in ids: yield mid

    def purge_section(self, kind, id, typed_title, *, confirmed=False):
        """휴지통의 회차·씬을 영구 삭제한다. 돌려주는 값: {'scenes','blocks'}."""
        if kind not in ('episode', 'scene'): raise ValueError('invalid kind')
        table, meta = ('episode', 'episode_meta') if kind == 'episode' else ('scene', 'scene_meta')
        col = 'title' if kind == 'episode' else 'heading'
        row = self.db.execute(f'SELECT {col} FROM {table} WHERE id=?', (id,)).fetchone()
        if not row: raise ValueError('missing section')
        if not self.db.execute(f'SELECT 1 FROM {meta} WHERE id=? AND deleted=1', (id,)).fetchone(): raise ValueError('only trashed sections')
        if not confirmed or typed_title != row[0]: raise ValueError('title confirmation required')
        scenes = self._purge_scene_ids(kind, id); gone = set(scenes) | ({id} if kind == 'episode' else set())
        with self.edit():
            blocks = [b for s in scenes for (b,) in self.db.execute('SELECT id FROM block WHERE scene_id=?', (s,))]
            for b in blocks:
                self.db.execute('DELETE FROM block_extra WHERE id=?', (b,))
                if self._has_table('line_swap'): self.db.execute('DELETE FROM line_swap WHERE block=?', (b,))
                if self._has_table('char_line'): self.db.execute("UPDATE char_line SET block='' WHERE block=?", (b,))
            for s in scenes:
                self.db.execute('DELETE FROM block WHERE scene_id=?', (s,))
                for t, c in (('scene_appearance', 'scene_id'), ('bookmark', 'scene_id'), ('revmark', 'scene_id'), ('scene_image', 'scene')):
                    if self._has_table(t): self.db.execute(f'DELETE FROM {t} WHERE {c}=?', (s,))
                self.db.execute('DELETE FROM scene_meta WHERE id=?', (s,)); self.db.execute('DELETE FROM scene WHERE id=?', (s,))
            if kind == 'episode':
                self.db.execute('DELETE FROM episode_meta WHERE id=?', (id,)); self.db.execute('DELETE FROM episode WHERE id=?', (id,))
            # 다른 자료의 연결 끊기 (자료는 그대로)
            for mid, data in self.db.execute('SELECT id,data FROM material').fetchall():
                d = json.loads(data); new = dict(d)
                if 'links' in d: new['links'] = [l for l in d['links'] if l.get('id') not in gone]
                for k in ('planted', 'payoff'):
                    if d.get(k) in gone: new[k] = None
                if new != d: self.db.execute('UPDATE material SET data=? WHERE id=?', (json.dumps(new, ensure_ascii=False), mid))
            for tid, link in self.db.execute('SELECT id,link FROM todo').fetchall():
                if json.loads(link or '{}').get('id') in gone: self.db.execute("UPDATE todo SET link='{}' WHERE id=?", (tid,))
            if self._has_table('char_period'):
                for col_ in ('start_ep', 'end_ep'):
                    for g in gone: self.db.execute(f"UPDATE char_period SET {col_}='' WHERE {col_}=?", (g,))
        return {'scenes': len(scenes), 'blocks': len(blocks)}
