"""Partial offline writing core; synthetic test data only. No network."""
from characters import CharacterCatalog, CharacterProject
from works import dump, load
from core import uid
from contextlib import contextmanager
from io import BytesIO
import math

class WritingCatalog(CharacterCatalog):
    def open(self,id):
        old=super().open(id)
        try:
            old.db.executescript('''CREATE TABLE IF NOT EXISTS block_extra(id TEXT PRIMARY KEY REFERENCES block(id),kind TEXT NOT NULL,label TEXT NOT NULL DEFAULT '',style TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS scene_meta(id TEXT PRIMARY KEY REFERENCES scene(id),data TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS episode_meta(id TEXT PRIMARY KEY REFERENCES episode(id),data TEXT NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS relation(id TEXT PRIMARY KEY,a TEXT NOT NULL REFERENCES character(id),b TEXT NOT NULL REFERENCES character(id),data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS note(id TEXT PRIMARY KEY,category TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,secret INTEGER NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS journal(id TEXT PRIMARY KEY,day TEXT NOT NULL,body TEXT NOT NULL,goal INTEGER NOT NULL);''')
            return WritingProject(self,id,old.db,old.base)
        except Exception: old.close(); raise

class WritingProject(CharacterProject):
    @contextmanager
    def edit(self):
        self.db.execute('SAVEPOINT writing_edit')
        try: yield
        except BaseException:
            self.db.execute('ROLLBACK TO writing_edit'); self.db.execute('RELEASE writing_edit'); raise
        else: self.db.execute('RELEASE writing_edit')
    def append(self,scene,kind,body,*,speaker=None,label='',style=''):
        if kind not in ('dialogue','action','parenthetical','transition','other') or not isinstance(body,str) or not isinstance(label,str) or not isinstance(style,str): raise ValueError('invalid block')
        if kind!='dialogue' and (speaker is not None or label): raise ValueError('non-dialogue speaker')
        if kind=='dialogue' and not speaker and not label.strip(): raise ValueError('speaker required')
        if speaker and not self.db.execute('SELECT 1 FROM character WHERE id=? AND deleted=0',(speaker,)).fetchone(): raise ValueError('invalid speaker')
        if not self.db.execute('SELECT 1 FROM scene s JOIN episode e ON e.id=s.episode_id LEFT JOIN scene_meta sm ON sm.id=s.id LEFT JOIN episode_meta em ON em.id=e.id WHERE s.id=? AND COALESCE(sm.deleted,0)=0 AND COALESCE(em.deleted,0)=0',(scene,)).fetchone(): raise ValueError('inactive scene')
        with self.edit():
            id=self.add_block(scene,'dialogue' if kind=='dialogue' else 'action',body,speaker)
            self.db.execute('INSERT INTO block_extra VALUES(?,?,?,?)',(id,kind,label,style))
        return id
    def blocks(self,scene):
        return self.db.execute('SELECT b.id,COALESCE(x.kind,b.kind),b.speaker,COALESCE(NULLIF(x.label,\'\'),c.name,\'\'),b.body,COALESCE(x.style,\'\') FROM block b LEFT JOIN block_extra x ON x.id=b.id LEFT JOIN character c ON c.id=b.speaker WHERE b.scene_id=? ORDER BY b.position',(scene,)).fetchall()
    def update_body(self,id,body):
        if not isinstance(body,str): raise ValueError('text required')
        if self.db.execute('UPDATE block SET body=? WHERE id=?',(body,id)).rowcount!=1: raise ValueError('missing block')
    def set_meta(self,kind,id,data):
        table={'scene':'scene_meta','episode':'episode_meta'}[kind]
        if not isinstance(data,dict): raise ValueError('metadata required')
        self.db.execute(f'INSERT INTO {table}(id,data) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(id,dump(data)))
    def trash_section(self,kind,id,*,confirmed=False,deleted=True):
        if not confirmed: raise ValueError('confirmation required')
        table={'scene':'scene_meta','episode':'episode_meta'}[kind]
        self.db.execute(f'INSERT INTO {table}(id,data,deleted) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET deleted=excluded.deleted',(id,'{}',int(deleted)))
    def move_scene(self,scene,episode,*,confirmed=False):
        if not confirmed: raise ValueError('confirmation required')
        if self.db.execute('UPDATE scene SET episode_id=?,position=(SELECT COALESCE(MAX(position),0)+1 FROM scene WHERE episode_id=?) WHERE id=?',(episode,episode,scene)).rowcount!=1: raise ValueError('missing scene')
    def duplicate_scene(self,scene,episode):
        heading=self.db.execute('SELECT heading FROM scene WHERE id=?',(scene,)).fetchone()
        if not heading: raise ValueError('missing scene')
        with self.edit():
            new=self.add_scene(episode,heading[0]); meta=self.db.execute('SELECT data FROM scene_meta WHERE id=?',(scene,)).fetchone()
            if meta: self.set_meta('scene',new,load(meta[0]))
            for id,kind,speaker,body in self.db.execute('SELECT id,kind,speaker,body FROM block WHERE scene_id=? ORDER BY position',(scene,)).fetchall():
                b=self.add_block(new,kind,body,speaker); x=self.db.execute('SELECT kind,label,style FROM block_extra WHERE id=?',(id,)).fetchone()
                if x: self.db.execute('INSERT INTO block_extra VALUES(?,?,?,?)',(b,*x))
        return new
    def relationship(self,a,b,label,x=0,y=0):
        if a==b or not isinstance(label,str) or not all(isinstance(n,(int,float)) and math.isfinite(n) for n in (x,y)): raise ValueError('invalid relation')
        id=uid(); self.db.execute('INSERT INTO relation VALUES(?,?,?,?)',(id,a,b,dump({'label':label,'x':x,'y':y}))); return id
    def add_note(self,category,title,body,secret=False):
        if not all(isinstance(v,str) for v in (category,title,body)) or not title.strip(): raise ValueError('invalid note')
        id=uid(); self.db.execute('INSERT INTO note VALUES(?,?,?,?,?,0)',(id,category,title,body,int(secret))); return id
    def notes(self,include_secret=False):
        return self.db.execute('SELECT id,category,title,body FROM note WHERE deleted=0 AND (secret=0 OR ?=1)',(int(include_secret),)).fetchall()
    def active_scenes(self,episode=None):
        return self.db.execute('SELECT s.id,s.heading FROM scene s JOIN episode e ON e.id=s.episode_id LEFT JOIN scene_meta sm ON sm.id=s.id LEFT JOIN episode_meta em ON em.id=e.id WHERE COALESCE(sm.deleted,0)=0 AND COALESCE(em.deleted,0)=0 AND (? IS NULL OR e.id=?) ORDER BY e.position,s.position',(episode,episode)).fetchall()
    def text(self,episode=None):
        chunks=[]
        for s,h in self.active_scenes(episode):
            chunks.append(h)
            for _,kind,_,label,body,style in self.blocks(s): chunks.append((label+'\n' if kind=='dialogue' else '')+body)
        return '\n\n'.join(chunks)
    def docx_bytes(self,episode=None):
        from docx import Document
        d=Document(); d.core_properties.author=''; d.core_properties.last_modified_by=''; d.core_properties.comments=''
        for s,h in self.active_scenes(episode):
            d.add_heading(h,level=1)
            for _,kind,_,label,body,style in self.blocks(s):
                if kind=='dialogue': d.add_paragraph(label)
                d.add_paragraph(body)
        out=BytesIO(); d.save(out); return out.getvalue()
    def stats(self,episode=None):
        rows=[b for s,_ in self.active_scenes(episode) for b in self.blocks(s)]
        return {'characters':sum(len(b[4]) for b in rows),'nonspace':sum(sum(not c.isspace() for c in b[4]) for b in rows),'dialogues':sum(b[1]=='dialogue' for b in rows)}
    def search_body(self,query):
        if not query: return []
        return [(s,b[0],b[4]) for s,_ in self.active_scenes() for b in self.blocks(s) if query in b[4]]
    def add_journal(self,day,body,goal):
        if type(goal) is not int or goal<0: raise ValueError('invalid goal')
        id=uid(); self.db.execute('INSERT INTO journal VALUES(?,?,?,?)',(id,day,body,goal)); return id
