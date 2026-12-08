"""v1.42 final storage layer used by the real application.

* Only this layer may be constructed once core.enable_strict() is called (fixes D3).
* All writes run inside RecoveryCatalog.write_guard (OS lock).
* No network, no AI, no file access outside the user-chosen data folder.
"""
import dialogue_types
import hashlib, json, os, unicodedata
from pathlib import Path
from contextlib import closing
from core import checked_id, encrypt, decrypt, atomic_write, uid, require_guard
from recovery import RecoveryCatalog
from covers import CoverMixin
from sections import SectionsMixin
from findreplace import FindReplaceMixin
from planning import PlanningMixin
from records import RecordsMixin
from worksearch import WorkSearchMixin
from charimages import CharImagesMixin
from charextras import CharExtrasMixin
from speech import SpeechMixin
from sceneimages import SceneImagesMixin
from materialimages import MaterialImagesMixin
from materialfiles import MaterialFilesMixin
from sectionpurge import SectionPurgeMixin
from charfields import CharFieldsMixin
from charfilters import CharFiltersMixin
from charlife import CharLifeMixin
from templates import TemplatesMixin
from storage import StorageCatalogMixin, VersionsMixin
from protection import ProtectedProject
from characters import norm, CHO, ROLES
from works import dump, load
from relmap import RelMapMixin

MARKER = 'drama-studio.folder'
MARKER_TEXT = b'drama-studio-folder-v1'
CLOUD_HINTS = ('onedrive', 'dropbox', 'google drive', 'googledrive', 'my drive', 'icloud', 'icloud drive', 'box sync', 'mega')
KINDS = ('action', 'dialogue', 'parenthetical', 'transition', 'other')


def cloud_folder_warning(path):
    """11단계: 클라우드 동기화 경로 검사·경고. Name-based check only (no file system scan)."""
    parts = [p.casefold() for p in Path(path).parts]
    return any(any(h in part for h in CLOUD_HINTS) for part in parts)


class FolderPassword:
    """Folder marker that lets the app verify the password before opening works.
    The marker contains only a fixed token encrypted with the folder password."""
    @staticmethod
    def exists(root):
        return (Path(root) / MARKER).is_file()

    @staticmethod
    def initialise(root, password):
        root = Path(root)
        p = root / MARKER
        if p.exists() or p.is_symlink(): raise FileExistsError('folder already initialised')
        if any(root.iterdir()): raise ValueError('folder not empty')
        atomic_write(p, encrypt(MARKER_TEXT, password))

    @staticmethod
    def verify(root, password):
        p = Path(root) / MARKER
        if p.is_symlink(): raise ValueError('linked marker')
        try:
            return decrypt(p.read_bytes(), password) == MARKER_TEXT
        except Exception:
            return False


# ---------------- speaker search (04-1, 12-7, 13-3) ----------------
_JAMO_FINAL_TO_INITIAL = {
    # 종성 index -> 초성 compatibility jamo, for "갓" typed while composing "가ㅅ…"
    1: 'ㄱ', 2: 'ㄲ', 4: 'ㄴ', 7: 'ㄷ', 8: 'ㄹ', 16: 'ㅁ', 17: 'ㅂ', 19: 'ㅅ', 20: 'ㅆ', 21: 'ㅇ', 22: 'ㅈ', 23: 'ㅊ', 24: 'ㅋ', 25: 'ㅌ', 26: 'ㅍ', 27: 'ㅎ'}


def _syll(c):
    o = ord(c) - 0xAC00
    if 0 <= o < 11172: return o // 588, (o % 588) // 28, o % 28
    return None


def _char_match(q, c, last):
    if q == c: return True
    if q in CHO: return _syll(c) is not None and CHO[_syll(c)[0]] == q
    if last:
        sq, sc = _syll(q), _syll(c)
        if sq and sc and sq[2] == 0 and sq[:2] == sc[:2]: return True  # '가' typed, name has '강'
    return False


