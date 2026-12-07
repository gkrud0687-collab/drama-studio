"""이 PC에서 데이터 폴더 비밀번호 기억(선택, 기본 꺼짐).
Windows 로그인 계정에 묶인 DPAPI(CryptProtectData)로 비밀번호를 암호화해 기기 설정 폴더의 별도 파일에 둔다.
같은 Windows 계정·같은 PC에서만 풀린다. 네트워크 사용 없음. 폴더 경로를 추가 보호값(entropy)으로 써서 다른 폴더에는 쓰이지 않는다.
Windows 가 아니면 사용할 수 없다(available() == False)."""
import sys, os
from pathlib import Path
import device_settings

FILE = 'pw_remember.bin'


def available():
    return sys.platform == 'win32'


def _path():
    return device_settings.settings_dir() / FILE


def _blob_in(data):
    import ctypes
    from ctypes import wintypes
    class BLOB(ctypes.Structure): _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(data, len(data))
    return BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf, BLOB


def _crypt(data, entropy, protect):
    import ctypes
    from ctypes import wintypes
    bi, keep1, BLOB = _blob_in(data); be, keep2, _ = _blob_in(entropy); bo = BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    ok = f(ctypes.byref(bi), None, ctypes.byref(be), None, None, 0x1, ctypes.byref(bo))   # CRYPTPROTECT_UI_FORBIDDEN
    if not ok: raise OSError('DPAPI failed')
    try: return ctypes.string_at(bo.pbData, bo.cbData)
    finally: ctypes.windll.kernel32.LocalFree(bo.pbData)


def _entropy(folder):
    return ('drama-studio|' + str(Path(folder).resolve()).casefold()).encode('utf-8')


def exists():
    return _path().is_file()


def save(folder, password):
    """성공하면 True. 실패하면 파일을 남기지 않는다."""
    if not available(): return False
    try:
        blob = _crypt(password.encode('utf-8'), _entropy(folder), True)
        p = _path(); p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp'); tmp.write_bytes(blob); os.replace(tmp, p); return True
    except Exception:
        forget(); return False


def load(folder):
    """기억한 비밀번호(글자) 또는 None. 이 PC·계정·폴더가 아니면 None."""
    if not available() or not exists(): return None
    try: return _crypt(_path().read_bytes(), _entropy(folder), False).decode('utf-8')
    except Exception: return None


def forget():
    try: _path().unlink()
    except OSError: pass
