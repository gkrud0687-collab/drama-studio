"""인물 사용자 정의 항목 (3-2: 사용자 정의 항목). 작가가 이름을 정하는 칸(예: 좌우명, 소지품) — 인물 하나에 30개까지.

작품 암호화 파일 안에 저장하고 기기 설정에는 남기지 않는다. 인물을 복제하면 함께 복제되고, 영구 삭제하면 함께 지워진다(외래 키).
이름·값은 작가가 쓴 글자 그대로이며 평가·추천 없음."""
from core import uid

MAX_FIELDS = 30
SCHEMA = 'CREATE TABLE IF NOT EXISTS char_field(id TEXT PRIMARY KEY,cid TEXT NOT NULL REFERENCES character(id),name TEXT NOT NULL,value TEXT NOT NULL,position INTEGER NOT NULL)'


class CharFieldsMixin:
    def _charfields_schema(self):
        self.db.execute(SCHEMA)

    def char_fields(self, cid):
        return [{'name': n, 'value': v} for n, v in self.db.execute('SELECT name,value FROM char_field WHERE cid=? ORDER BY position', (cid,))]

    def set_char_fields(self, cid, fields):
        """인물의 사용자 정의 항목을 통째로 바꾼다. 검사에 실패하면 아무것도 바꾸지 않는다."""
        if not self.db.execute('SELECT 1 FROM character WHERE id=? AND deleted=0', (cid,)).fetchone(): raise ValueError('missing character')
        if not isinstance(fields, list) or len(fields) > MAX_FIELDS: raise ValueError('invalid fields')
        clean = []
        for f in fields:
            if not isinstance(f, dict) or set(f) != {'name', 'value'} or not isinstance(f['name'], str) or not isinstance(f['value'], str): raise ValueError('invalid field')
            n = f['name'].strip()
            if not n or len(n) > 40 or '\n' in n or len(f['value']) > 2000: raise ValueError('invalid field')
            clean.append((n, f['value']))
        with self.edit():
            self.db.execute('DELETE FROM char_field WHERE cid=?', (cid,))
            for i, (n, v) in enumerate(clean, 1): self.db.execute('INSERT INTO char_field VALUES(?,?,?,?,?)', (uid(), cid, n, v, i))

    def char_field_names(self):
        """작품 전체 인물이 쓴 항목 이름 (처음 쓴 순서) — 다른 인물에 같은 항목을 불러올 때 쓴다."""
        out = []
        for (n,) in self.db.execute('SELECT f.name FROM char_field f JOIN character c ON c.id=f.cid WHERE c.deleted=0 ORDER BY f.rowid'):
            if n not in out: out.append(n)
        return out

    def duplicate_character(self, cid):
        new = super().duplicate_character(cid)
        for n, v, pos in self.db.execute('SELECT name,value,position FROM char_field WHERE cid=? ORDER BY position', (cid,)).fetchall():
            self.db.execute('INSERT INTO char_field VALUES(?,?,?,?,?)', (uid(), new, n, v, pos))
        return new
