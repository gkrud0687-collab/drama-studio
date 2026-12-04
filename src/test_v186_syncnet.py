"""v1.86 같은 공유기 안 수동 동기화(11-추가): 등록 코드·확인 숫자, TLS 1.3 인증서 고정, 미등록·해제 기기 차단, 사설 주소만,
보내기·받기·충돌 선택(양쪽 보존), 기기 정보 암호화. 같은 PC 안 두 폴더(가상 두 기기)와 127.0.0.1로만 시험. 가상 데이터만."""
import json, socket, ssl, tempfile, threading, unittest
from pathlib import Path
from app_store import StudioCatalog, FolderPassword
import syncnet, syncplan

def port():
    for _ in range(50):                                     # 비어 있는 1024 이상 포트
        s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close()
        if p >= 1024: return p
    raise RuntimeError('no port')


def cat(pw):
    d = tempfile.mkdtemp(); FolderPassword.initialise(d, pw); return StudioCatalog(d, pw)


def edit(c, id, text):
    w = c.open(id)
    try:
        e = w.episodes()[0]['id'] if w.episodes() else w.add_episode('1회')
        s = w.scenes(e)[0]['id'] if w.scenes(e) else w.add_scene(e, 'S#1')
        w.sync_scene(s, [{'kind': 'action', 'body': text}]); w.save()
    finally: w.close()


def body(c, id):
    w = c.open(id)
    try: return [b[4] for b in w.blocks(w.scenes(w.episodes()[0]['id'])[0]['id'])]
    finally: w.close()


def listen(c, mode, confirm=None, label='데스크톱'):
    p = port(); L = syncnet.Listener(c, syncnet.load_identity(c), mode, port=p, bind='127.0.0.1', confirm=confirm or (lambda s: True), allow_loopback=True, label=label).start()
    return L, p


