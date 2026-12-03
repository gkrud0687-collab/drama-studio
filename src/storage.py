"""저장·백업 관리 (11 저장백업보안, 2-7 삭제·휴지통, 2-10 A/D, 12-14). Synthetic data only. 네트워크 없음.

* 휴지통: 보관 기간(기본 30일) 표시. **자동 영구 삭제는 기본 꺼짐.** 영구 삭제는 휴지통에서만, 작품 제목을 직접 입력해야 한다.
  영구 삭제해도 백업 파일은 남긴다(별도 관리에서만 삭제).
* 작품 백업 파일(.dsbackup): 암호화된 작품 파일 그대로 + 검사값(SHA-256)만 담는다. 제목 등 평문은 넣지 않는다.
  복원 시 이름·크기·검사값·암호·구조를 모두 검사하고, 같은 작품이 있으면 기본은 '새 ID로 따로 복원'(자동 덮어쓰기 금지).
* 원고 버전: 작가가 이름을 붙여 직접 저장. 자동 삭제 없음. 비교는 글자 차이만(AI 없음). 씬 단위 복원 전 자동으로 '복원 전' 버전을 남긴다.
* 저장 위치 변경: 새 위치로 복사 → 검사 → 전환. 원래 위치 파일 삭제는 따로 확인했을 때만.
"""
import difflib, hashlib, io, json, os, re, shutil, sqlite3, zipfile
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path
from core import uid, checked_id, encrypt, decrypt, atomic_write, _is_link, safe_root

PACKAGE_FORMAT = 'drama-studio-backup'
MAX_PACKAGE = 1024 * 1024 * 1024          # 1GB
MAX_ENTRY = 512 * 1024 * 1024
TRASH_CHOICES = (7, 30, 60, 90, 180, 0)   # 0 = 무기한
EMPTY_PHRASE = '휴지통 비우기'
DATA_FILE_RE = re.compile(r'(drama-studio\.folder|namebook\.vault|search\.vault|folders\.vault|[0-9a-f]{32}\.(vault|backup|draft|(snapshot|manual)-[0-9a-f]{32}|auto-[0-9]{8}-[0-9a-f]{32}|recovery-[0-9a-f]{32}))')
VERSION_SCHEMA = '''CREATE TABLE IF NOT EXISTS manuscript_version(id TEXT PRIMARY KEY,name TEXT NOT NULL,note TEXT NOT NULL,created TEXT NOT NULL,data TEXT NOT NULL);'''


def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def sha(b): return hashlib.sha256(b).hexdigest()


