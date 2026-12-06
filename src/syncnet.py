"""11-추가 등록된 두 기기 직접 동기화 — 같은 공유기(사설 네트워크) 안, 수동, 기본 꺼짐.

보안 설계 (사용자 승인 범위: '같은 공유기 안 수동부터', 2026-12-04)
* 통신은 작가가 '연결 대기' 또는 '지금 동기화'를 누른 동안에만 연다. 동기화를 끄면 이 모듈은 아무 연결도 만들지 않는다.
* 상대 주소는 작가가 직접 입력한다(자동 탐색·방송 없음). 사설 주소(192.168.x, 10.x, 172.16~31.x)만 허용, 인터넷 주소 거부.
* 암호화: TLS 1.3 (파이썬 표준 ssl/OpenSSL). 기기마다 자체 인증서(ECDSA P-256)를 만들고, 등록 때 서로의 인증서를 고정(지문 저장).
  이후에는 등록된 인증서끼리만 서로 확인하고(양방향 인증), 미등록·해제 기기는 연결을 끊는다.
* 등록: 대기 PC가 6자리 등록 코드를 보여 주고, 다른 PC가 주소·코드를 입력한다. 그다음 두 화면에 뜨는 12자리 확인 숫자가
  같은지 작가가 눈으로 비교해 양쪽에서 '같음'을 눌러야 등록된다(중간자 방지). 코드는 5번 틀리면 대기를 끝낸다.
* 제3자 서버·중계·클라우드 없음. 원고는 TLS 안에서만 오가고, 받은 쪽은 검사값·구조 검사 후 자기 암호로 다시 저장한다(syncplan).
* 기기 신원(개인 키·등록 기기 목록)은 작품 폴더의 sync_device.vault에 폴더 암호로 암호화해 둔다. 개인 키는 평문으로 디스크에 쓰지 않는다.
* 기록은 남기지 않는다(원고 내용·제목을 통신 기록에 쓰지 않음).
"""
import hashlib, hmac, ipaddress, json, os, secrets, socket, ssl, struct, tempfile, threading
from datetime import datetime, timedelta, timezone
from core import encrypt, decrypt, atomic_write, checked_id, uid
import syncplan

PROTO = 1
DEFAULT_PORT = 47820
IDENT_FILE = 'sync_device.vault'
MAX_HEADER = 1 << 20                 # 1MB JSON
MAX_BLOB = 1 << 30                   # 작품 하나 1GB 이하
TIMEOUT = 30
WAIT_LIMIT = 600                     # 대기 최대 10분
CODE_TRIES = 5


class SyncError(Exception):
    pass


# ------------------------------------------------------------------ 주소
def check_address(host, allow_loopback=False):
    """같은 공유기 안(사설 주소)만. 이름(호스트명)은 받지 않는다(이름 조회 통신 방지)."""
    try: ip = ipaddress.ip_address(str(host).strip())
    except ValueError: raise SyncError('IP 주소 형식으로 입력해 주세요 (예: 192.168.0.12).')
    if ip.is_loopback and allow_loopback: return str(ip)
    if ip.is_loopback or ip.is_multicast or ip.is_unspecified or ip.is_link_local or not ip.is_private:
        raise SyncError('같은 공유기 안의 사설 주소(192.168.x.x, 10.x.x.x, 172.16~31.x.x)만 연결할 수 있습니다.')
    return str(ip)


def check_port(port):
    if not isinstance(port, int) or isinstance(port, bool) or not 1024 <= port <= 65535: raise SyncError('포트는 1024~65535 사이 숫자여야 합니다.')
    return port


# ------------------------------------------------------------------ 기기 신원
def _make_cert():
    from cryptography import x509
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'drama-studio-device')])
    now = datetime.now(timezone.utc); ski = x509.SubjectKeyIdentifier.from_public_key(key.public_key())
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=3650 * 3))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, content_commitment=False, key_encipherment=False, data_encipherment=False,
                                         key_agreement=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH, ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
            .add_extension(ski, critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(ski), critical=False)
            .sign(key, hashes.SHA256()))
    kp = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return kp, cert.public_bytes(serialization.Encoding.PEM).decode()


