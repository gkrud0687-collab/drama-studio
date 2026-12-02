"""작품 표지 (12-5: 자동 표지 기본 + 사용자 이미지 등록).

* 자동 표지: 제공 배경 3종 또는 단색 배경 + 제목·저자를 프로그램이 그림 (cover = 'auto:1'..'auto:3' | 'color:#RRGGBB', '' = auto:1).
* 사용자 이미지: 사용자가 직접 고른 로컬 파일 1개만. 화면 계층이 Qt로 다시 그려서(메타데이터 제거)
  PNG로 넘기고, 이 계층은 서명·크기만 검사해 작품 암호화 파일 안에 저장한다 (원본 경로는 저장하지 않음).
  외부 이미지 검색·업로드 없음.
"""
import hashlib, re, struct

AUTO_COVERS = ('auto:1', 'auto:2', 'auto:3')
MAX_PNG_BYTES = 12 * 1024 * 1024
MAX_SIDE = 4000
PNG_MAGIC = b'\x89PNG\r\n\x1a\n'
SCHEMA = 'CREATE TABLE IF NOT EXISTS work_cover_image(id INTEGER PRIMARY KEY CHECK(id=1),png BLOB NOT NULL,sha256 TEXT NOT NULL);'


def png_size(data):
    if not isinstance(data, (bytes, bytearray)) or len(data) < 33 or data[:8] != PNG_MAGIC or data[12:16] != b'IHDR':
        raise ValueError('PNG required')
    return struct.unpack('>II', data[16:24])


def check_png(data):
    if len(data) > MAX_PNG_BYTES: raise ValueError('image too large')
    w, h = png_size(data)
    if not (1 <= w <= MAX_SIDE and 1 <= h <= MAX_SIDE): raise ValueError('image dimensions out of range')
    return w, h


class CoverMixin:
    def _cover_schema(self):
        self.db.executescript(SCHEMA)

    def cover_mode(self):
        c = self.info()['cover'] or 'auto:1'
        return c

    def cover_png(self):
        row = self.db.execute('SELECT png FROM work_cover_image WHERE id=1').fetchone()
        return bytes(row[0]) if row else None

    def set_auto_cover(self, variant):
        """variant: 'auto:1'..'auto:3' (제공 배경) 또는 'color:#RRGGBB' (자동 배경색 변경)."""
        if variant not in AUTO_COVERS and not (isinstance(variant, str) and re.fullmatch(r'color:#[0-9A-Fa-f]{6}', variant)): raise ValueError('invalid cover')
        self.update_info({'cover': variant})   # 사용자 이미지는 지우지 않고 보관 (되돌리기 가능)

    def set_cover_image(self, png):
        check_png(png)
        self.db.execute('SAVEPOINT cover')
        try:
            self.db.execute('INSERT OR REPLACE INTO work_cover_image(id,png,sha256) VALUES(1,?,?)', (bytes(png), hashlib.sha256(png).hexdigest()))
            if self.info()['cover'] != 'image': self.update_info({'cover': 'image'})
            self.db.execute('RELEASE cover')
        except Exception:
            self.db.execute('ROLLBACK TO cover'); self.db.execute('RELEASE cover'); raise

    def use_cover_image(self):
        if self.cover_png() is None: raise ValueError('no cover image')
        self.update_info({'cover': 'image'})

    def delete_cover_image(self, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('SAVEPOINT cover')
        try:
            if self.info()['cover'] == 'image': self.update_info({'cover': 'auto:1'})
            self.db.execute('DELETE FROM work_cover_image')
            self.db.execute('RELEASE cover')
        except Exception:
            self.db.execute('ROLLBACK TO cover'); self.db.execute('RELEASE cover'); raise
