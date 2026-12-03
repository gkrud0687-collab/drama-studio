"""인물 편의 기능 (03-11) — 작품 암호화 파일 안에서만 동작. 네트워크·AI 없음.

* 즐겨찾기·고정·보관함·임시 표시 (profiles 표의 깃발). 보관함은 무기한, 자동 보관·자동 삭제 없음.
* 조회: 미사용(대사 없음), 관계 미등록(관계선 없음), 미등록 화자(인물 ID 없이 이름만 적힌 대사).
* 인물 비교: 선택한 항목의 값과 '같음/다름'만 표시 — 의미·매력·유사성 평가는 하지 않는다.
* 작성 현황: 작가가 고른 항목의 입력 여부만 센다.
* 인물 템플릿: 프로필 항목 값 묶음. 이름은 복사하지 않는다.
* 개별 백업: 선택한 묶음을 데이터 폴더 비밀번호로 암호화한 파일 1개. 관계·원고는 참조이므로 넣지 않으며,
  복원은 '기존 인물 덮어쓰기 / 새 인물로 / 취소' 중 선택. 다른 작품의 원고는 바꾸지 않는다.
"""
import base64, hashlib, json
from datetime import datetime, timezone
from core import uid, encrypt, decrypt, checked_id
from characters import KEYS, ROLES, GROUPS
from works import dump, load

MAGIC = b'DSCHAR1\n'
PARTS = ('profile', 'images', 'periods', 'tones', 'addresses', 'history')
PART_NAMES = {'profile': '프로필', 'images': '대표·참고 이미지', 'periods': '시기별 프로필', 'tones': '말투', 'addresses': '호칭 (상대 인물이 있는 작품에서만 복원)', 'history': '수정 이력'}
GROUP_NAMES = {'A': '기본', 'B': '외형', 'C': '사회', 'D': '성격', 'E': '취향·생활', 'F': '관계·과거', 'G': '말투·행동', 'H': '서사', 'I': '이미지', 'J': '메모'}
MAX_COMPARE = 4
MAX_FILE = 200 * 1024 * 1024


def _now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')


