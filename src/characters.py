"""15-3 partial character module. Local synthetic-data prototype only."""
import unicodedata
from contextlib import closing
from works import Catalog, Project, dump, load, now
from core import uid
GROUPS={
'A':'이름|뜻|한자|영문|표시명|약칭|별명|역할|성별|나이|생일|국적|출신|한 줄 소개',
'B':'키|체중|체형|얼굴형|피부톤|눈색|눈모양|머리색|헤어스타일|머리길이|인상|신체 특징|흉터·문신|표정|목소리|패션|액세서리',
'C':'직업|직급|조직|학력|전공|경력|경제력|사회적 지위|거주지|전문 분야',
'D':'성격|외적 모습|내적 모습|장점|단점|가치관|신념|도덕성|욕망|공포|트라우마|콤플렉스|약점|MBTI',
'E':'좋아함|싫어함|취미|특기|음식|생활습관|수면|스트레스 해소|음주·흡연|건강',
'F':'가족|성장|어린 시절|과거 사건|연애·결혼|인간관계|비밀|현재 상황',
'G':'말투|자주 쓰는 표현|언어 습관|존댓말/반말|상대별 호칭|감정별 말투|행동|무의식 습관|감정 표현|대표 대사',
'H':'서사 역할|목표|동기|외적 갈등|내적 갈등|주요 사건|성장|예정 최초 등장|예정 마지막 등장|결말',
'I':'이미지 콘셉트|대표 몸짓|의상|연출|가상 캐스팅 참고',
'J':'작가 메모|추가 정보|생존 상태'}
FIELDS=tuple((g,k) for g,s in GROUPS.items() for k in s.split('|'))
# 성장 occurs in two groups; keep group-qualified field keys.
KEYS=tuple(g+':'+k for g,k in FIELDS)
ROLES=('주연','조연','악역','단역','특수','미정·기타')
CHO='ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'
def norm(s): return ''.join(unicodedata.normalize('NFC',s).casefold().split())
def initial(s): return ''.join(CHO[(ord(c)-44032)//588] if 44032<=ord(c)<=55203 else c for c in norm(s))
class Duplicate(ValueError): pass
class CharacterCatalog(Catalog):
 def open(self,id):
  raw=self.path(id).read_bytes(); db=self._validate(id,raw)
  try:
   db.executescript('''CREATE TABLE IF NOT EXISTS profiles(cid TEXT PRIMARY KEY REFERENCES character(id),data TEXT NOT NULL,temporary INTEGER NOT NULL DEFAULT 0,archived INTEGER NOT NULL DEFAULT 0,favorite INTEGER NOT NULL DEFAULT 0); CREATE TABLE IF NOT EXISTS name_alias(cid TEXT REFERENCES character(id),name TEXT NOT NULL,active INTEGER NOT NULL,PRIMARY KEY(cid,name)); CREATE TABLE IF NOT EXISTS profile_history(id TEXT PRIMARY KEY,cid TEXT REFERENCES character(id),at TEXT,old TEXT,new TEXT); CREATE TABLE IF NOT EXISTS name_candidate(id TEXT PRIMARY KEY,name TEXT NOT NULL,assigned INTEGER NOT NULL DEFAULT 0);''')
   return CharacterProject(self,id,db,raw)
  except Exception: db.close(); raise
 def names(self):
  # Aggregate only registered vaults inside the configured repository.
  result=[]; errors=[]
  for p in self.root.iterdir():
   if p.suffix!='.vault' or len(p.stem)!=32: continue
   try:
    with closing(self.open(p.stem)) as w:
     if w.db.execute('SELECT deleted FROM work').fetchone()[0]: continue
     result.extend((p.stem,c,n) for c,n in w.db.execute('SELECT id,name FROM character WHERE deleted=0'))
   except Exception: errors.append(p.stem)
  return result,errors
class CharacterProject(Project):
 def profile(self,cid):
  row=self.db.execute('SELECT name,alias FROM character WHERE id=?',(cid,)).fetchone()
  if row is None: raise ValueError('missing character')
  p=dict.fromkeys(KEYS,''); p['A:이름']=row[0]; p['A:별명']=row[1]; p['A:역할']='미정·기타'
  stored=self.db.execute('SELECT data FROM profiles WHERE cid=?',(cid,)).fetchone()
  if stored: p.update(load(stored[0])); p['A:이름']=row[0]
  return p
 def duplicate(self,name,exclude=None):
  return [(i,n) for i,n in self.db.execute('SELECT id,name FROM character WHERE deleted=0') if i!=exclude and norm(n)==norm(name)]
 def add_character(self,name,alias='',*,allow_duplicate=False,temporary=False):
  if self.duplicate(name) and not allow_duplicate: raise Duplicate('explicit duplicate approval required')
  cid=super().add_character(name,alias); self.db.execute('INSERT INTO profiles(cid,data,temporary) VALUES(?,?,?)',(cid,dump(self.profile(cid)),int(temporary))); return cid
 def update_profile(self,cid,changes,*,allow_duplicate=False):
  if any(k not in KEYS or not isinstance(v,str) for k,v in changes.items()): raise ValueError('invalid profile field')
  old=self.profile(cid); new=dict(old,**changes)
  if not new['A:이름'].strip() or new['A:역할'] not in ROLES: raise ValueError('invalid name or role')
  if new['A:이름']!=old['A:이름'] and self.duplicate(new['A:이름'],cid) and not allow_duplicate: raise Duplicate('explicit duplicate approval required')
  self.db.execute('SAVEPOINT profile_edit')
  try:
   self.db.execute('UPDATE character SET name=?,alias=? WHERE id=?',(new['A:이름'],new['A:별명'],cid))
   self.db.execute('INSERT INTO profiles(cid,data) VALUES(?,?) ON CONFLICT(cid) DO UPDATE SET data=excluded.data',(cid,dump(new)))
   self.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?)',(uid(),cid,now(),dump(old),dump(new)))
   self.db.execute('RELEASE profile_edit')
  except Exception:
   self.db.execute('ROLLBACK TO profile_edit'); self.db.execute('RELEASE profile_edit'); raise
 def rename_character(self,id,name): self.update_profile(id,{'A:이름':name})
 def add_alias(self,cid,name,active=False):
  if not name.strip(): raise ValueError('empty alias')
  self.db.execute('INSERT INTO name_alias VALUES(?,?,?)',(cid,name,int(active)))
 def speakers(self,prefix):
  if not norm(prefix): return []
  result=[]
  for cid,name,alias in self.db.execute('SELECT c.id,c.name,c.alias FROM character c LEFT JOIN profiles p ON p.cid=c.id WHERE c.deleted=0 AND COALESCE(p.archived,0)=0'):
   p=self.profile(cid); values=[name,p['A:표시명']]+[n for n, in self.db.execute('SELECT name FROM name_alias WHERE cid=? AND active=1',(cid,))]
   if any(norm(prefix) in norm(v) or norm(prefix) in initial(v) for v in values): result.append((cid,name))
  return sorted(result,key=lambda r:(r[1],r[0]))
 def impact(self,cid): return self.db.execute('SELECT COUNT(*),COUNT(DISTINCT scene_id) FROM block WHERE speaker=?',(cid,)).fetchone()
 def trash_character(self,cid,*,confirmed=False):
  self.profile(cid)
  if not confirmed: raise ValueError('confirmation required')
  self.db.execute('UPDATE character SET deleted=1 WHERE id=?',(cid,))
 def restore_character(self,cid,*,allow_duplicate=False):
  p=self.profile(cid)
  if self.duplicate(p['A:이름'],cid) and not allow_duplicate: raise Duplicate('restore conflict')
  self.db.execute('UPDATE character SET deleted=0 WHERE id=?',(cid,))
 def duplicate_character(self,cid):
  p=self.profile(cid); name=p['A:이름']+' - 복제본'; new=self.add_character(name); p['A:이름']=name; p['J:작가 메모']=''; p['G:대표 대사']=''; p['G:상대별 호칭']=''; self.update_profile(new,p); return new
 def candidate(self,name):
  if not name.strip(): raise ValueError('empty candidate')
  id=uid(); self.db.execute('INSERT INTO name_candidate VALUES(?,?,0)',(id,name)); return id
