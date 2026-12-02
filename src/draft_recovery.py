"""Encrypted editor-buffer checkpoints; synthetic test only, no automatic restore."""
import hashlib
import json
from core import checked_id, encrypt, decrypt, atomic_write, same_root
from recovery import RecoveryCatalog

class DraftRecovery:
    def __init__(self, work):
        if not isinstance(work.repo, RecoveryCatalog):
            raise TypeError('recovery catalog required')
        self.work = work
        self._last_write = None

    def _path(self):
        repo = self.work.repo
        checked_id(self.work.id)
        p = repo.root / (self.work.id + '.draft')
        if not same_root(repo.root) or p.is_symlink() or p.resolve().parent != repo.root:
            raise ValueError('invalid draft path')
        return p

    def _revision(self):
        return hashlib.sha256(self.work.base).hexdigest()

    def checkpoint(self, scene, kind, body, speaker=None, label='', block=None):
        checked_id(scene)
        if speaker is not None: checked_id(speaker)
        if block is not None: checked_id(block)
        if kind not in ('action','dialogue','parenthetical','transition','other') or not isinstance(body,str) or not isinstance(label,str):
            raise ValueError('invalid buffer')
        if not any(s == scene for s,_ in self.work.active_scenes()):
            raise ValueError('inactive scene')
        if block is not None and not any(b[0] == block for b in self.work.blocks(scene)):
            raise ValueError('unknown block')
        payload = dict(version=1, work=self.work.id, base=self._revision(), scene=scene, kind=kind, body=body, speaker=speaker, label=label, block=block)
        repo = self.work.repo
        with repo.write_guard(self.work.id):
            if repo.path(self.work.id).read_bytes() != self.work.base:
                raise RuntimeError('stale revision; draft not overwritten')
            p = self._path()
            # Never silently replace a draft from a different revision.
            if p.exists():
                old = self._decode(p)
                if old['base'] != payload['base'] or hashlib.sha256(p.read_bytes()).digest() != self._last_write:
                    raise RuntimeError('older draft requires explicit review')
            raw = encrypt(json.dumps(payload,ensure_ascii=False).encode('utf-8'),repo.password)
            atomic_write(p, raw)
            self._last_write = hashlib.sha256(raw).digest()

    # v1.47: 씬 전체 편집 버퍼 복구본 (version 2). 저장 전 3초 사이·저장 실패 중 비정상 종료 대비.
    KINDS = ('action', 'dialogue', 'parenthetical', 'transition', 'other')

    def _check_rows(self, rows):
        if not isinstance(rows, list) or len(rows) > 20000: raise ValueError('invalid rows')
        out = []
        for r in rows:
            if not isinstance(r, dict) or r.get('kind') not in self.KINDS or not isinstance(r.get('body'), str) or not isinstance(r.get('label', ''), str):
                raise ValueError('invalid row')
            for k in ('id', 'speaker'):
                if r.get(k) is not None: checked_id(r[k])
            out.append({'id': r.get('id'), 'kind': r['kind'], 'body': r['body'], 'speaker': r.get('speaker'), 'label': r.get('label', '')})
        return out

    def checkpoint_scene(self, scene, rows, heading=''):
        checked_id(scene); rows = self._check_rows(rows)
        if not any(s == scene for s, _ in self.work.active_scenes()): raise ValueError('inactive scene')
        payload = dict(version=2, work=self.work.id, base=self._revision(), scene=scene, heading=str(heading), rows=rows)
        repo = self.work.repo
        with repo.write_guard(self.work.id):
            if repo.path(self.work.id).read_bytes() != self.work.base: raise RuntimeError('stale revision; draft not overwritten')
            p = self._path()
            if p.exists() and hashlib.sha256(p.read_bytes()).digest() != self._last_write:
                raise RuntimeError('older draft requires explicit review')   # 다른 세션·이전 비정상 종료본은 덮어쓰지 않음
            raw = encrypt(json.dumps(payload, ensure_ascii=False).encode('utf-8'), repo.password)
            atomic_write(p, raw); self._last_write = hashlib.sha256(raw).digest()

    def clear_own(self):
        """정상 저장 직후: 이 세션이 쓴 복구본만 지운다. 다른 복구본은 건드리지 않는다."""
        if self._last_write is None: return False
        with self.work.repo.write_guard(self.work.id):
            p = self._path()
            if p.exists() and hashlib.sha256(p.read_bytes()).digest() == self._last_write: p.unlink()
            self._last_write = None; return True

    def _decode(self,p):
        obj = json.loads(decrypt(p.read_bytes(),self.work.repo.password))
        if not isinstance(obj,dict) or obj.get('version') not in (1, 2) or obj.get('work') != self.work.id:
            raise ValueError('invalid draft')
        if not isinstance(obj.get('base'),str): raise ValueError('invalid draft data')
        if obj['version'] == 1 and not isinstance(obj.get('body'),str): raise ValueError('invalid draft data')
        if obj['version'] == 2: obj['rows'] = self._check_rows(obj.get('rows'))
        return obj

    def inspect(self):
        """Return buffer for explicit user review; never modify the original."""
        with self.work.repo.write_guard(self.work.id):
            p = self._path()
            if not p.exists(): return None
            obj = self._decode(p)
            current = hashlib.sha256(self.work.repo.path(self.work.id).read_bytes()).hexdigest()
            return {'buffer':obj,'same_revision':obj['base']==current}

    # v1.42 (D2): after an abnormal exit the old draft blocked all new checkpoints forever.
    # The user now reviews it (inspect) and explicitly chooses to discard it. The original
    # manuscript is never modified by this call; only the separate draft file is removed.
    def discard(self, *, confirmed=False):
        if not confirmed:
            raise ValueError('confirmation required')
        with self.work.repo.write_guard(self.work.id):
            p = self._path()
            if not p.exists():
                return False
            self._decode(p)  # refuse to delete a file that is not our encrypted draft
            p.unlink()
            self._last_write = None
            return True