def fingerprint(cert_pem_or_der):
    der = ssl.PEM_cert_to_DER_cert(cert_pem_or_der) if isinstance(cert_pem_or_der, str) else bytes(cert_pem_or_der)
    return hashlib.sha256(der).hexdigest()


def load_identity(catalog, create=True):
    """{'device_id','key','cert','peers':{peer_id:{'fp','cert','label','host','port'}}} — 폴더 암호로 암호화된 파일."""
    p = catalog.root / IDENT_FILE
    if p.is_file() and not p.is_symlink():
        d = json.loads(decrypt(p.read_bytes(), catalog.password).decode('utf-8'))
        if isinstance(d, dict) and isinstance(d.get('peers'), dict): return d
        raise SyncError('기기 정보가 손상되었습니다.')
    if not create: return None
    k, c = _make_cert(); d = {'device_id': uid(), 'key': k, 'cert': c, 'peers': {}}
    save_identity(catalog, d); return d


def save_identity(catalog, ident):
    atomic_write(catalog.root / IDENT_FILE, encrypt(json.dumps(ident).encode('utf-8'), catalog.password))


def remove_peer(catalog, ident, peer_id):
    """노트북 분실 대비 인증 해제: 등록 목록·기준본에서 지운다. 상대 PC의 원고를 원격으로 지우지 않는다."""
    checked_id(peer_id); ident['peers'].pop(peer_id, None); save_identity(catalog, ident); syncplan.forget_peer(catalog, peer_id)


def sas(server_fp, client_fp, code=''):
    """두 화면에 같은 숫자가 뜨면 중간에 끼어든 기기가 없음 (12자리, 4자리씩)."""
    h = hashlib.sha256(('drama-studio-pair|' + server_fp + '|' + client_fp + '|' + code).encode()).digest()
    n = int.from_bytes(h[:8], 'big') % 10 ** 12
    s = f'{n:012d}'; return f'{s[:4]}-{s[4:8]}-{s[8:]}'


def _ctx(ident, server, peer_certs=None):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    if not server: ctx.check_hostname = False
    # 개인 키는 한 번 쓰는 무작위 암호로 다시 감싸 임시 파일에 두었다가 바로 지운다(평문 키를 디스크에 쓰지 않음).
    from cryptography.hazmat.primitives import serialization
    key = serialization.load_pem_private_key(ident['key'].encode(), None); pw = secrets.token_bytes(24)
    enc = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(pw))
    fd, kp = tempfile.mkstemp(suffix='.pem'); fd2, cp = tempfile.mkstemp(suffix='.pem')
    try:
        os.write(fd, enc); os.close(fd); os.write(fd2, ident['cert'].encode()); os.close(fd2)
        ctx.load_cert_chain(cp, kp, password=pw)
    finally:
        for f in (kp, cp):
            try: os.remove(f)
            except OSError: pass
    if peer_certs:
        ctx.load_verify_locations(cadata='\n'.join(peer_certs)); ctx.verify_mode = ssl.CERT_REQUIRED
    else:
        ctx.verify_mode = ssl.CERT_NONE        # 등록 단계: 확인 숫자 비교로 상대를 확인
    return ctx


# ------------------------------------------------------------------ 메시지 (머리 JSON + 선택 덩어리)
def send(sock, obj, blob=b''):
    h = json.dumps(obj).encode('utf-8')
    sock.sendall(struct.pack('>IQ', len(h), len(blob)) + h)
    view = memoryview(blob)
    for i in range(0, len(blob), 1 << 20): sock.sendall(view[i:i + (1 << 20)])


def _recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(1 << 20, n - len(buf)))
        if not chunk: raise SyncError('연결이 끊어졌습니다.')
        buf += chunk
    return bytes(buf)


def recv(sock):
    hl, bl = struct.unpack('>IQ', _recv_exact(sock, 12))
    if hl > MAX_HEADER or bl > MAX_BLOB: raise SyncError('받은 자료가 너무 큽니다.')
    obj = json.loads(_recv_exact(sock, hl).decode('utf-8'))
    if not isinstance(obj, dict): raise SyncError('잘못된 자료')
    return obj, (_recv_exact(sock, bl) if bl else b'')


