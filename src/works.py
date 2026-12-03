"""15-2 prototype; synthetic data only. No network or automatic deletion."""
import json, sqlite3, threading, re
from datetime import datetime, timezone
from contextlib import closing
from core import Repository, Work, SCHEMA, TYPES, uid, checked_id, encrypt, decrypt, atomic_write, require_guard

FIELDS=('title','type','subtitle','english_title','former_titles','cover','author','coauthors','main_genre','subgenres','tags','introduction','logline','has_original','original_title','original_author','rating','target_episodes','episode_runtime','total_runtime','start_date','target_date','producer','memo')
LISTS={'former_titles','coauthors','subgenres','tags'}
NUMBERS={'target_episodes','episode_runtime','total_runtime'}
STATES=('아이디어','기획 중','집필 예정','집필 중','초고 완성','검토 중','수정 중','최종 원고 완성','제출 예정','제출 완료','계약 완료','제작 진행 중','공개 완료','보류','중단')
LOCK=threading.RLock()
def now(): return datetime.now(timezone.utc).isoformat()
def dump(v): return json.dumps(v,ensure_ascii=False,allow_nan=False)
def load(v): return json.loads(v)
def normalize(k,v):
    if k not in FIELDS: raise ValueError('unknown field')
    if k=='title':
        if not isinstance(v,str) or not v.strip(): raise ValueError('title required')
    elif k=='type':
        if v not in TYPES: raise ValueError('invalid type')
    elif k in LISTS:
        if not isinstance(v,list) or any(not isinstance(x,str) for x in v): raise ValueError('list required')
    elif k in NUMBERS:
        if v is not None and (type(v) is not int or v<0): raise ValueError('nonnegative integer required')
    elif k=='has_original':
        if v is not None and type(v) is not bool: raise ValueError('boolean required')
    elif not isinstance(v,str): raise ValueError('text required')
    # Cover: '' / auto:1..3 (자동 표지) or 'image' (작품 파일 안에 저장된 사용자 이미지, covers.py).
    if k=='cover' and v not in ('','auto:1','auto:2','auto:3','image') and not re.fullmatch(r'color:#[0-9A-Fa-f]{6}',v): raise ValueError('invalid cover')
    return v

def migrate(db):
    version=db.execute('SELECT version FROM meta').fetchone()
    if version==(2,): return
    if version!=(1,): raise ValueError('unsupported schema')
    db.executescript('''BEGIN;
    CREATE TABLE info(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE TABLE work_history(id TEXT PRIMARY KEY,at TEXT NOT NULL,field TEXT NOT NULL,before TEXT NOT NULL,after TEXT NOT NULL);
    CREATE TABLE work_flags(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    UPDATE meta SET version=2;
    COMMIT;''')
    for k in FIELDS[2:]:
        v=[] if k in LISTS else None if k in NUMBERS or k=='has_original' else ''
        db.execute('INSERT INTO info VALUES(?,?)',(k,dump(v)))
    for k,v in {'created':None,'modified':None,'worked':None,'status':'기획 중','favorite':False,'archived':False,'trashed_at':None}.items(): db.execute('INSERT INTO work_flags VALUES(?,?)',(k,dump(v)))
    db.commit()