def _prefix_match(query, text):
    """True when `query` matches the start of `text` (Hangul syllable / 초성 / composing)."""
    if not query: return False
    if len(query) <= len(text) and all(_char_match(q, c, i == len(query) - 1) for i, (q, c) in enumerate(zip(query, text))):
        return True
    # A trailing 받침 may really be the next syllable's 초성 while the IME is composing:
    # "갓" should match "가상". Split it into "가"+"ㅅ" and retry once.
    s = _syll(query[-1])
    if s and s[2] in _JAMO_FINAL_TO_INITIAL:
        base = chr(0xAC00 + s[0] * 588 + s[1] * 28)
        alt = query[:-1] + base + _JAMO_FINAL_TO_INITIAL[s[2]]
        return len(alt) <= len(text) and all(_char_match(q, c, i == len(alt) - 1) for i, (q, c) in enumerate(zip(alt, text)))
    return False


def name_match(query, value):
    """Returns 0 exact, 1 prefix/초성, 2 partial, None no match. Derived values only;
    the stored name is never normalised or modified (13-3)."""
    q, v = norm(query), norm(value)
    if not q or not v: return None
    if q == v: return 0
    if _prefix_match(q, v): return 1
    if q in v: return 2
    return None


class StudioCatalog(WorkSearchMixin, StorageCatalogMixin, RecoveryCatalog):
    _final_layer = True

    def open(self, id):
        p = super().open(id)
        w = StudioProject(self, id, p.db, p.base)
        try:
            w._relmap_schema(); w._cover_schema(); w._sections_schema(); w._planning_schema(); w._records_schema(); w._templates_schema(); w._versions_schema(); w._charimages_schema(); w._charextras_schema(); w._speech_schema(); w._sceneimages_schema(); w._materialimages_schema(); w._materialfiles_schema(); w._charfields_schema(); w._charfilters_schema()
        except Exception:
            w.close(); raise
        return w

    def create(self, title, kind):
        return super().create(title, kind)

    @staticmethod
    def _records_extra(w):
        try: return w.records_summary()      # 12-13 (9)(13): 작품별·전체 통계용 숫자만
        except Exception: return None

    @staticmethod
    def _marks_extra(w):
        """2-5 자동 집계: 수정 표시·북마크·미회수 복선 수 (숫자만)."""
        try:
            import writeaid; m = writeaid.mark_counts(w)
            try: m['foreshadow_open'] = w.foreshadow_summary().get('미회수', 0)
            except Exception: m['foreshadow_open'] = None
            return m
        except Exception: return None

    def _listing_extra(self, w, info):
        """12-5 표시 항목: 표지·저자·소개·회차 수·인물 수·최근 수정. 실패해도 목록은 계속."""
        try:
            return {'cover': info['cover'] or 'auto:1', 'cover_set': bool(info['cover']), 'cover_png': w.cover_png() if info['cover'] == 'image' else None,
                    'author': info['author'], 'introduction': info['introduction'], 'target_episodes': info['target_episodes'],
                    'episodes': len(w.episodes()), 'characters': len(w.characters()), 'records': self._records_extra(w), 'marks': self._marks_extra(w)}
        except Exception:
            return {'cover': 'auto:1', 'cover_png': None}


