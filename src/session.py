"""Foreground close coordinator for synthetic prototype; no background work."""
from autosave import Autosave

class EditingSession:
    def __init__(self, autosave):
        if not isinstance(autosave, Autosave):
            raise TypeError('Autosave required')
        self.autosave = autosave
        self.closed = False
    def request_close(self, decision='cancel'):
        if decision not in ('save', 'discard', 'cancel'):
            raise ValueError('invalid decision')
        if self.closed:
            return True
        if self.autosave.dirty:
            if decision == 'cancel':
                return False
            if decision == 'save':
                self.autosave.flush()  # Failure leaves session open and dirty.
        self.autosave.work.close()
        self.closed = True
        return True