# ====================================================================== catalog level
class StorageCatalogMixin:
    # ---------------------------------------------------------- trash (2-7, 2-10 A)
    def trash_rows(self, days=30, today=None):
        """휴지통 목록: 제목·유형·삭제 시각·이전 상태·용량·보관 예정일. 본문 미리보기는 넣지 않는다."""
        rows, errors = self.listing(trash=True); t = today or datetime.now(timezone.utc)
        for r in rows:
            r['size'] = self.path(r['id']).stat().st_size
            at = r.get('trashed_at'); r['until'] = None; r['expired'] = False
            if at and days:
                until = datetime.fromisoformat(at) + timedelta(days=days); r['until'] = until.isoformat(timespec='minutes'); r['expired'] = until <= t
        return rows, errors

    def permanent_delete(self, id, typed_title, *, confirmed=False):
        """휴지통에 있는 작품만, 제목을 그대로 입력했을 때만 지운다. 백업 파일은 남긴다."""
        if not confirmed: raise PermissionError('confirmation required')
        checked_id(id)
        with self.write_guard(id):
            w = self.open(id)
            try:
                if not w.db.execute('SELECT deleted FROM work').fetchone()[0]: raise PermissionError('only works in trash')
                if typed_title != w.info()['title']: raise ValueError('title mismatch')
            finally:
                w.close()
            for p in (self.path(id), self.root / (id + '.draft')):
                if p.is_file() and not p.is_symlink(): p.unlink()
        return True

    def empty_trash(self, phrase, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        if phrase != EMPTY_PHRASE: raise ValueError('phrase mismatch')
        done, failed = [], []
        for r in self.trash_rows(0)[0]:
            try: self.permanent_delete(r['id'], r['title'], confirmed=True); done.append(r['title'])
            except Exception: failed.append(r['title'])
        return done, failed

    def purge_expired(self, days, *, confirmed=False, today=None):
        """보관 기간이 지난 휴지통 작품 영구 삭제 — 사용자가 '자동 영구 삭제'를 직접 켰을 때만 부른다(기본 꺼짐)."""
        if not confirmed: raise PermissionError('confirmation required')
        if not days: return []
        done = []
        for r in self.trash_rows(days, today)[0]:
            if r['expired']:
                try: self.permanent_delete(r['id'], r['title'], confirmed=True); done.append(r['title'])
                except Exception: pass
        return done

    # ---------------------------------------------------------- package backup (전체/선택 백업·다른 PC 복원)
    def export_package(self, ids, include_namebook=False, positions=None):
        """선택 작품(또는 전체)의 암호화 파일을 그대로 묶는다. 제목·원고 평문은 들어가지 않는다.
        positions: 2-8 작업 위치 {작품 ID: 위치} (ID·숫자·메뉴 키만, 선택)."""
        if not ids: raise ValueError('no works')
        import workpos
        man = {'format': PACKAGE_FORMAT, 'version': 1, 'created': now(), 'works': [], 'namebook': None}
        if positions: man['positions'] = {k: v for k, v in workpos.clean_positions(positions).items() if k in ids}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as z:
            for id in ids:
                checked_id(id); raw = self.path(id).read_bytes()
                with closing(self._validate(id, raw)): pass
                name = f'works/{id}.vault'; z.writestr(name, raw); man['works'].append({'id': id, 'file': name, 'sha256': sha(raw), 'size': len(raw)})
            nb = self.root / 'namebook.vault'
            if include_namebook and nb.is_file() and not nb.is_symlink():
                raw = nb.read_bytes(); z.writestr('namebook.vault', raw); man['namebook'] = {'file': 'namebook.vault', 'sha256': sha(raw), 'size': len(raw)}
            z.writestr('manifest.json', json.dumps(man, ensure_ascii=False, indent=1))
        return buf.getvalue()

    def inspect_package(self, raw, password):
        """복원 전 검사: 형식·버전·항목 이름·크기·검사값·암호·작품 구조. 실패하면 이유를 담아 돌려준다(아무것도 쓰지 않음)."""
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_PACKAGE: raise ValueError('package too large')
        try: z = zipfile.ZipFile(io.BytesIO(raw))
        except zipfile.BadZipFile: raise ValueError('not a backup package')
        with z:
            names = z.namelist()
            if len(names) != len(set(names)) or 'manifest.json' not in names: raise ValueError('not a backup package')
            for i in z.infolist():
                if i.file_size > MAX_ENTRY or (i.external_attr >> 16) & 0o170000 == 0o120000: raise ValueError('unsafe entry')
                if not (i.filename == 'manifest.json' or i.filename == 'namebook.vault' or re.fullmatch(r'works/[0-9a-f]{32}\.vault', i.filename)): raise ValueError('unexpected entry')
            try: man = json.loads(z.read('manifest.json').decode('utf-8'))
            except Exception: raise ValueError('bad manifest')
            if not isinstance(man, dict) or man.get('format') != PACKAGE_FORMAT or man.get('version') != 1 or not isinstance(man.get('works'), list): raise ValueError('bad manifest')
            listed = {w.get('file') for w in man['works']} | ({man['namebook']['file']} if man.get('namebook') else set())
            if listed != set(names) - {'manifest.json'}: raise ValueError('manifest does not match contents')
            here = self.listing()[0] + self.listing(archived=True)[0] + self.listing(trash=True)[0]
            existing = {r['id'] for r in here}; titles = {}
            for r in here: titles.setdefault(r['title'].strip().casefold(), []).append(r['id'])
            import workpos
            pos = man.get('positions') if isinstance(man.get('positions'), dict) else {}
            out = {'created': man.get('created', ''), 'works': [], 'namebook': None, 'positions': workpos.clean_positions(pos)}
            for e in man['works']:
                id = checked_id(e.get('id')) if isinstance(e.get('id'), str) else None
                if not id or e.get('file') != f'works/{id}.vault': raise ValueError('bad manifest entry')
                data = z.read(e['file']); item = {'id': id, 'ok': False, 'problem': '', 'title': '', 'exists': id in existing, 'data': data,
                                                  'same_content': False, 'facts': None, 'local': None, 'same_title': False}
                if sha(data) != e.get('sha256') or len(data) != e.get('size'): item['problem'] = '검사값 불일치 (파일 손상 또는 변조)'
                else:
                    try:
                        plain = decrypt(data, password)
                        with closing(self._validate(id, encrypt(plain, self.password))) as db: item['title'] = db.execute('SELECT title FROM work').fetchone()[0]; item['facts'] = _facts(db)
                        item['ok'] = True; item['plain'] = plain
                        # 2-8 다른 PC: 같은 ID면 내용 같음/다름(충돌)과 양쪽 버전 정보, 다른 ID인데 제목이 같으면 별개 작품 안내
                        if item['exists']:
                            try:
                                mine = decrypt(self.path(id).read_bytes(), self.password); item['same_content'] = sha(mine) == sha(plain)
                                with closing(self._validate(id, self.path(id).read_bytes())) as db2: item['local'] = _facts(db2)
                            except Exception: item['local'] = None
                        item['same_title'] = any(x != id for x in titles.get(item['title'].strip().casefold(), []))
                    except Exception:
                        item['problem'] = '암호가 다르거나 작품 구조가 올바르지 않음'
                out['works'].append(item)
            nb = man.get('namebook')
            if nb:
                data = z.read('namebook.vault'); out['namebook'] = {'ok': sha(data) == nb.get('sha256'), 'data': data, 'exists': (self.root / 'namebook.vault').exists()}
            return out

    def import_package(self, raw, password, modes=None):
        """modes: {id: 'new'|'replace'|'skip'} — 같은 ID가 있으면 기본 'new'(새 ID로 따로 복원). 'replace'는 기존 작품을 먼저 백업한다.
        반환: [(원래 id, 결과 id 또는 None, 설명)]"""
        info = self.inspect_package(raw, password); modes = modes or {}; results = []
        for it in info['works']:
            if not it['ok']: results.append((it['id'], None, it['problem'])); continue
            mode = modes.get(it['id'], ('skip' if it['same_content'] else 'new') if it['exists'] else 'same')
            if mode == 'skip': results.append((it['id'], None, '내용이 같아 건너뜀' if it['same_content'] else '건너뜀')); continue
            plain = it['plain']
            if mode == 'new' and it['exists']:
                new = uid(); db = sqlite3.connect(':memory:')
                try:
                    db.deserialize(plain); db.execute('UPDATE work SET id=?', (new,)); db.commit(); plain = db.serialize()
                finally: db.close()
                target = new
            else:
                target = it['id']
            enc = encrypt(plain, self.password)
            with closing(self._validate(target, enc)): pass
            with self.write_guard(target):
                p = self.path(target)
                if mode == 'replace' and p.exists(): self._backup(target, p.read_bytes())
                elif p.exists(): results.append((it['id'], None, '같은 작품이 있어 건너뜀')); continue
                atomic_write(p, enc)
            results.append((it['id'], target, {'new': '새 ID로 따로 복원', 'replace': '기존 작품을 백업한 뒤 교체', 'same': '복원'}[mode] if not (mode == 'new' and not it['exists']) else '복원'))
        nb = info.get('namebook')
        if nb and nb['ok'] and not nb['exists']:
            try:
                atomic_write(self.root / 'namebook.vault', encrypt(decrypt(nb['data'], password), self.password)); results.append(('namebook', 'namebook', '이름 모음집 복원'))
            except Exception: results.append(('namebook', None, '이름 모음집 암호 불일치'))
        elif nb and nb['exists']: results.append(('namebook', None, '기존 이름 모음집을 유지함 (덮어쓰지 않음)'))
        return results

    def package_positions(self, info, results):
        """복원된 작품에 맞춘 작업 위치 {결과 ID: 위치}. 새 ID로 복원했으면 새 ID로 옮긴다 (씬 ID는 그대로)."""
        pos = info.get('positions') or {}
        return {new: pos[old] for old, new, _ in results if new and old in pos and new != 'namebook'}

    def verify_backup(self, id, name):
        """백업 파일 검사 결과 (12-14 (15)): 열 수 있는지와 구조 검사."""
        if not re.fullmatch(id + self.BACKUP_RE, name): raise ValueError('invalid backup')
        p = self.root / name
        try:
            with closing(self._validate(id, p.read_bytes())) as db:
                return True, f"정상 · 회차 {db.execute('SELECT COUNT(*) FROM episode').fetchone()[0]}개 · 씬 {db.execute('SELECT COUNT(*) FROM scene').fetchone()[0]}개"
        except Exception:
            return False, '열 수 없음 (암호 불일치 또는 손상)'

    def last_backup_time(self):
        best = None
        for p in self.root.iterdir():
            if p.is_file() and re.fullmatch(r'[0-9a-f]{32}' + self.BACKUP_RE, p.name):
                best = max(best or 0, p.stat().st_mtime)
        return best


# ====================================================================== data folder move (11)
def plan_move(src, dst):
    src, dst = Path(src).absolute(), Path(dst).absolute()
    if _is_link(dst) or any(_is_link(q) for q in dst.parents): raise ValueError('linked destination')
    if dst == src or src in dst.parents or dst in src.parents: raise ValueError('nested folder')
    if dst.exists() and any(dst.iterdir()): raise ValueError('destination not empty')
    files = [p for p in Path(src).iterdir() if p.is_file() and not p.is_symlink() and DATA_FILE_RE.fullmatch(p.name)]
    return files


def copy_data_folder(src, dst, password, verify_password):
    """새 위치로 복사하고 하나하나 검사값을 대조한다. 원래 위치는 건드리지 않는다."""
    files = plan_move(src, dst); dst = Path(dst); dst.mkdir(parents=True, exist_ok=True); dst = safe_root(dst)
    copied = []
    try:
        for p in files:
            data = p.read_bytes(); atomic_write(dst / p.name, data)
            if sha((dst / p.name).read_bytes()) != sha(data): raise IOError(f'verify failed: {p.name}')
            copied.append(p.name)
        if not verify_password(dst, password): raise IOError('password marker check failed')
    except Exception:
        for n in copied:
            try: (dst / n).unlink()
            except OSError: pass
        raise
    return copied


def remove_old_data(src, dst, names, *, confirmed=False):
    """원래 위치 파일 삭제 — 따로 확인했을 때만, 새 위치 사본과 같은 것만 지운다."""
    if not confirmed: raise PermissionError('confirmation required')
    removed = []
    for n in names:
        if not DATA_FILE_RE.fullmatch(n): continue
        a, b = Path(src) / n, Path(dst) / n
        if a.is_file() and not a.is_symlink() and b.is_file() and sha(a.read_bytes()) == sha(b.read_bytes()): a.unlink(); removed.append(n)
    return removed


# ====================================================================== manuscript versions (원고 버전)
class VersionsMixin:
    def _versions_schema(self):
        self.db.executescript(VERSION_SCHEMA)

    def _manuscript(self):
        out = {}
        for e in self.episodes():
            for s in self.scenes(e['id']):
                out[s['id']] = {'episode': e['title'], 'heading': s['heading'],
                                'rows': [{'kind': k, 'body': body, 'speaker': sp, 'label': lab} for _id, k, sp, lab, body, _st in self.blocks(s['id'])]}
        return out

    def save_version(self, name, note=''):
        if not isinstance(name, str) or not name.strip() or len(name) > 100 or not isinstance(note, str) or len(note) > 2000: raise ValueError('invalid version')
        id = uid(); self.db.execute('INSERT INTO manuscript_version VALUES(?,?,?,?,?)', (id, name.strip(), note, now(), json.dumps(self._manuscript(), ensure_ascii=False))); return id

    def versions(self):
        return [{'id': i, 'name': n, 'note': t, 'created': c} for i, n, t, c in self.db.execute('SELECT id,name,note,created FROM manuscript_version ORDER BY created DESC, rowid DESC')]

    def _version_data(self, id):
        r = self.db.execute('SELECT data FROM manuscript_version WHERE id=?', (id,)).fetchone()
        if not r: raise ValueError('missing version')
        return json.loads(r[0])

    @staticmethod
    def _scene_text(sc):
        return '\n'.join((f"{r['label']}: " if r['kind'] == 'dialogue' else '') + r['body'] for r in sc['rows']) if sc else ''

    def compare_versions(self, a, b=None):
        """a(버전) ↔ b(버전, 없으면 현재 원고). 씬별 바뀐 줄만: [(scene_id, 제목, 상태, diff 줄)]. 글자 비교만."""
        A = self._version_data(a); B = self._version_data(b) if b else self._manuscript(); out = []
        for sid in list(A) + [k for k in B if k not in A]:
            x, y = A.get(sid), B.get(sid); ta, tb = self._scene_text(x), self._scene_text(y)
            if ta == tb: continue
            state = '추가됨' if not x else '없어짐' if not y else '바뀜'
            diff = [l for l in difflib.unified_diff(ta.splitlines(), tb.splitlines(), lineterm='', n=0) if not l.startswith(('---', '+++', '@@'))]
            out.append((sid, (y or x)['heading'], state, diff))
        return out

    def restore_version_scene(self, version, scene):
        """그 버전의 씬 내용으로 되돌린다. 먼저 현재 원고를 '복원 전' 버전으로 남긴다. 휴지통·삭제된 씬은 복원하지 않는다."""
        data = self._version_data(version).get(scene)
        if not data: raise ValueError('scene not in version')
        self._active_scene(scene)
        speakers = {c['id'] for c in self.characters()}
        rows = [{'id': None, 'kind': r['kind'], 'body': r['body'], 'speaker': r['speaker'] if r['speaker'] in speakers else None,
                 'label': r['label'] if (r['speaker'] not in speakers or not r['speaker']) else ''} for r in data['rows']]
        for r in rows:
            if r['kind'] == 'dialogue' and not r['speaker'] and not r['label'].strip(): r['label'] = '(삭제된 인물)'
        safety = self.save_version(f"복원 전 자동 보관 · {data['heading'][:40]}", '씬 복원 직전 상태')
        self.sync_scene(scene, rows); return safety

    def delete_version(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('DELETE FROM manuscript_version WHERE id=?', (id,))


def _facts(db):
    """버전 정보 (2-8 충돌 안내용): 마지막 수정 시각·회차·씬·인물 수."""
    def one(q):
        try: return db.execute(q).fetchone()[0]
        except Exception: return None
    m = one("SELECT value FROM work_flags WHERE key='modified'")
    try: m = json.loads(m) if m else None
    except Exception: m = None
    return {'modified': m or '', 'episodes': one('SELECT COUNT(*) FROM episode'), 'scenes': one('SELECT COUNT(*) FROM scene'), 'characters': one('SELECT COUNT(*) FROM character')}