class StudioProject(CharFiltersMixin, CharFieldsMixin, SectionPurgeMixin, CharLifeMixin, MaterialFilesMixin, MaterialImagesMixin, SceneImagesMixin, SpeechMixin, CharExtrasMixin, CharImagesMixin, VersionsMixin, TemplatesMixin, RecordsMixin, PlanningMixin, FindReplaceMixin, SectionsMixin, CoverMixin, RelMapMixin, ProtectedProject):
    # ---------- structure queries ----------
    def episodes(self):
        rows = self.db.execute("SELECT e.id,e.title,e.position,COALESCE(m.data,'{}') FROM episode e LEFT JOIN episode_meta m ON m.id=e.id WHERE COALESCE(m.deleted,0)=0 ORDER BY e.position").fetchall()
        return [{'id': i, 'title': t, 'position': p, 'meta': load(d)} for i, t, p, d in rows]

    def scenes(self, episode):
        rows = self.db.execute("SELECT s.id,s.heading,s.position,COALESCE(m.data,'{}') FROM scene s LEFT JOIN scene_meta m ON m.id=s.id WHERE s.episode_id=? AND COALESCE(m.deleted,0)=0 ORDER BY s.position", (episode,)).fetchall()
        return [{'id': i, 'heading': h, 'position': p, 'meta': load(d)} for i, h, p, d in rows]

    def scene_meta(self, scene):
        row = self.db.execute('SELECT data FROM scene_meta WHERE id=?', (scene,)).fetchone()
        return load(row[0]) if row else {}

    def rename_episode(self, episode, title):
        if not isinstance(title, str) or not title.strip(): raise ValueError('empty title')
        if self.db.execute('UPDATE episode SET title=? WHERE id=?', (title, episode)).rowcount != 1: raise ValueError('missing episode')

    def update_scene(self, scene, heading=None, meta=None):
        self._active_scene(scene)
        with self.edit():
            if heading is not None:
                if not isinstance(heading, str) or not heading.strip(): raise ValueError('empty heading')
                self.db.execute('UPDATE scene SET heading=? WHERE id=?', (heading, scene))
            if meta is not None:
                if not isinstance(meta, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in meta.items()): raise ValueError('invalid meta')
                old = self.scene_meta(scene); old.update(meta)
                self.set_meta('scene', scene, old)

    def characters(self, include_deleted=False):
        rows = self.db.execute('SELECT c.id,c.name,c.deleted FROM character c ORDER BY c.name,c.id').fetchall()
        out = []
        for cid, name, deleted in rows:
            if deleted and not include_deleted: continue
            p = self.profile(cid)
            out.append({'id': cid, 'name': name, 'role': p['A:역할'], 'display': p['A:표시명'], 'deleted': bool(deleted)})
        return out

    # ---------- canonical script sync ----------
    def sync_scene(self, scene, rows):
        """Make the stored blocks of `scene` equal `rows` (editor = view, DB = canonical).

        rows: list of dict(id|None, kind, body, speaker|None, label, dtype?). dtype(대사 유형)이
        없으면 기존 값을 그대로 둔다. Existing IDs are
        kept; rows without a usable ID get a new one. Blocks no longer present are removed
        from this scene only. Everything happens in one savepoint (all-or-nothing).
        Returns the list of IDs in order."""
        self._active_scene(scene)
        current = {i for i, in self.db.execute('SELECT id FROM block WHERE scene_id=?', (scene,))}
        seen, ids = set(), []
        for r in rows:
            if r.get('kind') not in KINDS or not isinstance(r.get('body'), str) or not isinstance(r.get('label', ''), str): raise ValueError('invalid row')
            sp = r.get('speaker')
            if r['kind'] != 'dialogue' and (sp or r.get('label')): raise ValueError('non-dialogue speaker')
            if 'dtype' in r and (not dialogue_types.valid(r['dtype']) or (r['dtype'] and r['kind'] != 'dialogue')): raise ValueError('invalid dialogue type')
            if sp is not None:
                checked_id(sp)
                if not self.db.execute('SELECT 1 FROM character WHERE id=?', (sp,)).fetchone(): raise ValueError('invalid speaker')
        with self.edit():
            self.db.execute('UPDATE block SET position=-position-1000000 WHERE scene_id=?', (scene,))
            for pos, r in enumerate(rows, 1):
                bid = r.get('id')
                base_kind = 'dialogue' if r['kind'] == 'dialogue' else 'action'
                if bid in current and bid not in seen:
                    self.db.execute('UPDATE block SET kind=?,speaker=?,body=?,position=? WHERE id=?', (base_kind, r.get('speaker'), r['body'], pos, bid))
                    self.db.execute('INSERT INTO block_extra(id,kind,label,style) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET kind=excluded.kind,label=excluded.label', (bid, r['kind'], r.get('label', ''), r.get('dtype', '')))
                    if 'dtype' in r: self.db.execute('UPDATE block_extra SET style=? WHERE id=?', (r['dtype'], bid))
                    elif r['kind'] != 'dialogue': self.db.execute("UPDATE block_extra SET style='' WHERE id=?", (bid,))      # 대사가 아니게 되면 유형도 비움
                else:
                    bid = uid()
                    self.db.execute('INSERT INTO block VALUES(?,?,?,?,?,?)', (bid, scene, base_kind, r.get('speaker'), r['body'], pos))
                    self.db.execute('INSERT INTO block_extra VALUES(?,?,?,?)', (bid, r['kind'], r.get('label', ''), r.get('dtype', '')))
                seen.add(bid); ids.append(bid)
            for gone in current - seen:
                self.db.execute('DELETE FROM block_extra WHERE id=?', (gone,))
                self.db.execute('DELETE FROM block WHERE id=?', (gone,))
        return ids

    # ---------- speaker candidates (04-1 ordering) ----------
    def speaker_candidates(self, query, scene=None, limit=20, include_archived=False):
        """Exact match first, then current scene → episode → recent speakers → favourites →
        name order. Uses registered names/display names/active aliases only."""
        if not norm(query): return []
        scene_sp, ep_sp, recent = set(), set(), []
        if scene:
            scene_sp = {s for s, in self.db.execute('SELECT DISTINCT speaker FROM block WHERE scene_id=? AND speaker IS NOT NULL', (scene,))}
            ep = self.db.execute('SELECT episode_id FROM scene WHERE id=?', (scene,)).fetchone()
            if ep:
                ep_sp = {s for s, in self.db.execute('SELECT DISTINCT b.speaker FROM block b JOIN scene s ON s.id=b.scene_id WHERE s.episode_id=? AND b.speaker IS NOT NULL', (ep[0],))}
        for s, in self.db.execute('SELECT speaker FROM block WHERE speaker IS NOT NULL ORDER BY rowid DESC LIMIT 200'):
            if s not in recent: recent.append(s)
        names = {}
        for cid, name in self.db.execute('SELECT id,name FROM character WHERE deleted=0'):
            names.setdefault(norm(name), []).append(cid)
        out = []
        for cid, name, fav, archived in self.db.execute('SELECT c.id,c.name,COALESCE(p.favorite,0),COALESCE(p.archived,0) FROM character c LEFT JOIN profiles p ON p.cid=c.id WHERE c.deleted=0'):
            if archived and not include_archived: continue      # 03-11: 보관함 인물은 자동완성 기본 제외(선택 포함)
            p = self.profile(cid)
            values = [name, p['A:표시명']] + [n for n, in self.db.execute('SELECT name FROM name_alias WHERE cid=? AND active=1', (cid,))]
            scores = [m for m in (name_match(query, v) for v in values if v) if m is not None]
            if not scores: continue
            best = min(scores)
            rank = (0 if best == 0 else 1,
                    0 if cid in scene_sp else 1,
                    0 if cid in ep_sp else 1,
                    recent.index(cid) if cid in recent else 10 ** 6,
                    0 if fav else 1,
                    best, name, cid)
            out.append((rank, {'id': cid, 'name': name, 'role': p['A:역할'], 'display': p['A:표시명'],
                               'homonym': len(names.get(norm(name), [])) > 1, 'note': p['A:한 줄 소개']}))
        out.sort(key=lambda x: x[0])
        return [o for _, o in out[:limit]]

    # ---------- trash (v1.43): list and restore; permanent delete is not offered ----------
    def trashed_sections(self):
        eps = self.db.execute("SELECT e.id,e.title FROM episode e JOIN episode_meta m ON m.id=e.id WHERE m.deleted=1 ORDER BY e.position").fetchall()
        scs = self.db.execute("SELECT s.id,s.heading,e.title FROM scene s JOIN scene_meta m ON m.id=s.id JOIN episode e ON e.id=s.episode_id WHERE m.deleted=1 ORDER BY e.position,s.position").fetchall()
        return [{'kind': 'episode', 'id': i, 'title': t, 'name': t} for i, t in eps] + [{'kind': 'scene', 'id': i, 'title': f'{h}  ({et})', 'name': h} for i, h, et in scs]

    def restore_section(self, kind, id):
        table = {'scene': 'scene_meta', 'episode': 'episode_meta'}[kind]
        if not self.db.execute(f'SELECT 1 FROM {table} WHERE id=? AND deleted=1', (id,)).fetchone(): raise ValueError('not in trash')
        self.trash_section(kind, id, confirmed=True, deleted=False)