class Catalog(Repository):
    def _validate(self,id,raw):
        db=sqlite3.connect(':memory:')
        try:
            db.deserialize(decrypt(raw,self.password)); db.execute('PRAGMA foreign_keys=ON'); db.execute('PRAGMA temp_store=MEMORY'); db.execute('PRAGMA trusted_schema=OFF')
            if db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('SELECT id FROM work').fetchall()!=[(id,)] or db.execute('SELECT version FROM meta').fetchall() not in [[(1,)],[(2,)]]: raise ValueError('invalid vault')
            migrate(db)
            if set(k for k, in db.execute('SELECT key FROM info'))!=set(FIELDS[2:]): raise ValueError('invalid metadata')
            return db
        except Exception: db.close(); raise
    def create(self,title,kind):
        normalize('title',title); normalize('type',kind)
        with LOCK, closing(sqlite3.connect(':memory:')) as db:
            id=uid(); db.executescript(SCHEMA); db.execute('INSERT INTO work(id,title,type) VALUES(?,?,?)',(id,title,kind)); db.commit(); migrate(db)
            for k in ('created','modified'): db.execute('UPDATE work_flags SET value=? WHERE key=?',(dump(now()),k))
            db.commit(); atomic_write(self.path(id),encrypt(db.serialize(),self.password)); return id
    def open(self,id):
        raw=self.path(id).read_bytes(); return Project(self,id,self._validate(id,raw),raw)
    def _backup(self,id,raw):
        checked_id(id); p=self.root/(id+'.snapshot-'+uid())
        if p.exists() or p.is_symlink(): raise ValueError('backup collision')
        atomic_write(p,raw); return p.name
    # v1.42 (D1): backup kinds. "snapshot" = safety copy before a restore (v1.41 name kept
    # for compatibility), "auto" = at most one per local day when the work changed,
    # "manual" = user-requested, never deleted automatically.
    BACKUP_RE=r'\.(?:snapshot-[0-9a-f]{32}|auto-[0-9]{8}-[0-9a-f]{32}|manual-[0-9a-f]{32})'
    AUTO_KEEP=10
    def _backup_kind(self,id,name):
        rest=name[len(id)+1:]
        return rest.split('-',1)[0]
    def backups(self,id):
        checked_id(id)
        items=[p for p in self.root.iterdir() if re.fullmatch(id+self.BACKUP_RE,p.name) and p.is_file() and not p.is_symlink()]
        return [p.name for p in sorted(items,key=lambda p:(p.stat().st_mtime_ns,p.name))]
    def backup_details(self,id):
        rows=[]
        for name in self.backups(id):
            p=self.root/name; st=p.stat()
            rows.append({'name':name,'kind':self._backup_kind(id,name),'size':st.st_size,'mtime':st.st_mtime})
        return rows
    def _daily_backup(self,id,raw):
        """Keep the previous saved revision once per local day (11단계: 하루 1회 변경 시)."""
        checked_id(id); day=datetime.now().astimezone().strftime('%Y%m%d')
        if any(n.startswith(id+'.auto-'+day+'-') for n in self.backups(id)): return None
        p=self.root/(id+'.auto-'+day+'-'+uid())
        atomic_write(p,raw); return p.name
    def manual_backup(self,id):
        require_guard(self,id)
        with LOCK:
            raw=self.path(id).read_bytes()
            with closing(self._validate(id,raw)): pass
            p=self.root/(id+'.manual-'+uid()); atomic_write(p,raw); return p.name
    def auto_backups_over_limit(self,id):
        """Auto backups beyond the most recent AUTO_KEEP. Reported only; deleting them
        requires an explicit user setting/confirmation (11단계), so nothing is removed here."""
        autos=[n for n in self.backups(id) if self._backup_kind(id,n)=='auto']
        return autos[:-self.AUTO_KEEP] if len(autos)>self.AUTO_KEEP else []
    def prune_auto_backups(self,id,*,confirmed=False):
        require_guard(self,id)
        if not confirmed: raise ValueError('confirmation required')
        removed=[]
        for n in self.auto_backups_over_limit(id):
            p=self.root/n
            if p.is_symlink() or p.resolve().parent!=self.root: continue
            p.unlink(); removed.append(n)
        return removed
    def restore_snapshot(self,id,name):
        checked_id(id); require_guard(self,id)
        if not re.fullmatch(id+self.BACKUP_RE,name): raise ValueError('invalid snapshot')
        with LOCK:
            p=self.root/name
            if p.is_symlink() or p.resolve().parent!=self.root: raise ValueError('linked snapshot')
            raw=p.read_bytes()
            with closing(self._validate(id,raw)): pass
            target=self.path(id); self._backup(id,target.read_bytes()); atomic_write(target,raw)
    def restore(self,id):
        # Legacy 15-1 backup, not arbitrary path.
        require_guard(self,id)
        with LOCK:
            raw=self.path(id,True).read_bytes()
            with closing(self._validate(id,raw)): pass
            target=self.path(id); self._backup(id,target.read_bytes()); atomic_write(target,raw)
    def _listing_extra(self,w,info): return {}
    def listing(self,*,trash=False,archived=False,query='',favorite=None):
        rows=[]; errors=[]
        for p in sorted(self.root.iterdir()):
            if not re.fullmatch(r'[0-9a-f]{32}\.vault',p.name): continue
            id=p.stem
            try:
                w=self.open(id)
                try:
                    info=w.info(); flags=w.flags(); deleted=bool(w.db.execute('SELECT deleted FROM work').fetchone()[0])
                    if deleted!=trash or (not trash and flags['archived']!=archived) or (favorite is not None and flags['favorite']!=favorite): continue
                    searchable=[info[k] for k in ('title','subtitle','english_title','former_titles','author','coauthors','main_genre','subgenres','tags')]
                    if query.casefold() not in dump(searchable).casefold(): continue
                    rows.append({'id':id,'title':info['title'],'type':info['type'],'genre':info['main_genre'],**flags,**self._listing_extra(w,info)})
                finally: w.close()
            except Exception: errors.append({'id':id,'code':'VAULT_UNREADABLE'})
        return sorted(rows,key=lambda r:r['worked'] or r['modified'] or '',reverse=True),errors