# ------------------------------------------------------------------ 대기하는 PC (서버)
class Listener:
    """작가가 '연결 대기'를 누른 동안만 연다. mode 'pair'(등록) 또는 'sync'(등록된 기기의 동기화 요청 받기).
    confirm(sas) → bool: 등록 때 확인 숫자 비교 결과(화면에서 작가가 누름). on_event(text): 화면 안내용(원고 내용 없음)."""

    def __init__(self, catalog, ident, mode, port=DEFAULT_PORT, bind='0.0.0.0', confirm=None, on_event=None, allow_loopback=False, label=''):
        if mode not in ('pair', 'sync'): raise ValueError('mode')
        self.catalog, self.ident, self.mode, self.port = catalog, ident, mode, check_port(port)
        self.confirm = confirm or (lambda s: False); self.on_event = on_event or (lambda t: None); self.allow_loopback = allow_loopback
        self.code = f'{secrets.randbelow(10 ** 6):06d}' if mode == 'pair' else ''
        self.label = label[:40]; self.tries = 0; self.result = None; self.error = None
        self._stop = threading.Event(); self.sas = ''
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind((bind, self.port)); self.sock.listen(1); self.sock.settimeout(0.5)
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self): self.thread.start(); return self

    def stop(self):
        self._stop.set()
        try: self.sock.close()
        except OSError: pass

    def _run(self):
        import time
        end = time.monotonic() + WAIT_LIMIT
        try:
            while not self._stop.is_set() and time.monotonic() < end:
                try: conn, addr = self.sock.accept()
                except socket.timeout: continue
                except OSError: break
                try:
                    check_address(addr[0], self.allow_loopback)
                except SyncError:
                    conn.close(); self.on_event('사설 주소가 아닌 곳의 연결을 거부했습니다.'); continue
                conn.settimeout(TIMEOUT)
                try:
                    peers = [p['cert'] for p in self.ident['peers'].values()] if self.mode == 'sync' else None
                    if self.mode == 'sync' and not peers: conn.close(); continue
                    with _ctx(self.ident, True, peers).wrap_socket(conn, server_side=True) as tls:
                        done = self._pair(tls) if self.mode == 'pair' else self._serve(tls)
                    if done: break
                except (ssl.SSLError, SyncError, OSError, ValueError) as e:
                    self.on_event('연결을 거부했거나 끊어졌습니다.'); self.error = str(e)
                    if self.mode == 'pair' and self.tries >= CODE_TRIES: break
        finally:
            self.stop()

    def _pair(self, tls):
        tls.settimeout(WAIT_LIMIT); msg, _ = recv(tls)
        if msg.get('t') != 'pair' or msg.get('proto') != PROTO: raise SyncError('잘못된 요청')
        if not hmac.compare_digest(str(msg.get('code', '')), self.code):
            self.tries += 1; send(tls, {'t': 'no', 'why': 'code'}); raise SyncError('등록 코드 불일치')
        client_cert = msg.get('cert'); client_id = checked_id(msg.get('device_id'))
        if client_id == self.ident['device_id']: raise SyncError('같은 기기')
        cfp = fingerprint(client_cert); s = sas(fingerprint(self.ident['cert']), cfp, self.code); self.sas = s
        send(tls, {'t': 'pair_ok', 'device_id': self.ident['device_id'], 'label': self.label})
        ok = bool(self.confirm(s))
        reply, _ = recv(tls)
        if not ok or reply.get('t') != 'confirm' or not reply.get('ok'):
            send(tls, {'t': 'no', 'why': 'sas'}); raise SyncError('확인 숫자를 확인하지 않음')
        self.ident['peers'][client_id] = {'fp': cfp, 'cert': client_cert, 'label': str(msg.get('label', ''))[:40], 'host': '', 'port': 0}
        save_identity(self.catalog, self.ident); send(tls, {'t': 'paired'}); self.result = client_id
        self.on_event('기기를 등록했습니다.'); return True

    def _serve(self, tls):
        fp = fingerprint(tls.getpeercert(binary_form=True))
        peer = next((pid for pid, p in self.ident['peers'].items() if hmac.compare_digest(p['fp'], fp)), None)
        if not peer: raise SyncError('등록되지 않은 기기')
        hello, _ = recv(tls)
        if hello.get('t') != 'hello' or hello.get('proto') != PROTO or hello.get('device_id') != peer: raise SyncError('잘못된 요청')
        send(tls, {'t': 'hello', 'device_id': self.ident['device_id']}); self.on_event('등록된 기기가 동기화를 시작했습니다.')
        received = []
        while True:
            m, blob = recv(tls); t = m.get('t')
            if t == 'state': send(tls, {'t': 'state', 'works': syncplan.local_state(self.catalog), 'base': syncplan.load_base(self.catalog, peer)})
            elif t == 'get':
                id = checked_id(m.get('id')); send(tls, {'t': 'data', 'id': id, 'hash': syncplan.content_hash(self.catalog, id)}, syncplan.plain_of(self.catalog, id))
            elif t == 'put':
                id = checked_id(m.get('id'))
                try:
                    tid, why = syncplan.receive(self.catalog, id, blob, str(m.get('hash', '')), conflict=bool(m.get('copy')), peer_name=self.ident['peers'][peer]['label'] or '상대 PC')
                    received.append(tid); send(tls, {'t': 'ok', 'id': tid})
                except Exception: send(tls, {'t': 'fail', 'id': id})
            elif t == 'base':
                syncplan.save_base(self.catalog, peer, m.get('base') or {}); send(tls, {'t': 'ok'})
            elif t == 'bye':
                self.result = received; self.on_event(f'동기화를 마쳤습니다 (받은 작품 {len(received)}개).'); return True
            else: raise SyncError('잘못된 요청')


