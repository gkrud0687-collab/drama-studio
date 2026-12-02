"""Synthetic-only prototype: cooperative repository lock and safe section operations.
Not a sandbox or production security boundary. No network calls.
"""
import os
from contextlib import contextmanager
from writing import WritingCatalog, WritingProject
from works import LOCK
from core import checked_id, same_root

class BusyVault(RuntimeError):
    pass

class ProtectedCatalog(WritingCatalog):
    @contextmanager
    def write_guard(self, id):
        checked_id(id)
        with LOCK:
            if not same_root(self.root):
                raise ValueError('linked root')
            lock=self.root/(id+'.write-lock')
            try:
                fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            except FileExistsError:
                raise BusyVault('write lock exists; do not remove while another process is active') from None
            try:
                yield
            finally:
                os.close(fd)
                lock.unlink()
    def open(self,id):
        old=super().open(id)
        return ProtectedProject(self,id,old.db,old.base)
    def restore_snapshot(self,id,name):
        with self.write_guard(id): return super().restore_snapshot(id,name)
    def restore(self,id):
        with self.write_guard(id): return super().restore(id)

class ProtectedProject(WritingProject):
    def save(self):
        with self.repo.write_guard(self.id): return super().save()
    def _active_episode(self,id):
        if not self.db.execute('SELECT 1 FROM episode e LEFT JOIN episode_meta m ON e.id=m.id WHERE e.id=? AND COALESCE(m.deleted,0)=0',(id,)).fetchone():
            raise ValueError('inactive episode')
    def _active_scene(self,id):
        if not any(s==id for s,_ in self.active_scenes()): raise ValueError('inactive scene')
    def move_scene(self,scene,episode,*,confirmed=False):
        self._active_scene(scene); self._active_episode(episode)
        return super().move_scene(scene,episode,confirmed=confirmed)
    def duplicate_scene(self,scene,episode):
        self._active_scene(scene); self._active_episode(episode)
        return super().duplicate_scene(scene,episode)
    def update_body(self,id,body):
        row=self.db.execute('SELECT scene_id FROM block WHERE id=?',(id,)).fetchone()
        if not row: raise ValueError('missing block')
        self._active_scene(row[0]); return super().update_body(id,body)
