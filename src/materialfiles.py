"""설정 자료 첨부 파일 (07: 첨부 로컬 복사·외부 URL 접속 및 파일 실행 금지·원본 보존).

* 작가가 직접 고른 파일의 '사본'을 작품 암호화 파일 안에 넣는다. 원본 파일은 읽기만 하고 바꾸지 않으며, 원본 경로는 저장하지 않는다.
* 프로그램은 첨부 파일을 열거나 실행하지 않는다. 꺼낼 때는 작가가 고른 위치에 사본을 저장할 뿐이다 (인터넷 바로가기도 접속하지 않음).
* 작품 파일이 커지지 않도록 파일 하나 10MB, 자료 하나 10개, 작품 전체 100MB까지.
"""
import hashlib, re
from datetime import datetime, timezone
from core import uid

MAX_FILE = 10 * 1024 * 1024
MAX_PER_MATERIAL = 10
MAX_TOTAL = 100 * 1024 * 1024
SCHEMA = '''CREATE TABLE IF NOT EXISTS material_file(id TEXT PRIMARY KEY,material TEXT NOT NULL REFERENCES material(id),name TEXT NOT NULL,
size INTEGER NOT NULL,sha256 TEXT NOT NULL,data BLOB NOT NULL,position INTEGER NOT NULL,created TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS material_file_material ON material_file(material);'''
_BAD = re.compile(r'[\x00-\x1f<>:"/\\|?*]')


def clean_name(name):
    """경로를 떼고 파일 이름만. Windows에서 못 쓰는 글자는 _로. 비면 '첨부 파일'."""
    if not isinstance(name, str): raise ValueError('invalid name')
    n = re.split(r'[\\/]', name)[-1]
    n = _BAD.sub('_', n).strip().strip('.')[:120]
    return n or '첨부 파일'


class MaterialFilesMixin:
    def _materialfiles_schema(self):
        self.db.executescript(SCHEMA)

    def material_files(self, material):
        return [{'id': i, 'name': n, 'size': s, 'sha256': h, 'created': c} for i, n, s, h, c in
                self.db.execute('SELECT id,name,size,sha256,created FROM material_file WHERE material=? ORDER BY position', (material,))]

    def material_files_total(self):
        return self.db.execute('SELECT COALESCE(SUM(size),0) FROM material_file').fetchone()[0]

    def add_material_file(self, material, name, data):
        if not self.db.execute('SELECT 1 FROM material WHERE id=? AND deleted=0', (material,)).fetchone(): raise ValueError('missing material')
        if not isinstance(data, (bytes, bytearray)): raise ValueError('invalid data')
        if len(data) > MAX_FILE: raise ValueError('file too large')
        if self.db.execute('SELECT COUNT(*) FROM material_file WHERE material=?', (material,)).fetchone()[0] >= MAX_PER_MATERIAL: raise ValueError('too many files')
        if self.material_files_total() + len(data) > MAX_TOTAL: raise ValueError('work attachments full')
        n = clean_name(name)
        pos = self.db.execute('SELECT COALESCE(MAX(position),0)+1 FROM material_file WHERE material=?', (material,)).fetchone()[0]
        id = uid()
        self.db.execute('INSERT INTO material_file VALUES(?,?,?,?,?,?,?,?)', (id, material, n, len(data), hashlib.sha256(data).hexdigest(), bytes(data), pos,
                                                                           datetime.now(timezone.utc).isoformat(timespec='seconds')))
        return id

    def material_file_data(self, id):
        r = self.db.execute('SELECT data FROM material_file WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing file')
        return bytes(r[0])

    def rename_material_file(self, id, name):
        if self.db.execute('UPDATE material_file SET name=? WHERE id=?', (clean_name(name), id)).rowcount != 1: raise ValueError('missing file')

    def delete_material_file(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        if self.db.execute('DELETE FROM material_file WHERE id=?', (id,)).rowcount != 1: raise ValueError('missing file')

    def duplicate_material(self, id):
        new = super().duplicate_material(id)        # 복제 자료에도 첨부 사본을 함께 (작품 전체 한도 안에서만)
        rows = self.db.execute('SELECT name,size,sha256,data,position,created FROM material_file WHERE material=? ORDER BY position', (id,)).fetchall()
        if self.material_files_total() + sum(r[1] for r in rows) <= MAX_TOTAL:
            for n, sz, h, d, pos, c in rows: self.db.execute('INSERT INTO material_file VALUES(?,?,?,?,?,?,?,?)', (uid(), new, n, sz, h, d, pos, c))
        return new
