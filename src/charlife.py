"""03-9 인물 수정 이력·휴지통·영구 삭제 (작품 파일 안에서만).

- 휴지통으로 옮긴 날을 기록해 보관 기간(7/30/60/90/180일·무기한)을 안내한다. 자동 영구 삭제는 하지 않는다.
- 영구 삭제는 휴지통에 있는 인물만, 이름을 그대로 입력해야 한다. 원고의 화자 표시 글자(label)와 대사 본문은 그대로 두고
  인물 연결만 끊는다(미연결 화자로 표시). 같은 이름의 다른 인물에 자동으로 다시 연결하지 않는다.
- 정보 수정 이력: 날짜·항목·이전 값·새 값 검색, 항목 하나 또는 그 시점 전체로 되돌리기(되돌린 것도 이력에 남음)."""
from datetime import datetime, timedelta
from works import load, now
from characters import KEYS

TRASH_DAYS = (7, 30, 60, 90, 180, 0)          # 0 = 무기한
LABEL = {k: k.split(':', 1)[1] for k in KEYS}


class CharLifeMixin:
    def _charlife_schema(self):
        self.db.execute('CREATE TABLE IF NOT EXISTS char_trash(cid TEXT PRIMARY KEY REFERENCES character(id),at TEXT NOT NULL)')

    def trash_character(self, cid, *, confirmed=False):
        super().trash_character(cid, confirmed=confirmed); self._charlife_schema()
        self.db.execute('INSERT INTO char_trash VALUES(?,?) ON CONFLICT(cid) DO UPDATE SET at=excluded.at', (cid, now()))

    def restore_character(self, cid, *, allow_duplicate=False):
        super().restore_character(cid, allow_duplicate=allow_duplicate); self._charlife_schema()
        self.db.execute('DELETE FROM char_trash WHERE cid=?', (cid,))

    # ------------------------------------------------------------ 휴지통
    def char_trash_rows(self, days=30, today=None):
        """[{'cid','name','role','at','expired','lines','scenes'}] — 지운 날 기록이 없는 옛 항목은 at=''."""
        self._charlife_schema(); today = today or datetime.now().astimezone()
        at = dict(self.db.execute('SELECT cid,at FROM char_trash'))
        out = []
        for c in self.characters(include_deleted=True):
            if not c['deleted']: continue
            when = at.get(c['id'], ''); n, sc = self.impact(c['id']); expired = False
            if days and when:
                try: expired = datetime.fromisoformat(when) + timedelta(days=days) < today
                except ValueError: expired = False
            out.append({'cid': c['id'], 'name': c['name'], 'role': c['role'], 'at': when, 'expired': expired, 'lines': n, 'scenes': sc})
        return sorted(out, key=lambda r: (r['at'] or '', r['name']), reverse=True)

    def purge_character(self, cid, typed_name, *, confirmed=False):
        """휴지통 인물 영구 삭제. 원고 화자 글자는 남기고 연결만 끊는다. 돌려주는 값: 연결을 끊은 대사 수."""
        row = self.db.execute('SELECT name,deleted FROM character WHERE id=?', (cid,)).fetchone()
        if not row: raise ValueError('missing character')
        if not row[1]: raise ValueError('only trashed characters')
        if not confirmed or typed_name != row[0]: raise ValueError('name confirmation required')
        self._charlife_schema()
        with self.edit():
            ids = [b for (b,) in self.db.execute('SELECT id FROM block WHERE speaker=?', (cid,))]
            for b in ids:      # 화자 글자 보존: 따로 적은 표시 글자가 없으면 지금 이름을 글자로 남긴다
                self.db.execute("INSERT INTO block_extra(id,kind,label,style) VALUES(?,'dialogue',?,'') "
                                "ON CONFLICT(id) DO UPDATE SET label=CASE WHEN label='' THEN excluded.label ELSE label END", (b, row[0]))
            n = self.db.execute('UPDATE block SET speaker=NULL WHERE speaker=?', (cid,)).rowcount
            self._delete_refs('character', 'id', cid, depth=0)
            self.db.execute('DELETE FROM character WHERE id=?', (cid,))
        return n

    def _delete_refs(self, table, col, value, depth):
        """table.col=value 행을 가리키는 다른 표의 행을 외래 키를 따라 지운다(원고 block은 위에서 연결만 끊음)."""
        if depth > 4: raise ValueError('reference chain too deep')
        tables = [t for (t,) in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for t in tables:
            if t == 'block': continue
            for f in self.db.execute(f'PRAGMA foreign_key_list("{t}")').fetchall():
                if f[2] != table or (f[4] or 'id') != col: continue
                src = f[3]
                children = [r[0] for r in self.db.execute(f'SELECT rowid FROM "{t}" WHERE "{src}"=?', (value,))]
                parents = {p[4] or 'id' for tt in tables for p in self.db.execute(f'PRAGMA foreign_key_list("{tt}")').fetchall() if p[2] == t}
                for rid in children:
                    for pc in parents:
                        v = self.db.execute(f'SELECT "{pc}" FROM "{t}" WHERE rowid=?', (rid,)).fetchone()
                        if v: self._delete_refs(t, pc, v[0], depth + 1)
                    self.db.execute(f'DELETE FROM "{t}" WHERE rowid=?', (rid,))

    # ------------------------------------------------------------ 수정 이력
    def profile_changes(self, cid, query=''):
        """[{'id','at','field','key','old','new'}] 최근 것부터. query는 날짜·항목·값에서 찾는다."""
        q = (query or '').strip().lower(); out = []
        for hid, at, old, new in self.db.execute('SELECT id,at,old,new FROM profile_history WHERE cid=? ORDER BY rowid DESC', (cid,)):
            o, n = load(old), load(new)
            for k in KEYS:
                if (o.get(k) or '') != (n.get(k) or ''):
                    e = {'id': hid, 'at': at, 'field': LABEL[k], 'key': k, 'old': o.get(k) or '', 'new': n.get(k) or ''}
                    if not q or any(q in str(e[x]).lower() for x in ('at', 'field', 'old', 'new')): out.append(e)
        return out

    def restore_profile_field(self, cid, hist_id, key, *, allow_duplicate=False):
        row = self.db.execute('SELECT old FROM profile_history WHERE id=? AND cid=?', (hist_id, cid)).fetchone()
        if not row or key not in KEYS: raise ValueError('missing history')
        self.update_profile(cid, {key: load(row[0]).get(key) or ''}, allow_duplicate=allow_duplicate)

    def restore_profile_all(self, cid, hist_id, *, allow_duplicate=False):
        """그 수정 직전 상태로 프로필 전체를 되돌린다(ID·이미지·원고 연결은 그대로)."""
        row = self.db.execute('SELECT old FROM profile_history WHERE id=? AND cid=?', (hist_id, cid)).fetchone()
        if not row: raise ValueError('missing history')
        old = load(row[0]); self.update_profile(cid, {k: old.get(k) or '' for k in KEYS if k != 'A:역할' or old.get(k)}, allow_duplicate=allow_duplicate)
