"""11-추가 동기화 — 통신 없는 부분: 기준본(마지막 동기화 때 양쪽이 같았던 내용) 기록, 변경 판단, 수신 반영(백업 후 교체), 충돌 시 양쪽 보존.

이 모듈은 네트워크를 쓰지 않는다. 전송은 별도 승인 후 따로 만든다.
* 판단은 내용 검사값(복호화한 작품 내용의 SHA-256)과 기준본 검사값으로만 한다. 시각·기기 종류(데스크톱 우선)로 덮어쓰지 않는다.
* 기준본 기록(sync_base.json)은 상대 기기 ID → {작품 ID: 검사값}만 담는다(제목·원고 없음).
* 받은 작품은 임시로 복호화·구조 검사한 뒤에만 반영하고, 기존 작품은 먼저 백업한다.
* 양쪽 다 바뀌었으면(충돌) 받은 쪽을 새 ID '충돌 사본'으로 따로 저장하고 기존은 그대로 둔다. 기준본은 작가가 고를 때까지 바꾸지 않는다.
* 한쪽에서 사라진 작품(영구 삭제)은 전파하지 않고 '확인 필요'로만 알린다.
"""
import hashlib, json, re, sqlite3
from contextlib import closing
from core import checked_id, uid, encrypt, decrypt, atomic_write

BASE_FILE = 'sync_base.json'
ACTIONS = {
    'same': '같음', 'send': '보내기(이 PC에서만 바뀜)', 'receive': '받기(상대 PC에서만 바뀜)', 'conflict': '충돌(양쪽 모두 바뀜) — 양쪽 보존',
    'new_local': '보내기(이 PC에만 있음)', 'new_remote': '받기(상대 PC에만 있음)',
    'gone_remote': '확인 필요(상대 PC에서 사라짐 — 삭제를 전파하지 않음)', 'gone_local': '확인 필요(이 PC에서 사라짐 — 삭제를 전파하지 않음)',
}
_HEX = re.compile(r'[0-9a-f]{64}')


def sha(b): return hashlib.sha256(b).hexdigest()


def content_hash(catalog, id):
    """작품 내용 검사값(복호화한 내용 기준 — 저장할 때마다 바뀌는 암호화 결과와 무관)."""
    return sha(decrypt(catalog.path(id).read_bytes(), catalog.password))


def local_state(catalog):
    """{작품 ID: 내용 검사값} — 휴지통·보관 작품도 포함(삭제 상태도 작품 데이터로 함께 맞춘다)."""
    out = {}
    for p in sorted(catalog.root.iterdir()):
        if re.fullmatch(r'[0-9a-f]{32}\.vault', p.name) and p.is_file() and not p.is_symlink():
            try: out[p.stem] = content_hash(catalog, p.stem)
            except Exception: continue          # 열 수 없는 파일은 보내지 않는다
    return out


def _clean_map(m):
    if not isinstance(m, dict): return {}
    return {k: v for k, v in m.items() if isinstance(k, str) and re.fullmatch(r'[0-9a-f]{32}', k) and isinstance(v, str) and _HEX.fullmatch(v)}


def load_base(catalog, peer):
    checked_id(peer); p = catalog.root / BASE_FILE
    if not p.is_file() or p.is_symlink(): return {}
    try: data = json.loads(p.read_text(encoding='utf-8'))
    except Exception: return {}
    return _clean_map(data.get(peer)) if isinstance(data, dict) else {}


def save_base(catalog, peer, mapping):
    checked_id(peer); p = catalog.root / BASE_FILE; data = {}
    if p.is_file() and not p.is_symlink():
        try: data = json.loads(p.read_text(encoding='utf-8'))
        except Exception: data = {}
    data = {k: _clean_map(v) for k, v in (data if isinstance(data, dict) else {}).items() if re.fullmatch(r'[0-9a-f]{32}', str(k))}
    data[peer] = _clean_map(mapping)
    atomic_write(p, json.dumps(data, indent=1, sort_keys=True).encode('utf-8'))


def forget_peer(catalog, peer):
    """기기 인증 해제: 그 기기의 기준본 기록만 지운다(작품·원고는 어느 쪽에서도 지우지 않음)."""
    checked_id(peer); p = catalog.root / BASE_FILE
    if not p.is_file() or p.is_symlink(): return
    try: data = json.loads(p.read_text(encoding='utf-8'))
    except Exception: data = {}
    if isinstance(data, dict) and peer in data:
        del data[peer]; atomic_write(p, json.dumps(data, indent=1, sort_keys=True).encode('utf-8'))


def decide(local, remote, base):
    """[(작품 ID, 동작)] — 3자 비교. 내용이 같으면 무엇이 바뀌었든 'same'."""
    out = []
    for id in sorted(set(local) | set(remote)):
        l, r, b = local.get(id), remote.get(id), base.get(id)
        if l and r:
            if l == r: a = 'same'
            elif b == l: a = 'receive'
            elif b == r: a = 'send'
            else: a = 'conflict'
        elif l: a = 'gone_remote' if b else 'new_local'
        else: a = 'gone_local' if b else 'new_remote'
        out.append((id, a))
    return out


def next_base(local, remote, base, done):
    """동기화를 마친 뒤의 기준본. done: 실제로 끝난 {작품 ID: 동작}. 충돌·확인 필요·실패는 기준본을 바꾸지 않는다."""
    nb = dict(base)
    for id, a in done.items():
        if a == 'same': nb[id] = local[id]
        elif a in ('send', 'new_local'): nb[id] = local[id]
        elif a in ('receive', 'new_remote'): nb[id] = remote[id]
    for id in list(nb):
        if id not in local and id not in remote: del nb[id]
    return nb


def plain_of(catalog, id):
    """보낼 내용(복호화한 작품) — 암호화된 통신 안에서만 보낸다."""
    return decrypt(catalog.path(id).read_bytes(), catalog.password)


def receive(catalog, id, plain, expected_hash, *, conflict=False, peer_name='상대 PC'):
    """받은 작품 반영. plain은 상대 PC가 암호화 통신으로 보낸 작품 내용(받는 PC의 암호로 다시 암호화해 저장).
    검사값·복호화·구조 검사를 통과해야만 쓴다. 기존 작품은 먼저 백업. conflict=True면 새 ID 충돌 사본으로 따로 저장.
    반환: (결과 작품 ID, 설명)"""
    checked_id(id)
    if not isinstance(plain, (bytes, bytearray)): raise ValueError('bad data')
    plain = bytes(plain)
    if sha(plain) != expected_hash: raise ValueError('검사값 불일치')
    target = id
    if conflict:
        target = uid()
        with closing(sqlite3.connect(':memory:')) as db:
            db.deserialize(plain)
            t = db.execute('SELECT title FROM work').fetchone()[0]
            db.execute('UPDATE work SET id=?, title=?', (target, f'{t} (충돌 사본 · {peer_name})'[:300])); db.commit(); plain = db.serialize()
    enc = encrypt(plain, catalog.password)
    with closing(catalog._validate(target, enc)): pass
    with catalog.write_guard(target):
        p = catalog.path(target)
        if p.exists():
            if conflict: raise ValueError('충돌 사본 ID 중복')
            catalog._backup(target, p.read_bytes())
        atomic_write(p, enc)
    return target, ('충돌 사본으로 따로 저장 (기존 작품 그대로)' if conflict else '받음 (기존 작품은 먼저 백업)' if target == id else '받음')
