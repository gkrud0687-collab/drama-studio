"""Disposable synthetic-only editor. No real project import or network."""
import tempfile
from recovery import RecoveryCatalog
from autosave import Autosave
from session import EditingSession

class Demo:
    def __init__(self, clock=None):
        self.tmp = tempfile.TemporaryDirectory(prefix='drama-synthetic-')
        try:
            self.repo = RecoveryCatalog(self.tmp.name, 'synthetic-demo-only')
            self.id = self.repo.create('가상 작품', '숏드라마')
            self.work = self.repo.open(self.id)
            self.episode = self.work.add_episode('가상 1화')
            self.scene = self.work.add_scene(self.episode, 'S#1. 가상 작업실 / 내부 / 밤')
            self.work.add_character('가상인물 가')
            self.work.add_character('가상인물 나')
            self.work.save()
            self.autosave = Autosave(self.work, **({'clock':clock} if clock is not None else {}))
            self.session = EditingSession(self.autosave)
        except BaseException:
            if hasattr(self,'work'): self.work.close()
            self.tmp.cleanup()
            raise
    def candidates(self, prefix): return self.work.speakers(prefix)
    def append(self, kind, body, speaker=None, label=''):
        if self.session.closed: raise RuntimeError('closed')
        id = self.work.append(self.scene,kind,body,speaker=speaker,label=label)
        self.autosave.changed()
        return id
    def edit(self, id, body):
        if self.session.closed: raise RuntimeError('closed')
        self.work.update_body(id,body)
        self.autosave.changed()
    def close(self, decision='cancel'):
        if self.session.request_close(decision):
            self.tmp.cleanup()
            return True
        return False