# ------------------------------------------------------------------ 연결하는 PC (클라이언트)
def _connect(ident, host, port, peer_cert=None, allow_loopback=False):
    host = check_address(host, allow_loopback); port = check_port(port)
    raw = socket.create_connection((host, port), timeout=TIMEOUT)
    try: return _ctx(ident, False, [peer_cert] if peer_cert else None).wrap_socket(raw)
    except Exception: raw.close(); raise


def pair(catalog, ident, host, port, code, confirm, label='', allow_loopback=False):
    """등록 요청. confirm(sas) → bool (작가가 두 화면 숫자를 비교). 성공하면 상대 기기 ID."""
    if not (isinstance(code, str) and code.isdigit() and len(code) == 6): raise SyncError('등록 코드는 6자리 숫자입니다.')
    with _connect(ident, host, port, None, allow_loopback) as tls:
        tls.settimeout(WAIT_LIMIT)
        server_cert = ssl.DER_cert_to_PEM_cert(tls.getpeercert(binary_form=True))
        send(tls, {'t': 'pair', 'proto': PROTO, 'code': code, 'cert': ident['cert'], 'device_id': ident['device_id'], 'label': label[:40]})
        m, _ = recv(tls)
        if m.get('t') != 'pair_ok': raise SyncError('등록 코드가 맞지 않습니다.')
        plabel = str(m.get('label', '') or '')[:40]; peer = checked_id(m.get('device_id')); s = sas(fingerprint(server_cert), fingerprint(ident['cert']), code)
        ok = bool(confirm(s)); send(tls, {'t': 'confirm', 'ok': ok})
        if not ok: raise SyncError('확인 숫자가 다르다고 하셔서 등록하지 않았습니다.')
        m, _ = recv(tls)
        if m.get('t') != 'paired': raise SyncError('상대 PC에서 확인 숫자를 확인하지 않았습니다.')
        ident['peers'][peer] = {'fp': fingerprint(server_cert), 'cert': server_cert, 'label': plabel, 'host': host, 'port': port}
        save_identity(catalog, ident); return peer