class Project(Work):
    def info(self):
        title,kind=self.db.execute('SELECT title,type FROM work').fetchone(); return {'title':title,'type':kind,**{k:load(v) for k,v in self.db.execute('SELECT key,value FROM info')}}
    def flags(self): return {'pinned':False,**{k:load(v) for k,v in self.db.execute('SELECT key,value FROM work_flags')}}
    def history(self): return [(i,t,k,load(b),load(a)) for i,t,k,b,a in self.db.execute('SELECT * FROM work_history ORDER BY rowid')]
    def _record(self,k,b,a): self.db.execute('INSERT INTO work_history VALUES(?,?,?,?,?)',(uid(),now(),k,dump(b),dump(a)))
    def update_info(self,changes):
        # Validate entire edit before changing any value. No disk changes until save.
        for k,v in changes.items(): normalize(k,v)
        old=self.info(); new=dict(old,**changes)
        if new['title']!=old['title']:
            new['former_titles']=list(dict.fromkeys(new['former_titles']+[old['title']]))
        if new['type'] in TYPES[:3] and new['target_episodes'] is not None and new['episode_runtime'] is not None: new['total_runtime']=new['target_episodes']*new['episode_runtime']
        self.db.execute('SAVEPOINT edit_info')
        try:
            for k,v in new.items():
                if v==old[k]: continue
                if k=='title': self.db.execute('UPDATE work SET title=?',(v,))
                elif k=='type': self.db.execute('UPDATE work SET type=?',(v,))
                else: self.db.execute('UPDATE info SET value=? WHERE key=?',(dump(v),k))
                self._record(k,old[k],v)
            self.db.execute('RELEASE edit_info')
        except Exception:
            self.db.execute('ROLLBACK TO edit_info'); self.db.execute('RELEASE edit_info'); raise
    def rename(self,title): self.update_info({'title':title})
    def change_type(self,kind): self.update_info({'type':kind})
    def restore_field(self,history_id):
        row=self.db.execute('SELECT field,before FROM work_history WHERE id=?',(history_id,)).fetchone()
        if not row: raise ValueError('missing history')
        if row[0]=='status': self.set_status(load(row[1]))
        else: self.update_info({row[0]:load(row[1])})
    def _flag(self,k,v): self.db.execute('UPDATE work_flags SET value=? WHERE key=?',(dump(v),k))
    def set_status(self,v):
        if v not in STATES: raise ValueError('invalid status')
        old=self.flags()['status']
        if old!=v: self._flag('status',v); self._record('status',old,v)
    def set_favorite(self,v):
        if type(v) is not bool: raise ValueError('boolean required')
        self._flag('favorite',v)
    def set_pinned(self,v):
        # 2-9: 상단 고정은 즐겨찾기와 별개. 이전 버전 작품에는 키가 없을 수 있어 넣거나 바꾼다.
        if type(v) is not bool: raise ValueError('boolean required')
        self.db.execute('INSERT INTO work_flags VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('pinned',dump(v)))
    # 2-2 사용자 정의 항목: 작가가 이름을 붙인 추가 정보(공란·순서 자유). 작품 파일(암호화) 안에만 저장.
    CUSTOM_MAX=50
    def _custom_schema(self): self.db.execute('CREATE TABLE IF NOT EXISTS work_custom(position INTEGER PRIMARY KEY,name TEXT NOT NULL,value TEXT NOT NULL)')
    def custom_fields(self):
        self._custom_schema(); return [(n,v) for n,v in self.db.execute('SELECT name,value FROM work_custom ORDER BY position')]
    def set_custom_fields(self,items):
        items=list(items)
        if len(items)>self.CUSTOM_MAX: raise ValueError('too many custom fields')
        clean=[]
        for it in items:
            if not (isinstance(it,(list,tuple)) and len(it)==2 and all(isinstance(x,str) for x in it)): raise ValueError('pair of text required')
            n,v=it[0].strip(),it[1]
            if not n or len(n)>40 or len(v)>5000: raise ValueError('invalid custom field')
            clean.append((n,v))
        if len({n for n,_ in clean})!=len(clean): raise ValueError('duplicate custom field')
        self._custom_schema(); self.db.execute('SAVEPOINT custom')
        try:
            self.db.execute('DELETE FROM work_custom')
            for i,(n,v) in enumerate(clean): self.db.execute('INSERT INTO work_custom VALUES(?,?,?)',(i,n,v))
            self.db.execute('RELEASE custom')
        except Exception:
            self.db.execute('ROLLBACK TO custom'); self.db.execute('RELEASE custom'); raise
    def set_archived(self,v):
        if type(v) is not bool: raise ValueError('boolean required')
        self._flag('archived',v)
    def trash(self,deleted=True):
        if type(deleted) is not bool: raise ValueError('boolean required')
        if bool(self.db.execute('SELECT deleted FROM work').fetchone()[0])!=deleted:
            super().trash(deleted); self._flag('trashed_at',now() if deleted else None)
    def save(self):
        require_guard(self.repo,self.id)
        with LOCK:
            p=self.repo.path(self.id)
            if p.read_bytes()!=self.base: raise RuntimeError('stale revision')
            self._flag('modified',now()); self.db.commit()
            if self.db.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('invalid reference')
            raw=encrypt(self.db.serialize(),self.repo.password)
            # v1.42 (D1): was one snapshot per save (unbounded); now one auto backup per day.
            self.repo._daily_backup(self.id,self.base); atomic_write(p,raw); self.base=raw
    def discard(self):
        # Reopen last saved revision, including changes committed to memory only.
        new=self.repo.open(self.id); self.db.close(); self.db,self.base=new.db,new.base
