"""Cooperative crash-releasing OS write lock (synthetic-data prototype; not an OS sandbox).

v1.42: adds the Windows implementation (msvcrt byte-range lock) that v1.41 left as a
fail-closed stub (defect D4). The Windows branch is written against the documented
msvcrt API but has NOT been executed on Windows yet; see tools/windows_selftest.py.
"""
import os, stat
from contextlib import contextmanager
from protection import ProtectedCatalog, BusyVault
from core import checked_id, _hold, _release, same_root
from works import LOCK


def _lock_fd(fd):
    if os.name == 'posix':
        import fcntl
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise BusyVault('active writer') from None
    elif os.name == 'nt':
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            # Locks one byte at offset 0. Windows releases byte-range locks when the
            # handle is closed or the process ends, so a crash does not leave a stale lock.
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            raise BusyVault('active writer') from None
    else:
        raise RuntimeError('platform lock not implemented')


def _unlock_fd(fd):
    if os.name == 'posix':
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)
    elif os.name == 'nt':
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)


class RecoveryCatalog(ProtectedCatalog):
    @contextmanager
    def write_guard(self, id):
        checked_id(id)
        with LOCK:
            if not same_root(self.root): raise ValueError('linked root')
            legacy = self.root / (id + '.write-lock')
            if legacy.exists() or legacy.is_symlink(): raise BusyVault('legacy lock requires separate review')
            path = self.root / (id + '.guard')
            if path.is_symlink(): raise ValueError('linked guard')
            flags = os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
            fd = os.open(path, flags, 0o600)
            acquired = False
            try:
                st = os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1: raise ValueError('invalid guard')
                _lock_fd(fd)
                acquired = True
                if legacy.exists() or legacy.is_symlink(): raise BusyVault('legacy lock requires review')
                _hold(self.root, id)
                try:
                    yield
                finally:
                    _release(self.root, id)
            finally:
                try:
                    if acquired: _unlock_fd(fd)
                finally:
                    os.close(fd)
