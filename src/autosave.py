"""Foreground, same-thread autosave controller; synthetic prototype only."""
import time
from recovery import RecoveryCatalog

class Autosave:
    def __init__(self, work, clock=time.monotonic):
        if not isinstance(work.repo, RecoveryCatalog):
            raise ValueError('recovery lock required')
        self.work=work; self.clock=clock; self.deadline=None; self.failed=False
    def changed(self):
        self.deadline=self.clock()+3
        self.failed=False
    @property
    def dirty(self): return self.deadline is not None
    def flush(self):
        if not self.dirty: return False
        try: self.work.save()
        except Exception:
            self.failed=True
            raise
        self.deadline=None; self.failed=False
        return True
    def tick(self):
        if self.failed or not self.dirty or self.clock()<self.deadline: return False
        return self.flush()