class Rules(unittest.TestCase):
    def test_addresses(self):
        for ok in ('192.168.0.12', '10.1.2.3', '172.20.0.5'): self.assertEqual(syncnet.check_address(ok), ok)
        for bad in ('8.8.8.8', '1.1.1.1', 'example.com', '127.0.0.1', '0.0.0.0', '169.254.1.1', '224.0.0.1', ''):
            with self.assertRaises(syncnet.SyncError): syncnet.check_address(bad)
        self.assertEqual(syncnet.check_address('127.0.0.1', allow_loopback=True), '127.0.0.1')
        for bad in (80, 70000, True, '47820'):
            with self.assertRaises(syncnet.SyncError): syncnet.check_port(bad)

    def test_sas_and_identity_encrypted(self):
        self.assertRegex(syncnet.sas('a' * 64, 'b' * 64, '123456'), r'^\d{4}-\d{4}-\d{4}$')
        self.assertNotEqual(syncnet.sas('a' * 64, 'b' * 64), syncnet.sas('a' * 64, 'c' * 64))
        c = cat('pw-synthetic'); i = syncnet.load_identity(c)
        raw = (c.root / syncnet.IDENT_FILE).read_bytes()
        self.assertNotIn(b'PRIVATE KEY', raw); self.assertNotIn(b'CERTIFICATE', raw); self.assertNotIn(i['device_id'].encode(), raw)
        self.assertEqual(syncnet.load_identity(c)['device_id'], i['device_id'])
        self.assertEqual([r['id'] for r in c.listing()[0]], [])                              # 작품 목록에 섞이지 않음

    def test_off_means_no_socket(self):
        src = Path(syncnet.__file__).read_text(encoding='utf-8')
        self.assertNotIn('urllib', src); self.assertNotIn('http', src.replace('https', ''))
        self.assertNotIn('getaddrinfo', src); self.assertNotIn('gethostbyname', src); self.assertNotIn('SOCK_DGRAM', src)   # 이름 조회·방송 없음
        import subprocess, sys, os
        code = "import app_main, sys; print('syncnet' in sys.modules)"             # 앱을 불러와도 동기화 통신 모듈은 불러오지 않는다
        out = subprocess.run([sys.executable, '-c', code], cwd=os.path.dirname(syncnet.__file__), capture_output=True, text=True, timeout=120,
                             env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
        self.assertEqual(out.stdout.strip().splitlines()[-1], 'False')


class Pairing(unittest.TestCase):
    def setUp(self):
        self.a = cat('pw-synthetic-a'); self.b = cat('pw-synthetic-b')

    def test_pair_ok_then_sync(self):
        seen = {}
        L, p = listen(self.a, 'pair', confirm=lambda s: seen.setdefault('a', s) is not None)
        ib = syncnet.load_identity(self.b)
        peer = syncnet.pair(self.b, ib, '127.0.0.1', p, L.code, lambda s: seen.setdefault('b', s) is not None, label='노트북', allow_loopback=True)
        L.thread.join(5)
        ia = syncnet.load_identity(self.a)
        self.assertEqual(seen['a'], seen['b']); self.assertEqual(peer, ia['device_id']); self.assertEqual(L.result, ib['device_id'])
        self.assertEqual((ia['peers'][ib['device_id']]['label'], ib['peers'][peer]['label']), ('노트북', '데스크톱'))
        # 작품 만들기 → 노트북이 받기
        w1 = self.a.create('가상 데스크톱 작품', '웹드라마'); edit(self.a, w1, '가상 처음')
        w2 = self.b.create('가상 노트북 작품', '웹드라마')
        L, p2 = listen(self.a, 'sync'); ib['peers'][peer]['port'] = p2
        S = syncnet.Session(self.b, ib, peer, allow_loopback=True)
        self.assertEqual(dict(S.plan()), {w1: 'new_remote', w2: 'new_local'})
        res = S.run(); S.close(); L.thread.join(5)
        self.assertEqual({r[0]: r[2] for r in res}, {w1: '받음', w2: '보냄'})
        self.assertEqual(syncplan.local_state(self.a), syncplan.local_state(self.b))
        self.assertEqual(syncplan.load_base(self.a, ib['device_id']), syncplan.load_base(self.b, peer))
        # 노트북에서 고침 → 다음 동기화에 '보내기', 데스크톱은 먼저 백업
        edit(self.b, w1, '가상 노트북 수정'); n = len(self.a.backups(w1))
        L, p3 = listen(self.a, 'sync'); ib['peers'][peer]['port'] = p3
        S = syncnet.Session(self.b, ib, peer, allow_loopback=True); self.assertEqual(dict(S.plan())[w1], 'send'); S.run(); S.close(); L.thread.join(5)
        self.assertEqual(body(self.a, w1), ['가상 노트북 수정']); self.assertEqual(len(self.a.backups(w1)), n + 1)
        # 양쪽 수정 → 충돌: 기본은 건너뜀, 'both'는 충돌 사본, 'mine'은 상대가 백업 후 교체
        edit(self.a, w1, '가상 데스크톱 쪽'); edit(self.b, w1, '가상 노트북 쪽')
        L, p4 = listen(self.a, 'sync'); ib['peers'][peer]['port'] = p4
        S = syncnet.Session(self.b, ib, peer, allow_loopback=True); self.assertEqual(dict(S.plan())[w1], 'conflict')
        res = dict((r[0], r[2]) for r in S.run()); S.close(); L.thread.join(5)
        self.assertIn('작가 선택', res[w1]); self.assertEqual((body(self.a, w1), body(self.b, w1)), (['가상 데스크톱 쪽'], ['가상 노트북 쪽']))
        L, p5 = listen(self.a, 'sync'); ib['peers'][peer]['port'] = p5
        S = syncnet.Session(self.b, ib, peer, allow_loopback=True); S.plan(); res = dict((r[0], r[2]) for r in S.run({w1: 'both'})); S.close(); L.thread.join(5)
        self.assertIn('충돌 사본', res[w1]); self.assertEqual(len(self.b.listing()[0]), 3); self.assertEqual(body(self.b, w1), ['가상 노트북 쪽'])
        L, p6 = listen(self.a, 'sync'); ib['peers'][peer]['port'] = p6
        S = syncnet.Session(self.b, ib, peer, allow_loopback=True); d = dict(S.plan()); self.assertEqual(d[w1], 'conflict')
        S.run({w1: 'mine'}); S.close(); L.thread.join(5)
        self.assertEqual(body(self.a, w1), ['가상 노트북 쪽'])
        self.assertEqual(syncplan.content_hash(self.a, w1), syncplan.content_hash(self.b, w1))
        # 기준본 파일에 원고·제목 없음
        self.assertNotIn('가상', (self.a.root / syncplan.BASE_FILE).read_text(encoding='utf-8'))
        # 인증 해제 → 연결 차단, 원고는 그대로
        syncnet.remove_peer(self.a, syncnet.load_identity(self.a), ib['device_id'])
        L, p7 = listen(self.a, 'sync'); ib['peers'][peer]['port'] = p7
        with self.assertRaises(Exception): S = syncnet.Session(self.b, ib, peer, allow_loopback=True); S.plan()
        L.stop(); self.assertTrue(self.a.path(w1).exists()); self.assertTrue(self.b.path(w1).exists())

    def test_wrong_code_and_sas_mismatch(self):
        L, p = listen(self.a, 'pair'); ib = syncnet.load_identity(self.b)
        wrong = '000000' if L.code != '000000' else '111111'
        with self.assertRaises(syncnet.SyncError): syncnet.pair(self.b, ib, '127.0.0.1', p, wrong, lambda s: True, allow_loopback=True)
        with self.assertRaises(syncnet.SyncError): syncnet.pair(self.b, ib, '127.0.0.1', p, 'abc', lambda s: True, allow_loopback=True)
        with self.assertRaises(syncnet.SyncError): syncnet.pair(self.b, ib, '127.0.0.1', p, L.code, lambda s: False, allow_loopback=True)   # 숫자 다름
        L.stop(); L.thread.join(5)
        self.assertEqual(syncnet.load_identity(self.a)['peers'], {}); self.assertEqual(syncnet.load_identity(self.b)['peers'], {})
        # 대기 PC 쪽에서 '다름'을 누름
        L, p = listen(self.a, 'pair', confirm=lambda s: False)
        with self.assertRaises(syncnet.SyncError): syncnet.pair(self.b, ib, '127.0.0.1', p, L.code, lambda s: True, allow_loopback=True)
        L.stop(); L.thread.join(5); self.assertEqual(syncnet.load_identity(self.b)['peers'], {})

    def test_code_tries_limit(self):
        L, p = listen(self.a, 'pair'); ib = syncnet.load_identity(self.b)
        wrong = '000000' if L.code != '000000' else '111111'
        for _ in range(syncnet.CODE_TRIES):
            try: syncnet.pair(self.b, ib, '127.0.0.1', p, wrong, lambda s: True, allow_loopback=True)
            except Exception: pass
        L.thread.join(5); self.assertFalse(L.thread.is_alive())                              # 5번 틀리면 대기 종료
        with self.assertRaises(Exception): syncnet.pair(self.b, ib, '127.0.0.1', p, L.code, lambda s: True, allow_loopback=True)

    def test_unregistered_and_plain_tcp_rejected(self):
        # A·B 등록, C는 미등록
        L, p = listen(self.a, 'pair'); ib = syncnet.load_identity(self.b)
        peer = syncnet.pair(self.b, ib, '127.0.0.1', p, L.code, lambda s: True, allow_loopback=True); L.thread.join(5)
        c = cat('pw-synthetic-c'); ic = syncnet.load_identity(c)
        fake = dict(ib['peers'][peer]); ic['peers'][peer] = fake                                # 상대 인증서만 알고 등록 안 된 기기
        L, p2 = listen(self.a, 'sync'); fake['port'] = p2
        with self.assertRaises(Exception):
            S = syncnet.Session(c, ic, peer, allow_loopback=True); S.plan()
        # 암호화 없는 연결은 TLS 단계에서 끊김
        s = socket.create_connection(('127.0.0.1', p2), timeout=5); s.sendall(b'\x00' * 12 + b'hello')
        try: got = s.recv(100)
        except OSError: got = b''
        s.close(); self.assertNotIn(b'works', got)
        L.stop(); L.thread.join(5)


if __name__ == '__main__':
    unittest.main()
