"""2-9 화면별 충돌 방지 · 동시 수정 경고 (v1.90).

같은 작품을 프로그램 창 두 개(또는 같은 폴더를 쓰는 두 프로그램)에서 동시에 열면 알린다.
* 작품을 여는 동안 작품 폴더의 '<작품ID>.open' 파일에 운영체제 잠금을 걸어 둔다. 내용은 비어 있고,
  작품 제목·원고·기기 정보는 쓰지 않는다. 프로그램이 비정상 종료돼도 운영체제가 잠금을 푼다.
* 잠금은 '알림용'이다. 실제 저장 보호는 기존 저장 잠금(write_guard)과 저장 직전 내용 비교(stale revision)가 맡는다.
* 통신 없음. 작가가 지정한 작품 폴더 안의 파일만 쓴다.
"""
import os, stat
from core import checked_id, same_root
from protection import BusyVault
from recovery import _lock_fd, _unlock_fd

STALE = 'stale revision'


class OpenMark:
    def __init__(self, catalog, id):
        self.root = catalog.root; self.id = checked_id(id); self.fd = None

    @property
    def path(self): return self.root / (self.id + '.open')

    def acquire(self):
        """잠금을 얻으면 True, 다른 곳에서 이미 열려 있으면 False. 폴더 문제(링크 등)는 예외."""
        if self.fd is not None: return True
        if not same_root(self.root): raise ValueError('linked root')
        p = self.path
        if p.is_symlink(): raise ValueError('linked open mark')
        flags = os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
        fd = os.open(p, flags, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1: raise ValueError('invalid open mark')
            _lock_fd(fd)
        except BusyVault:
            os.close(fd); return False
        except Exception:
            os.close(fd); raise
        self.fd = fd; return True

    def release(self):
        fd, self.fd = self.fd, None
        if fd is None: return
        try: _unlock_fd(fd)
        except OSError: pass
        finally: os.close(fd)


def is_stale(exc):
    """저장 직전 비교에서 '다른 곳이 먼저 저장함'으로 실패했는지."""
    return isinstance(exc, RuntimeError) and str(exc) == STALE


def save_conflict_copy(work, label='이 창에서 고친 내용'):
    """먼저 저장된 작품은 그대로 두고, 지금 화면(메모리)의 작품 내용을 새 ID '충돌 사본'으로 따로 저장한다.
    자동 병합하지 않는다. 반환: 새 작품 ID."""
    import syncplan
    work.db.commit()
    plain = work.db.serialize()
    new_id, _ = syncplan.receive(work.repo, work.id, plain, syncplan.sha(plain), conflict=True, peer_name=label)
    return new_id
