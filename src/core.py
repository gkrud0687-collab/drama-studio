"""Pre-release application core. Synthetic data only; not a released app."""
import os, sqlite3, uuid, tempfile, struct
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
MAGIC=b'DRAMA01\x00'
TYPES=('일반 방송 드라마','숏드라마','웹드라마','단막극','영화 시나리오','사용자 정의')
SCHEMA='''PRAGMA foreign_keys=ON;
CREATE TABLE work(id TEXT PRIMARY KEY,title TEXT NOT NULL,type TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE character(id TEXT PRIMARY KEY,name TEXT NOT NULL,alias TEXT NOT NULL DEFAULT '',deleted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE episode(id TEXT PRIMARY KEY,title TEXT NOT NULL,position INTEGER NOT NULL UNIQUE);
CREATE TABLE scene(id TEXT PRIMARY KEY,episode_id TEXT NOT NULL REFERENCES episode(id),heading TEXT NOT NULL,position INTEGER NOT NULL,UNIQUE(episode_id,position));
CREATE TABLE block(id TEXT PRIMARY KEY,scene_id TEXT NOT NULL REFERENCES scene(id),kind TEXT NOT NULL CHECK(kind IN ('dialogue','action')),speaker TEXT REFERENCES character(id),body TEXT NOT NULL,position INTEGER NOT NULL,UNIQUE(scene_id,position));
CREATE TABLE meta(version INTEGER NOT NULL); INSERT INTO meta VALUES(1);'''
def uid(): return uuid.uuid4().hex
def checked_id(value):
    if not isinstance(value,str) or uuid.UUID(hex=value).hex != value: raise ValueError('invalid ID')
    return value

def encrypt(data,password):
    salt=os.urandom(16); nonce=os.urandom(12)
    key=Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode('utf-8'))
    header=MAGIC+salt+nonce
    return header+AESGCM(key).encrypt(nonce,data,header)
def decrypt(data,password):
    if len(data)<52 or not data.startswith(MAGIC): raise ValueError('invalid envelope')
    salt=data[8:24]; nonce=data[24:36]
    key=Scrypt(salt=salt,length=32,n=2**15,r=8,p=1).derive(password.encode('utf-8'))
    return AESGCM(key).decrypt(nonce,data[36:],data[:36])

# --- v1.42: strict single-API mode (fixes D3: lower layers bypassing the write lock) ---
# The real application calls enable_strict() at startup. In strict mode only the final
# storage layer may be constructed and every write must run inside its OS write guard.
# Legacy unit tests run with strict mode off to keep exercising the old layers.
STRICT=False
_HELD=set()
def enable_strict():
    global STRICT
    STRICT=True
def _hold(root,id): _HELD.add((str(root),id))
def _release(root,id): _HELD.discard((str(root),id))
def require_guard(repo,id):
    if STRICT and (str(repo.root),id) not in _HELD:
        raise PermissionError('write outside OS write guard')

def _is_link(p):
    if p.is_symlink(): return True
    j=getattr(p,'is_junction',None)   # Windows directory junction (Python 3.12+)
    return bool(j and j())
def safe_root(path):
    """Absolute folder path with no symlink/junction in any component, returned in its
    canonical spelling. Windows 8.3 short names (e.g. RUNNER~1) are not links, so the
    old resolve()!=path comparison wrongly refused them (found by Windows CI, v1.44)."""
    p=Path(path).absolute()
    for q in (p,*p.parents):
        if _is_link(q): raise ValueError('linked root not allowed')
    return p.resolve()
def same_root(root):
    """True if root is still the canonical, link-free folder it was opened as."""
    try: return safe_root(root)==Path(root)
    except ValueError: return False
def _fsync_dir(directory):
    # v1.42 (D8): persist the rename itself. Not available on Windows (no-op there).
    if os.name!='posix': return
    fd=os.open(directory,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)