class CharExtrasMixin:
    def _charextras_schema(self):
        cols = {r[1] for r in self.db.execute('PRAGMA table_info(profiles)')}
        if 'pinned' not in cols: self.db.execute('ALTER TABLE profiles ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0')
        self.db.execute('CREATE TABLE IF NOT EXISTS character_template(id TEXT PRIMARY KEY,name TEXT NOT NULL,data TEXT NOT NULL,created TEXT NOT NULL)')
        for r in self.db.execute('SELECT c.id FROM character c LEFT JOIN profiles p ON p.cid=c.id WHERE p.cid IS NULL').fetchall():
            self.db.execute('INSERT INTO profiles(cid,data) VALUES(?,?)', (r[0], dump(self.profile(r[0]))))

    # ------------------------------------------------------------ flags
    def char_flags(self):
        """{인물 ID: {'favorite','pinned','archived','temporary'}} — 휴지통 인물 포함."""
        return {cid: {'favorite': bool(f), 'pinned': bool(p), 'archived': bool(a), 'temporary': bool(t)} for cid, f, p, a, t in
                self.db.execute('SELECT cid,favorite,pinned,archived,temporary FROM profiles')}

    def set_char_flags(self, cids, **flags):
        """일괄 작업 가능. 허용: favorite, pinned, archived, temporary (참/거짓)."""
        if not flags or any(k not in ('favorite', 'pinned', 'archived', 'temporary') or not isinstance(v, bool) for k, v in flags.items()): raise ValueError('invalid flag')
        cids = list(cids)
        for cid in cids: self.profile(cid)
        for cid in cids:
            for k, v in flags.items(): self.db.execute(f'UPDATE profiles SET {k}=? WHERE cid=?', (int(v), cid))

    def set_roles(self, cids, role):
        if role not in ROLES: raise ValueError('invalid role')
        for cid in cids: self.update_profile(cid, {'A:역할': role}, allow_duplicate=True)

    def add_characters_bulk(self, names, *, temporary=False):
        """일괄 등록: 빈 줄 무시, 이미 있는 이름(또는 같은 목록 안 중복)은 건너뛰고 알려 준다. 동명이인은 따로 확인해서 하나씩."""
        added, skipped, seen = [], [], set()
        for n in names:
            n = n.strip()
            if not n: continue
            from characters import norm
            if norm(n) in seen or self.duplicate(n): skipped.append(n); continue
            seen.add(norm(n)); added.append(self.add_character(n, temporary=temporary))
        return added, skipped

    # ------------------------------------------------------------ lookups
    def char_usage(self):
        """{인물 ID: (대사 수, 씬 수)} — 원고 블록을 그대로 세며 따로 저장하지 않는다 (03-12 중복 저장 금지)."""
        return {cid: (n, s) for cid, n, s in self.db.execute(
            'SELECT b.speaker,COUNT(*),COUNT(DISTINCT b.scene_id) FROM block b JOIN scene sc ON sc.id=b.scene_id WHERE b.speaker IS NOT NULL GROUP BY b.speaker')}

    def related_ids(self):
        ids = set()
        for a, b in self.db.execute('SELECT e.a,e.b FROM rel_edge e JOIN rel_map m ON m.id=e.map_id WHERE e.deleted=0 AND m.deleted=0'): ids.update((a, b))
        return ids

    def unregistered_speakers(self):
        """인물 ID 없이 이름만 적힌 대사: [(이름, 대사 수, [씬 ID…])]."""
        out = {}
        for label, scene in self.db.execute("SELECT x.label,b.scene_id FROM block b JOIN block_extra x ON x.id=b.id WHERE b.speaker IS NULL AND x.label<>'' ORDER BY b.rowid"):
            n, scenes = out.get(label, (0, []))
            if scene not in scenes: scenes.append(scene)
            out[label] = (n + 1, scenes)
        return sorted(((k, n, s) for k, (n, s) in out.items()), key=lambda r: (-r[1], r[0]))

    def character_scenes(self, cid):
        """원고 이동용: 이 인물의 대사가 있는 씬 [(씬 ID, 회차 제목, 씬 제목, 대사 수)] — 원고 순서."""
        return [(s, et, h, n) for s, et, h, n in self.db.execute(
            'SELECT sc.id,e.title,sc.heading,COUNT(*) FROM block b JOIN scene sc ON sc.id=b.scene_id JOIN episode e ON e.id=sc.episode_id '
            'WHERE b.speaker=? GROUP BY sc.id ORDER BY e.position,sc.position', (cid,))]

    # ------------------------------------------------------------ compare / completion
    def compare_characters(self, cids, keys):
        cids = list(dict.fromkeys(cids))
        if not 2 <= len(cids) <= MAX_COMPARE: raise ValueError('compare 2..4')
        if not keys or any(k not in KEYS for k in keys): raise ValueError('invalid keys')
        profs = [self.profile(c) for c in cids]; rows = []
        for k in keys:
            vals = [p.get(k, '') for p in profs]
            filled = [v.strip() for v in vals if v.strip()]
            state = '비어 있음' if not filled else ('같음' if len(filled) == len(vals) and len(set(filled)) == 1 else '다름')
            rows.append((k, vals, state))
        return rows

    def completion(self, cid, keys):
        """작가가 고른 항목의 입력 여부만: (입력 수, 전체 수, 빈 항목 목록)."""
        keys = [k for k in keys if k in KEYS]; p = self.profile(cid)
        missing = [k for k in keys if not p.get(k, '').strip()]
        return len(keys) - len(missing), len(keys), missing

    # ------------------------------------------------------------ templates
    def save_char_template(self, name, cid, keys=None):
        if not isinstance(name, str) or not name.strip() or len(name) > 60: raise ValueError('invalid name')
        p = self.profile(cid); keys = [k for k in (keys or KEYS) if k in KEYS and k not in ('A:이름', 'A:별명')]
        data = {k: p[k] for k in keys if p.get(k, '').strip()}
        id = uid(); self.db.execute('INSERT INTO character_template VALUES(?,?,?,?)', (id, name.strip(), dump(data), _now())); return id

    def char_templates(self):
        return [{'id': i, 'name': n, 'data': load(d)} for i, n, d in self.db.execute('SELECT id,name,data FROM character_template ORDER BY created,name')]

    def delete_char_template(self, id, *, confirmed=False):
        if not confirmed: raise PermissionError('confirmation required')
        self.db.execute('DELETE FROM character_template WHERE id=?', (id,))

    def add_from_template(self, tid, name, *, allow_duplicate=False):
        row = self.db.execute('SELECT data FROM character_template WHERE id=?', (tid,)).fetchone()
        if not row: raise ValueError('missing template')
        cid = self.add_character(name, allow_duplicate=allow_duplicate)
        data = {k: v for k, v in load(row[0]).items() if k in KEYS and isinstance(v, str)}
        if data.get('A:역할') not in ROLES: data.pop('A:역할', None)
        if data: self.update_profile(cid, data, allow_duplicate=True)
        return cid

    # ------------------------------------------------------------ individual backup
    def export_character(self, cid, parts=PARTS, groups=tuple(GROUPS)):
        p = self.profile(cid); parts = [x for x in parts if x in PARTS]
        if not parts: raise ValueError('nothing selected')
        doc = {'format': 'drama-studio-character', 'version': 1, 'cid': cid, 'name': p['A:이름'], 'work': self.id, 'parts': parts, 'at': _now()}
        if 'profile' in parts:
            doc['profile'] = {k: v for k, v in p.items() if k.split(':')[0] in groups or k in ('A:이름', 'A:역할')}
        if 'images' in parts:
            doc['images'] = [{'main': m, 'category': c, 'title': t, 'note': n, 'position': pos, 'png': base64.b64encode(png).decode(), 'sha256': sh, 'width': w, 'height': h}
                             for m, c, t, n, pos, png, sh, w, h in self.db.execute(
                                 'SELECT main,category,title,note,position,png,sha256,width,height FROM character_image WHERE cid=? ORDER BY main DESC,position', (cid,))]
        if 'periods' in parts:
            doc['periods'] = [{'name': n, 'data': d, 'png': base64.b64encode(png).decode() if png else ''} for n, d, png in
                              self.db.execute('SELECT name,data,png FROM char_period WHERE cid=? AND deleted=0 ORDER BY position', (cid,))]
        if 'tones' in parts:
            doc['tones'] = [{'situation': t['situation'], 'text': t['text']} for t in self.tones(cid)]
        if 'addresses' in parts:
            doc['addresses'] = [{k: x[k] for k in ('src', 'dst', 'term', 'note')} for x in self.addresses(cid) if x['scope'] == 'work']
        if 'history' in parts:
            doc['history'] = [{'at': a, 'old': o, 'new': n} for a, o, n in self.db.execute('SELECT at,old,new FROM profile_history WHERE cid=? ORDER BY rowid', (cid,))]
        plain = json.dumps(doc, ensure_ascii=False).encode('utf-8')
        return MAGIC + encrypt(plain, self.repo.password)

    def read_character_backup(self, raw):
        """파일 검사만 (바꾸지 않음). 다른 데이터 폴더 비밀번호로 만든 파일이면 ValueError."""
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_FILE or not raw.startswith(MAGIC): raise ValueError('not a character backup')
        try: doc = json.loads(decrypt(bytes(raw[len(MAGIC):]), self.repo.password).decode('utf-8'))
        except Exception: raise ValueError('cannot decrypt')
        if not isinstance(doc, dict) or doc.get('format') != 'drama-studio-character' or doc.get('version') != 1: raise ValueError('invalid backup')
        checked_id(doc.get('cid'))
        prof = doc.get('profile', {})
        if not isinstance(prof, dict) or any(k not in KEYS or not isinstance(v, str) or len(v) > 200_000 for k, v in prof.items()): raise ValueError('invalid profile')
        for im in doc.get('images', []):
            png = base64.b64decode(im['png'], validate=True)
            if hashlib.sha256(png).hexdigest() != im['sha256'] or not png.startswith(b'\x89PNG'): raise ValueError('image check failed')
        doc['exists'] = bool(self.db.execute('SELECT 1 FROM character WHERE id=? AND deleted=0', (doc['cid'],)).fetchone())
        return doc

    def restore_character_backup(self, raw, mode):
        """mode: 'existing' = 같은 ID 인물에 덮어쓰기(이 작품에 그 인물이 있을 때만), 'new' = 새 ID 인물로 추가."""
        doc = self.read_character_backup(raw)
        if mode not in ('existing', 'new') or (mode == 'existing' and not doc['exists']): raise ValueError('invalid mode')
        if 'images' in doc.get('parts', []):
            from charimages import MAX_IMAGES_PER_WORK
            keep = self.db.execute('SELECT COUNT(*) FROM character_image WHERE cid<>?', (doc['cid'] if mode == 'existing' else '',)).fetchone()[0]
            if keep + len(doc.get('images', [])) > MAX_IMAGES_PER_WORK: raise ValueError('too many images')
        self.db.execute('SAVEPOINT char_restore')
        try:
            cid = self._restore(doc, mode)
            self.db.execute('RELEASE char_restore'); return cid
        except Exception:
            self.db.execute('ROLLBACK TO char_restore'); self.db.execute('RELEASE char_restore'); raise

    def _restore(self, doc, mode):
        prof = dict(doc.get('profile', {}))
        if mode == 'new':
            name = prof.get('A:이름') or doc.get('name') or '복원 인물'
            cid = self.add_character(name, allow_duplicate=True)
        else:
            cid = doc['cid']
        if prof.get('A:역할') not in ROLES: prof.pop('A:역할', None)
        if mode == 'new': prof.pop('A:이름', None)
        if prof: self.update_profile(cid, prof, allow_duplicate=True)
        if 'images' in doc.get('parts', []):
            self.db.execute('DELETE FROM character_image WHERE cid=?', (cid,))
            for im in doc.get('images', []):
                png = base64.b64decode(im['png'])
                self.db.execute('INSERT INTO character_image VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                                (uid(), cid, int(bool(im['main'])), str(im['category'])[:20] or '기타', str(im['title'])[:200], str(im['note'])[:2000], int(im['position']), png, im['sha256'], int(im['width']), int(im['height']), _now()))
        parts = doc.get('parts', [])
        if 'periods' in parts:      # 회차 범위는 작품마다 다르므로 비워서 복원
            for p in doc.get('periods', [])[:30]:
                d = {k: v for k, v in json.loads(p['data']).items() if isinstance(v, str)} if isinstance(p.get('data'), str) else {}
                pid = self.add_period(cid, str(p.get('name', '시기'))[:60] or '시기', d)
                if p.get('png'):
                    png = base64.b64decode(p['png'], validate=True)
                    if png.startswith(b'\x89PNG'): self.set_period_image(pid, png)
        if 'tones' in parts:
            for t in doc.get('tones', [])[:200]: self.add_tone(cid, str(t.get('situation', ''))[:60], str(t.get('text', ''))[:5000] or '-')
        self._restored_addresses = 0
        if 'addresses' in parts:      # 상대가 이 작품에 있을 때만 (없는 인물을 만들지 않음). 작품 전체 범위만 백업됨
            old = doc['cid']
            for x in doc.get('addresses', []):
                other = x['dst'] if x['src'] == old else x['src']
                if not self.db.execute('SELECT 1 FROM character WHERE id=? AND deleted=0', (other,)).fetchone() or other == cid: continue
                src, dst = (cid, other) if x['src'] == old else (other, cid)
                if any(a['src'] == src and a['dst'] == dst and a['term'] == x['term'] and a['scope'] == 'work' for a in self.addresses(cid)): continue
                self.add_address(src, dst, str(x['term'])[:60], 'work', note=str(x.get('note', ''))[:2000]); self._restored_addresses += 1
        if 'history' in doc.get('parts', []):
            for h in doc.get('history', []):
                if all(isinstance(h.get(k), str) for k in ('at', 'old', 'new')):
                    self.db.execute('INSERT INTO profile_history VALUES(?,?,?,?,?)', (uid(), cid, h['at'], h['old'], h['new']))
        return cid
