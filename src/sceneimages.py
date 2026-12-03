"""씬 참고 이미지 (12-11 (17): 등록하면 씬 카드에 표시, 개별 숨김 가능). 네트워크·AI 없음.

사용자가 직접 고른 로컬 파일을 화면 계층이 메타데이터 없는 PNG로 다시 그려 넘기고, 여기서는 PNG 서명·크기만 검사해
작품 암호화 파일 안에 저장한다. 원본 파일·경로는 저장하지 않는다. 미등록이면 카드에 이미지 영역이 없다.
"""
import hashlib
from datetime import datetime, timezone
from core import uid
from covers import check_png

MAX_PER_SCENE = 10
MAX_PER_WORK = 400
SCHEMA = '''CREATE TABLE IF NOT EXISTS scene_image(id TEXT PRIMARY KEY,scene TEXT NOT NULL REFERENCES scene(id),title TEXT NOT NULL,
hidden INTEGER NOT NULL DEFAULT 0,position INTEGER NOT NULL,png BLOB NOT NULL,sha256 TEXT NOT NULL,width INTEGER NOT NULL,height INTEGER NOT NULL,created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS scene_image_scene ON scene_image(scene);'''


class SceneImagesMixin:
    def _sceneimages_schema(self):
        self.db.executescript(SCHEMA)

    def scene_images(self, scene, with_png=False):
        cols = 'id,title,hidden,position,width,height,sha256' + (',png' if with_png else '')
        out = []
        for r in self.db.execute(f'SELECT {cols} FROM scene_image WHERE scene=? ORDER BY position', (scene,)):
            d = {'id': r[0], 'title': r[1], 'hidden': bool(r[2]), 'position': r[3], 'width': r[4], 'height': r[5], 'sha256': r[6]}
            if with_png: d['png'] = bytes(r[7])
            out.append(d)
        return out

    def scene_cover_map(self):
        """{씬 ID: (sha256, png)} — 숨기지 않은 첫 이미지 (카드 표시용)."""
        out = {}
        for s, h, png in self.db.execute('SELECT scene,sha256,png FROM scene_image WHERE hidden=0 ORDER BY scene,position'):
            out.setdefault(s, (h, bytes(png)))
        return out

    def add_scene_image(self, scene, png, title=''):
        if not self.db.execute('SELECT 1 FROM scene WHERE id=?', (scene,)).fetchone(): raise ValueError('missing scene')
        if not isinstance(title, str) or len(title) > 200: raise ValueError('invalid title')
        w, h = check_png(png)
        if self.db.execute('SELECT COUNT(*) FROM scene_image WHERE scene=?', (scene,)).fetchone()[0] >= MAX_PER_SCENE: raise ValueError('too many images')
        if self.db.execute('SELECT COUNT(*) FROM scene_image').fetchone()[0] >= MAX_PER_WORK: raise ValueError('too many images')
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM scene_image WHERE scene=?', (scene,)).fetchone()[0]
        id = uid()
        self.db.execute('INSERT INTO scene_image VALUES(?,?,?,?,?,?,?,?,?,?)', (id, scene, title.strip(), 0, pos, bytes(png), hashlib.sha256(png).hexdigest(), w, h,
                                                                             datetime.now(timezone.utc).isoformat(timespec='seconds')))
        return id

    def scene_image_png(self, id):
        r = self.db.execute('SELECT png FROM scene_image WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        return bytes(r[0])

    def set_scene_image(self, id, *, hidden=None, title=None):
        if hidden is not None:
            if not isinstance(hidden, bool): raise ValueError('invalid hidden')
            if self.db.execute('UPDATE scene_image SET hidden=? WHERE id=?', (int(hidden), id)).rowcount != 1: raise ValueError('missing image')
        if title is not None:
            if not isinstance(title, str) or len(title) > 200: raise ValueError('invalid title')
            if self.db.execute('UPDATE scene_image SET title=? WHERE id=?', (title.strip(), id)).rowcount != 1: raise ValueError('missing image')

    def move_scene_image(self, id, step):
        r = self.db.execute('SELECT scene FROM scene_image WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        ids = [i for i, in self.db.execute('SELECT id FROM scene_image WHERE scene=? ORDER BY position', (r[0],))]
        i = ids.index(id); j = max(0, min(len(ids) - 1, i + step)); ids.insert(j, ids.pop(i))
        for n, x in enumerate(ids, 1): self.db.execute('UPDATE scene_image SET position=? WHERE id=?', (n, x))

    def delete_scene_image(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        if self.db.execute('DELETE FROM scene_image WHERE id=?', (id,)).rowcount != 1: raise ValueError('missing image')

    def duplicate_scene_into(self, scene, episode=None, *, body=True, info=True, planned=True):
        new = super().duplicate_scene_into(scene, episode, body=body, info=info, planned=planned)
        if info:     # 장면 정보와 함께 참고 이미지도 복제 (새 ID)
            for t, hd, pos, png, h, w_, h_, c in self.db.execute('SELECT title,hidden,position,png,sha256,width,height,created FROM scene_image WHERE scene=? ORDER BY position', (scene,)).fetchall():
                self.db.execute('INSERT INTO scene_image VALUES(?,?,?,?,?,?,?,?,?,?)', (uid(), new, t, hd, pos, png, h, w_, h_, c))
        return new
