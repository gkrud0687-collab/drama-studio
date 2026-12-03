"""등장인물 이미지 (3-1, 3-2, 3-4, 12-7, 12-8, 12-9). Synthetic data only. 네트워크·AI 없음.

* 대표 이미지 1장 + 참고 이미지 여러 장(얼굴·전신·머리·의상·소품·기타·사용자 정의 분류, 제목·설명·순서).
* 사용자가 직접 고른 로컬 파일만. 화면 계층이 Qt로 다시 그린 PNG(메타데이터 제거)를 넘기고,
  이 계층은 PNG 서명·크기만 검사해 **작품 암호화 파일 안**에 저장한다. 원본 파일·경로는 저장하지 않고 원본은 바꾸지 않는다.
* 등록하지 않으면 화면은 기본 실루엣을 쓴다. 인물을 복제하면 이미지도 함께 복제, 휴지통 이동·복원 때 이미지는 그대로 남는다.
"""
import hashlib
from datetime import datetime, timezone
from core import uid
from covers import check_png

REF_CATEGORIES = ('얼굴', '전신', '머리', '의상', '소품', '기타')
MAX_REFS_PER_CHARACTER = 30
MAX_IMAGES_PER_WORK = 400
SCHEMA = '''CREATE TABLE IF NOT EXISTS character_image(id TEXT PRIMARY KEY,cid TEXT NOT NULL REFERENCES character(id),main INTEGER NOT NULL,
category TEXT NOT NULL,title TEXT NOT NULL,note TEXT NOT NULL,position INTEGER NOT NULL,png BLOB NOT NULL,sha256 TEXT NOT NULL,
width INTEGER NOT NULL,height INTEGER NOT NULL,created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS character_image_cid ON character_image(cid);'''


def _now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _text(v, n):
    if not isinstance(v, str) or len(v) > n: raise ValueError('invalid text')
    return v


def _category(c):
    """기본 분류 6종 또는 사용자 정의 분류(직접 입력한 짧은 이름)."""
    if not isinstance(c, str) or not c.strip() or len(c.strip()) > 20: raise ValueError('invalid category')
    return c.strip()