class Session:
    """등록된 기기와의 수동 동기화 한 번. plan()으로 미리 보고, run(choices)로 실행.
    choices: {작품 ID: 'skip'|'mine'|'theirs'|'both'} — 충돌·확인 필요 항목만. 기본은 아무것도 하지 않음(skip)."""

    def __init__(self, catalog, ident, peer_id, allow_loopback=False):
        p = ident['peers'].get(peer_id)
        if not p: raise SyncError('등록되지 않은 기기입니다.')
        self.catalog, self.ident, self.peer, self.p = catalog, ident, peer_id, p
        self.tls = _connect(ident, p['host'], p['port'], p['cert'], allow_loopback)
        if not hmac.compare_digest(fingerprint(self.tls.getpeercert(binary_form=True)), p['fp']): self.close(); raise SyncError('기기 인증서가 등록 때와 다릅니다.')
        send(self.tls, {'t': 'hello', 'proto': PROTO, 'device_id': ident['device_id']})
        m, _ = recv(self.tls)
        if m.get('t') != 'hello' or m.get('device_id') != peer_id: self.close(); raise SyncError('상대 기기 확인 실패')

    def plan(self):
        send(self.tls, {'t': 'state'}); m, _ = recv(self.tls)
        self.local = syncplan.local_state(self.catalog); self.remote = syncplan._clean_map(m.get('works'))
        self.base = syncplan.load_base(self.catalog, self.peer)
        return syncplan.decide(self.local, self.remote, self.base)

    def _get(self, id):
        send(self.tls, {'t': 'get', 'id': id}); m, blob = recv(self.tls)
        if m.get('t') != 'data' or m.get('id') != id: raise SyncError('받기 실패')
        return blob, m.get('hash', '')

    def _put(self, id, copy=False):
        send(self.tls, {'t': 'put', 'id': id, 'hash': syncplan.content_hash(self.catalog, id), 'copy': copy}, syncplan.plain_of(self.catalog, id))
        m, _ = recv(self.tls)
        if m.get('t') != 'ok': raise SyncError('상대 PC가 받지 못했습니다')

    def run(self, choices=None):
        """반환: [(작품 ID, 동작, 결과 설명)]. 하나가 실패해도 나머지와 정상본은 그대로."""
        choices = choices or {}; out = []; done = {}
        for id, a in syncplan.decide(self.local, self.remote, self.base):
            c = choices.get(id, 'skip')
            try:
                if a == 'same': done[id] = a; continue
                if a in ('send', 'new_local') or (a in ('conflict', 'gone_remote') and c == 'mine'):
                    self._put(id); out.append((id, a, '보냄' if a == 'new_local' else '보냄 (상대 PC는 먼저 백업)')); done[id] = 'send'
                elif a in ('receive', 'new_remote') or (a in ('conflict', 'gone_local') and c == 'theirs'):
                    blob, h = self._get(id); syncplan.receive(self.catalog, id, blob, h); out.append((id, a, '받음' if a == 'new_remote' else '받음 (이 PC는 먼저 백업)')); done[id] = 'receive'
                elif a == 'conflict' and c == 'both':
                    blob, h = self._get(id); tid, _ = syncplan.receive(self.catalog, id, blob, h, conflict=True, peer_name=self.p['label'] or '상대 PC')
                    out.append((id, a, f'상대 내용을 충돌 사본으로 따로 받음 ({tid[:6]})'))
                else:
                    out.append((id, a, '건너뜀 (작가 선택 필요)' if a in ('conflict', 'gone_remote', 'gone_local') else '건너뜀'))
            except Exception:
                out.append((id, a, '실패 (정상본 유지)'))
        nl = syncplan.local_state(self.catalog)
        fixed = {}
        for id, a in done.items():
            if a in ('send', 'same') and id in nl: fixed[id] = 'same'
            elif a == 'receive' and id in nl: fixed[id] = 'same'
        base = dict(self.base); base.update({id: nl[id] for id in fixed})
        base = {k: v for k, v in base.items() if k in nl or k in self.remote}
        syncplan.save_base(self.catalog, self.peer, base)
        send(self.tls, {'t': 'base', 'base': base}); recv(self.tls)
        return out

    def close(self):
        try: send(self.tls, {'t': 'bye'})
        except Exception: pass
        try: self.tls.close()
        except Exception: pass


def lan_addresses():
    """이 PC의 사설 IPv4 주소 목록(화면 안내용). 호스트 이름 조회와, 패킷을 보내지 않는 UDP connect로 주소만 읽는다."""
    out = []
    try: cands = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: cands = []
    try:
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try: u.connect(('192.168.255.255', 9)); cands.append(u.getsockname()[0])      # UDP connect는 아무것도 보내지 않는다
        finally: u.close()
    except OSError: pass
    for a in cands:
        try: ip = ipaddress.ip_address(a)
        except ValueError: continue
        if ip.is_private and not ip.is_loopback and not ip.is_link_local and str(ip) not in out: out.append(str(ip))
    return out
