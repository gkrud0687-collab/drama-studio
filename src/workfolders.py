"""2-9 가상 폴더: 작품을 묶어 보는 분류일 뿐, 실제 저장 위치는 바꾸지 않는다.

폴더 이름은 작품 관련 글자이므로 기기 설정이 아닌 데이터 폴더의 암호화 파일 `folders.vault`에만 저장한다.
폴더를 지워도 작품은 그대로 남는다(소속만 풀림). 네트워크 없음.
"""
import json, re
from core import encrypt, decrypt, atomic_write, uid

MAX_FOLDERS = 200
COLORS = ('', '#9EADC5', '#B6BC9A', '#EED583', '#D7B9A0', '#C58F82', '#B5ACD0', '#C9C5BB')
_ID = re.compile(r'^[0-9a-f]{32}$')


class WorkFolders:
    NAME = 'folders.vault'

    def __init__(self, store):
        self.store = store; self.error = False; self.data = {'folders': [], 'members': {}, 'expanded': []}
        p = store.root / self.NAME
        try:
            if p.is_file() and not p.is_symlink():
                d = json.loads(decrypt(p.read_bytes(), store.password).decode('utf-8'))
                fs = [self._clean(f) for f in d.get('folders', []) if isinstance(f, dict)]
                fs = [f for f in fs if f][:MAX_FOLDERS]; ids = {f['id'] for f in fs}
                for f in fs:
                    if f['parent'] not in ids: f['parent'] = ''
                self.data['folders'] = fs
                self.data['members'] = {w: [x for x in v if x in ids] for w, v in d.get('members', {}).items()
                                        if isinstance(w, str) and _ID.match(w) and isinstance(v, list)}
                self.data['expanded'] = [x for x in d.get('expanded', []) if x in ids]
        except Exception:
            self.error = True          # 읽지 못하면 파일은 그대로 두고 빈 상태로 (덮어쓰지 않음)

    @staticmethod
    def _clean(f):
        name = f.get('name')
        if not isinstance(name, str) or not name.strip() or len(name) > 60: return None
        fid = f.get('id') if isinstance(f.get('id'), str) and _ID.match(f.get('id')) else uid()
        return {'id': fid, 'name': name.strip(), 'parent': f.get('parent') if isinstance(f.get('parent'), str) else '',
                'color': f.get('color') if f.get('color') in COLORS else '', 'position': int(f.get('position', 0)) if isinstance(f.get('position', 0), int) else 0}

    def save(self):
        if self.error: raise IOError('folders unreadable; not overwritten')
        p = self.store.root / self.NAME
        if p.is_symlink(): raise ValueError('linked file')
        atomic_write(p, encrypt(json.dumps(self.data, ensure_ascii=False).encode('utf-8'), self.store.password))

    # ------------------------------------------------------------ folders
    def folders(self):
        """깊이 우선 순서 [(폴더, 깊이)]."""
        fs = self.data['folders']; out = []
        def walk(parent, depth):
            for f in sorted((x for x in fs if x['parent'] == parent), key=lambda x: (x['position'], x['name'])):
                out.append((f, depth)); walk(f['id'], depth + 1)
        walk('', 0); return out

    def _get(self, fid):
        f = next((x for x in self.data['folders'] if x['id'] == fid), None)
        if not f: raise ValueError('missing folder')
        return f

    def _descendants(self, fid):
        out = set(); todo = [fid]
        while todo:
            x = todo.pop(); kids = [f['id'] for f in self.data['folders'] if f['parent'] == x]; out.update(kids); todo += kids
        return out

    def add_folder(self, name, parent='', color=''):
        if len(self.data['folders']) >= MAX_FOLDERS: raise ValueError('too many folders')
        if parent: self._get(parent)
        if color not in COLORS: raise ValueError('invalid color')
        f = self._clean({'name': name, 'parent': parent, 'color': color})
        if not f: raise ValueError('invalid name')
        f['position'] = 1 + max([x['position'] for x in self.data['folders'] if x['parent'] == parent] or [0])
        self.data['folders'].append(f); return f['id']

    def rename_folder(self, fid, name):
        if not isinstance(name, str) or not name.strip() or len(name) > 60: raise ValueError('invalid name')
        self._get(fid)['name'] = name.strip()

    def set_color(self, fid, color):
        if color not in COLORS: raise ValueError('invalid color')
        self._get(fid)['color'] = color

    def move_folder(self, fid, step):
        f = self._get(fid); sib = sorted((x for x in self.data['folders'] if x['parent'] == f['parent']), key=lambda x: (x['position'], x['name']))
        i = sib.index(f); j = max(0, min(len(sib) - 1, i + step)); sib.insert(j, sib.pop(i))
        for n, x in enumerate(sib, 1): x['position'] = n

    def set_parent(self, fid, parent):
        f = self._get(fid)
        if parent and (parent == fid or parent in self._descendants(fid)): raise ValueError('cycle')
        if parent: self._get(parent)
        f['parent'] = parent

    def delete_folder(self, fid, *, confirmed=False):
        """폴더만 지운다. 하위 폴더는 위 폴더로 올리고, 작품은 그대로(소속만 풀림)."""
        if not confirmed: raise PermissionError('confirmation required')
        f = self._get(fid)
        for x in self.data['folders']:
            if x['parent'] == fid: x['parent'] = f['parent']
        self.data['folders'] = [x for x in self.data['folders'] if x['id'] != fid]
        for w in list(self.data['members']): self.data['members'][w] = [x for x in self.data['members'][w] if x != fid]
        self.data['expanded'] = [x for x in self.data['expanded'] if x != fid]

    def copy_structure(self, fid):
        """구조만 복제: 폴더와 하위 폴더 이름·색만, 작품 소속은 복사하지 않음."""
        src = self._get(fid); mapping = {}
        def clone(f, parent):
            n = self.add_folder(f['name'] + (' (복제)' if f is src else ''), parent, f['color']); mapping[f['id']] = n
            for k in sorted((x for x in self.data['folders'] if x['parent'] == f['id'] and x['id'] not in mapping.values()), key=lambda x: x['position']): clone(k, n)
        clone(src, src['parent']); return mapping[fid]

    # ------------------------------------------------------------ membership (한 작품 여러 폴더 가능)
    def assign(self, work_ids, fid, on=True):
        self._get(fid)
        for w in work_ids:
            if not isinstance(w, str) or not _ID.match(w): raise ValueError('invalid work id')
            cur = self.data['members'].setdefault(w, [])
            if on and fid not in cur: cur.append(fid)
            if not on and fid in cur: cur.remove(fid)

    def folders_of(self, wid): return list(self.data['members'].get(wid, []))

    def works_in(self, fid, include_sub=True):
        ids = {fid} | (self._descendants(fid) if include_sub else set())
        return {w for w, fs in self.data['members'].items() if ids & set(fs)}

    def unfiled(self, work_ids): return [w for w in work_ids if not self.data['members'].get(w)]

    def counts(self, work_ids):
        alive = set(work_ids); return {f['id']: len(self.works_in(f['id']) & alive) for f, _ in self.folders()}

    def forget_work(self, wid):
        self.data['members'].pop(wid, None)

    def set_expanded(self, fid, on):
        self._get(fid); e = self.data['expanded']
        if on and fid not in e: e.append(fid)
        if not on and fid in e: e.remove(fid)