class CharImagesMixin:
    def _charimages_schema(self):
        self.db.executescript(SCHEMA)

    def _check_character(self, cid):
        if not self.db.execute('SELECT 1 FROM character WHERE id=?', (cid,)).fetchone(): raise ValueError('missing character')

    def _check_total(self):
        if self.db.execute('SELECT COUNT(*) FROM character_image').fetchone()[0] >= MAX_IMAGES_PER_WORK: raise ValueError('too many images')

    # ------------------------------------------------------------ representative image (대표 이미지 1장)
    def main_image(self, cid):
        r = self.db.execute('SELECT png FROM character_image WHERE cid=? AND main=1', (cid,)).fetchone()
        return bytes(r[0]) if r else None

    def main_image_map(self):
        """{인물 ID: (sha256, png)} — 목록·관계도·자동완성 표시용."""
        return {cid: (h, bytes(png)) for cid, h, png in self.db.execute('SELECT cid,sha256,png FROM character_image WHERE main=1')}

    def set_main_image(self, cid, png):
        self._check_character(cid); w, h = check_png(png)
        self.db.execute('SAVEPOINT charimg')
        try:
            old = self.db.execute('SELECT id FROM character_image WHERE cid=? AND main=1', (cid,)).fetchone()
            if old: self.db.execute('DELETE FROM character_image WHERE id=?', (old[0],))
            else: self._check_total()
            self.db.execute('INSERT INTO character_image VALUES(?,?,1,?,?,?,0,?,?,?,?,?)',
                            (uid(), cid, '대표', '', '', bytes(png), hashlib.sha256(png).hexdigest(), w, h, _now()))
            self.db.execute('RELEASE charimg')
        except Exception:
            self.db.execute('ROLLBACK TO charimg'); self.db.execute('RELEASE charimg'); raise

    def delete_main_image(self, cid, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('DELETE FROM character_image WHERE cid=? AND main=1', (cid,))

    # ------------------------------------------------------------ reference images (참고 이미지)
    def ref_images(self, cid, with_png=True):
        cols = 'id,category,title,note,position,width,height,created' + (',png' if with_png else '')
        out = []
        for r in self.db.execute(f'SELECT {cols} FROM character_image WHERE cid=? AND main=0 ORDER BY position,created,id', (cid,)):
            d = dict(zip(('id', 'category', 'title', 'note', 'position', 'width', 'height', 'created'), r[:8]))
            if with_png: d['png'] = bytes(r[8])
            out.append(d)
        return out

    def add_ref_image(self, cid, png, category='기타', title='', note=''):
        self._check_character(cid); w, h = check_png(png); category = _category(category); _text(title, 100); _text(note, 1000)
        if len(self.ref_images(cid, False)) >= MAX_REFS_PER_CHARACTER: raise ValueError('too many reference images')
        self._check_total()
        pos = self.db.execute('SELECT COALESCE(MAX(position),-1)+1 FROM character_image WHERE cid=? AND main=0', (cid,)).fetchone()[0]
        id = uid()
        self.db.execute('INSERT INTO character_image VALUES(?,?,0,?,?,?,?,?,?,?,?,?)',
                        (id, cid, category, title, note, pos, bytes(png), hashlib.sha256(png).hexdigest(), w, h, _now()))
        return id

    def image_png(self, id):
        r = self.db.execute('SELECT png FROM character_image WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        return bytes(r[0])

    def update_ref_image(self, id, category=None, title=None, note=None):
        if not self.db.execute('SELECT 1 FROM character_image WHERE id=? AND main=0', (id,)).fetchone(): raise ValueError('missing image')
        if category is not None: self.db.execute('UPDATE character_image SET category=? WHERE id=?', (_category(category), id))
        if title is not None: self.db.execute('UPDATE character_image SET title=? WHERE id=?', (_text(title, 100), id))
        if note is not None: self.db.execute('UPDATE character_image SET note=? WHERE id=?', (_text(note, 1000), id))

    def move_ref_image(self, id, step):
        r = self.db.execute('SELECT cid FROM character_image WHERE id=? AND main=0', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        ids = [x['id'] for x in self.ref_images(r[0], False)]; i = ids.index(id); j = max(0, min(len(ids) - 1, i + step))
        ids.insert(j, ids.pop(i))
        for n, x in enumerate(ids): self.db.execute('UPDATE character_image SET position=? WHERE id=?', (n, x))

    def make_ref_main(self, id):
        """참고 이미지를 대표 이미지로 지정 (참고 이미지는 그대로 둔다)."""
        r = self.db.execute('SELECT cid,png FROM character_image WHERE id=? AND main=0', (id,)).fetchone()
        if not r: raise ValueError('missing image')
        self.set_main_image(r[0], bytes(r[1]))

    def delete_ref_image(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('DELETE FROM character_image WHERE id=? AND main=0', (id,))

    def image_counts(self):
        """{인물 ID: (대표 유무, 참고 이미지 수)}"""
        out = {}
        for cid, main, n in self.db.execute('SELECT cid,main,COUNT(*) FROM character_image GROUP BY cid,main'):
            m, refs = out.get(cid, (False, 0)); out[cid] = (m or bool(main), refs + (0 if main else n))
        return out

    # ------------------------------------------------------------ duplicate (03-9: 이미지 포함 복제)
    def duplicate_character(self, cid):
        new = super().duplicate_character(cid)
        for r in self.db.execute('SELECT main,category,title,note,position,png,sha256,width,height FROM character_image WHERE cid=? ORDER BY main DESC,position', (cid,)).fetchall():
            self.db.execute('INSERT INTO character_image VALUES(?,?,?,?,?,?,?,?,?,?,?,?)', (uid(), new, *r, _now()))
        return new
