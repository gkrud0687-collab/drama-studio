"""설정 자료 참고 이미지 (07 장소 등 참고 이미지, 12-12 표시 정책 (13) 등록 시 표시 (14) 클릭 시 원본 확대 (15) 미등록 이미지 영역 숨김).

씬 참고 이미지(sceneimages.py)와 같은 방식: 사용자가 직접 고른 로컬 파일을 화면 계층이 메타데이터 없는 PNG로 다시 그려 넘기고,
여기서는 PNG 서명·크기만 검사해 작품 암호화 파일 안에 저장한다. 원본 파일·경로는 저장하지 않는다. 네트워크·AI 없음.
"""
import hashlib
from datetime import datetime, timezone
from core import uid
from covers import check_png

MAX_PER_MATERIAL = 10
MAX_PER_WORK = 400
SCHEMA = '''CREATE TABLE IF NOT EXISTS material_image(id TEXT PRIMARY KEY,material TEXT NOT NULL REFERENCES material(id),title TEXT NOT NULL,
hidden INTEGER NOT NULL DEFAULT 0,position INTEGER NOT NULL,png BLOB NOT NULL,sha256 TEXT NOT NULL,width INTEGER NOT NULL,height INTEGER NOT NULL,created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS material_image_material ON material_image(material);'''


class MaterialImagesMixin:
    def _materialimages_schema(self):
        self.db.executescript(SCHEMA)

    def material_images(self, material, with_png=False):
        cols = 'id,title,hidden,position,width,height,sha256' + (',png' if with_png else '')
        out = []
        for r in self.db.execute(f'SELECT {cols} FROM material_image WHERE material=? ORDER BY position', (material,)):
            d = {'id': r[0], 'title': r[1], 'hidden': bool(r[2]), 'position': r[3], 'width': r[4], 'height': r[5], 'sha256': r[6]}
            if with_png: d['png'] = bytes(r[7])
            out.append(d)
        return out

    def material_cover_map(self):
        """{자료 ID: (sha256, png)} — 숨기지 않은 첫 이미지 (카드 표시용). 없으면 키가 없어 카드에 이미지 영역이 안 생긴다 (15)."""
        out = {}
        for m, h, png in self.db.execute('SELECT material,sha256,png FROM material_image WHERE hidden=0 ORDER BY material,position'):
            out.setdefault(m, (h, bytes(png)))
        return out

    def add_material_image(self, material, png, title=''):
        if not self.db.execute('SELECT 1 FROM material WHERE id=? AND deleted=0', (material,)).fetchone(): raise ValueError('missing material')
        if not isinstance(title, str) or len(title) > 200: raise ValueError('invalid title')
        w, h = check_png(png)
        if self.db.execute('SELECT COUNT(*) FROM material_image WHERE material=?', (material,)).fetchone()[0] >= MAX_PER_MATERIAL: raise ValueError('too many images')
        if self.db.execute('SELECT COUNT(*) FROM material_image').fetchone()[0] >= MAX_PER_WORK: raise ValueError('too many images')
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM material_image WHERE material=?', (material,)).fetchone()[0]
        id = uid()
        self.db.execute('INSERT INTO material_image VALUES(?,?,?,?,?,?,?,?,?,?)', (id, material, title.strip(), 0, pos, bytes(png), hashlib.sha256(png).hexdigest(), w, h,
                                                                                datetime.now(timezone.utc).isoformat(timespec='seconds')))
        return id

    def material_image_png(self, id):
        r = self.db.execute('SELECT png FROM material_image WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        return bytes(r[0])

    def set_material_image(self, id, *, hidden=None, title=None):
        if hidden is not None:
            if not isinstance(hidden, bool): raise ValueError('invalid hidden')
            if self.db.execute('UPDATE material_image SET hidden=? WHERE id=?', (int(hidden), id)).rowcount != 1: raise ValueError('missing image')
        if title is not None:
            if not isinstance(title, str) or len(title) > 200: raise ValueError('invalid title')
            if self.db.execute('UPDATE material_image SET title=? WHERE id=?', (title.strip(), id)).rowcount != 1: raise ValueError('missing image')

    def move_material_image(self, id, step):
        r = self.db.execute('SELECT material FROM material_image WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        ids = [i for i, in self.db.execute('SELECT id FROM material_image WHERE material=? ORDER BY position', (r[0],))]
        i = ids.index(id); j = max(0, min(len(ids) - 1, i + step)); ids.insert(j, ids.pop(i))
        for n, x in enumerate(ids, 1): self.db.execute('UPDATE material_image SET position=? WHERE id=?', (n, x))

    def delete_material_image(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        if self.db.execute('DELETE FROM material_image WHERE id=?', (id,)).rowcount != 1: raise ValueError('missing image')

    def duplicate_material(self, id):
        new = super().duplicate_material(id)        # 자료 복제 시 참고 이미지도 새 ID로 함께 복제
        for t, hd, pos, png, h, w_, h_, c in self.db.execute('SELECT title,hidden,position,png,sha256,width,height,created FROM material_image WHERE material=? ORDER BY position', (id,)).fetchall():
            self.db.execute('INSERT INTO material_image VALUES(?,?,?,?,?,?,?,?,?,?)', (uid(), new, t, hd, pos, png, h, w_, h_, c))
        return new