def atomic_write(path,data):
    fd,temp=tempfile.mkstemp(prefix='.encrypted-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        # v1.42 (D8): on Windows another program (for example antivirus) may briefly hold
        # the target open; retry a few times, then fail without touching the original.
        for attempt in range(5):
            try:
                os.replace(temp,path); break
            except PermissionError:
                if os.name=='posix' or attempt==4: raise
                import time; time.sleep(0.1*(attempt+1))
        _fsync_dir(path.parent)
    finally:
        if os.path.exists(temp): os.unlink(temp)

class Repository:
    """Single-process prototype; no network, no file picker, no real data."""
    def __init__(self,root,password):
        if STRICT and not type(self).__dict__.get('_final_layer',False):
            raise PermissionError('only the final storage layer may be used')
        self.password=password
        if not password: raise ValueError('password required')
        p=Path(root).absolute()
        if not p.exists():
            for q in p.parents:
                if _is_link(q): raise ValueError('linked root not allowed')
            p.mkdir(parents=True,exist_ok=True)
        self.root=safe_root(p)
    def path(self,id,backup=False):
        checked_id(id)
        p=self.root/(id+('.backup' if backup else '.vault'))
        if p.is_symlink() or p.resolve().parent!=self.root: raise ValueError('linked path not allowed')
        return p
    def create(self,title,kind):
        if not title.strip() or kind not in TYPES: raise ValueError('invalid work')
        id=uid(); db=sqlite3.connect(':memory:'); db.executescript(SCHEMA)
        db.execute('INSERT INTO work(id,title,type) VALUES(?,?,?)',(id,title,kind)); db.commit()
        try: atomic_write(self.path(id),encrypt(db.serialize(),self.password))
        finally: db.close()
        return id
    def open(self,id):
        raw=self.path(id).read_bytes(); db=sqlite3.connect(':memory:')
        try:
            db.deserialize(decrypt(raw,self.password)); db.execute('PRAGMA foreign_keys=ON')
            if db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('SELECT version FROM meta').fetchone()!=(1,) or db.execute('SELECT id FROM work').fetchone()!=(id,): raise ValueError('invalid database')
            return Work(self,id,db,raw)
        except Exception: db.close(); raise
    def restore(self,id):
        require_guard(self,id)
        raw=self.path(id,True).read_bytes(); db=sqlite3.connect(':memory:')
        try:
            db.deserialize(decrypt(raw,self.password)); db.execute('PRAGMA foreign_keys=ON')
            if db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('SELECT id FROM work').fetchone()!=(id,) or db.execute('SELECT version FROM meta').fetchone()!=(1,): raise ValueError('invalid backup')
            # Retain the current encrypted bytes in a separate recovery copy.
            target=self.path(id); recovery=self.root/(id+'.recovery-'+uid())
            atomic_write(recovery,target.read_bytes()); atomic_write(target,raw)
        finally: db.close()

class Work:
    def __init__(self,repo,id,db,base): self.repo,self.id,self.db,self.base=repo,id,db,base
    def close(self): self.db.close()
    def save(self):
        require_guard(self.repo,self.id)
        p=self.repo.path(self.id)
        if p.read_bytes()!=self.base: raise RuntimeError('stale revision')
        self.db.commit()
        if self.db.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('invalid reference')
        raw=encrypt(self.db.serialize(),self.repo.password)
        atomic_write(self.repo.path(self.id,True),self.base); atomic_write(p,raw); self.base=raw
    def rename(self,title):
        if not title.strip(): raise ValueError('empty title')
        self.db.execute('UPDATE work SET title=?',(title,))
    def change_type(self,kind):
        if kind not in TYPES: raise ValueError('invalid type')
        self.db.execute('UPDATE work SET type=?',(kind,))
    def trash(self,deleted=True): self.db.execute('UPDATE work SET deleted=?',(int(deleted),))
    def add_character(self,name,alias=''):
        if not name.strip(): raise ValueError('empty name')
        id=uid(); self.db.execute('INSERT INTO character(id,name,alias) VALUES(?,?,?)',(id,name,alias)); return id
    def rename_character(self,id,name):
        if not name.strip(): raise ValueError('empty name')
        self.db.execute('UPDATE character SET name=? WHERE id=?',(name,id))
    def add_episode(self,title):
        id=uid(); self.db.execute('INSERT INTO episode VALUES(?,?,(SELECT COALESCE(MAX(position),0)+1 FROM episode))',(id,title)); return id
    def add_scene(self,episode,heading):
        id=uid(); self.db.execute('INSERT INTO scene VALUES(?,?,?,(SELECT COALESCE(MAX(position),0)+1 FROM scene WHERE episode_id=?))',(id,episode,heading,episode)); return id
    def add_block(self,scene,kind,body,speaker=None):
        if kind=='action' and speaker is not None: raise ValueError('action speaker')
        id=uid(); self.db.execute('INSERT INTO block VALUES(?,?,?,?,?,(SELECT COALESCE(MAX(position),0)+1 FROM block WHERE scene_id=?))',(id,scene,kind,speaker,body,scene)); return id
    def speakers(self,prefix):
        return self.db.execute('SELECT id,name FROM character WHERE deleted=0 AND (instr(name,?)=1 OR instr(alias,?)=1) ORDER BY name,id',(prefix,prefix)).fetchall()
    def lines(self):
        return self.db.execute('SELECT b.kind,c.name,b.body FROM block b LEFT JOIN character c ON c.id=b.speaker JOIN scene s ON s.id=b.scene_id JOIN episode e ON e.id=s.episode_id ORDER BY e.position,s.position,b.position').fetchall()
