"""v1.86 동기화 통신 없는 부분(11-추가): 3자 비교(시각·기기 우선 없음), 받기 전 검사·백업, 충돌 시 양쪽 보존, 삭제 미전파, 기준본 기록에 원고 없음. 네트워크 없음. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
from app_store import StudioCatalog, FolderPassword
import syncplan

PEER_A, PEER_B = 'a' * 32, 'b' * 32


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


class Plan(unittest.TestCase):
    def test_decide(self):
        h = lambda c: c * 64
        base = {'1' * 32: h('a'), '2' * 32: h('a'), '3' * 32: h('a'), '4' * 32: h('a'), '5' * 32: h('a'), '6' * 32: h('a')}
        local = {'1' * 32: h('a'), '2' * 32: h('b'), '3' * 32: h('a'), '4' * 32: h('b'), '5' * 32: h('a'), '7' * 32: h('c'), '9' * 32: h('d')}
        remote = {'1' * 32: h('a'), '2' * 32: h('a'), '3' * 32: h('c'), '4' * 32: h('c'), '6' * 32: h('a'), '8' * 32: h('e'), '9' * 32: h('d')}
        d = dict(syncplan.decide(local, remote, base))
        self.assertEqual(d, {'1' * 32: 'same', '2' * 32: 'send', '3' * 32: 'receive', '4' * 32: 'conflict', '5' * 32: 'gone_remote',
                             '6' * 32: 'gone_local', '7' * 32: 'new_local', '8' * 32: 'new_remote', '9' * 32: 'same'})
        nb = syncplan.next_base(local, remote, base, {k: v for k, v in d.items() if v not in ('conflict',)})
        self.assertEqual((nb['2' * 32], nb['3' * 32], nb['4' * 32], nb['7' * 32], nb['8' * 32]), (h('b'), h('c'), h('a'), h('c'), h('e')))   # 충돌은 기준본 유지
        self.assertEqual(nb['5' * 32], h('a'))   # 사라진 건 확인 전까지 유지

    def test_no_network_in_module(self):
        src = Path(syncplan.__file__).read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'requests', 'http', 'ssl', 'subprocess', 'QtNetwork'): self.assertNotIn(bad, src)


class TwoPcs(unittest.TestCase):
    def setUp(self):
        self.a = cat('pw-synthetic-a'); self.b = cat('pw-synthetic-b')
        self.id = self.a.create('가상 동기화 작품', '웹드라마'); edit(self.a, self.id, '가상 처음')
        # 처음 받기(new_remote) → 기준본
        la, lb = syncplan.local_state(self.a), syncplan.local_state(self.b)
        self.assertEqual(dict(syncplan.decide(lb, la, {})), {self.id: 'new_remote'})
        raw = self.a.path(self.id).read_bytes()
        t, _ = syncplan.receive(self.b, self.id, raw, 'pw-synthetic-a', la[self.id]); self.assertEqual(t, self.id)
        lb = syncplan.local_state(self.b); self.assertEqual(lb[self.id], la[self.id])       # 암호가 달라도 내용 검사값 같음
        syncplan.save_base(self.a, PEER_B, la); syncplan.save_base(self.b, PEER_A, lb)

    def test_one_side_and_conflict(self):
        edit(self.b, self.id, '가상 노트북 수정')                                           # 노트북만 바뀜 → 데스크톱이 받음
        la, lb = syncplan.local_state(self.a), syncplan.local_state(self.b)
        self.assertEqual(dict(syncplan.decide(la, lb, syncplan.load_base(self.a, PEER_B))), {self.id: 'receive'})
        before = len(self.a.backups(self.id))
        syncplan.receive(self.a, self.id, self.b.path(self.id).read_bytes(), 'pw-synthetic-b', lb[self.id])
        self.assertEqual(body(self.a, self.id), ['가상 노트북 수정']); self.assertEqual(len(self.a.backups(self.id)), before + 1)   # 받기 전 백업
        syncplan.save_base(self.a, PEER_B, syncplan.next_base(syncplan.local_state(self.a), lb, syncplan.load_base(self.a, PEER_B), {self.id: 'receive'}))
        # 양쪽 다 바뀜 → 충돌 사본, 기존 그대로
        edit(self.a, self.id, '가상 데스크톱 수정'); edit(self.b, self.id, '가상 노트북 다시')
        la, lb = syncplan.local_state(self.a), syncplan.local_state(self.b)
        self.assertEqual(dict(syncplan.decide(la, lb, syncplan.load_base(self.a, PEER_B))), {self.id: 'conflict'})
        t, msg = syncplan.receive(self.a, self.id, self.b.path(self.id).read_bytes(), 'pw-synthetic-b', lb[self.id], conflict=True, peer_name='노트북')
        self.assertNotEqual(t, self.id); self.assertIn('충돌 사본', msg)
        self.assertEqual(body(self.a, self.id), ['가상 데스크톱 수정']); self.assertEqual(body(self.a, t), ['가상 노트북 다시'])
        w = self.a.open(t)
        try: self.assertEqual(w.info()['title'], '가상 동기화 작품 (충돌 사본 · 노트북)')
        finally: w.close()

    def test_rejects_and_base_file(self):
        raw = self.a.path(self.id).read_bytes(); h = syncplan.content_hash(self.a, self.id)
        with self.assertRaises(Exception): syncplan.receive(self.b, self.id, raw, 'wrong-password', h)
        with self.assertRaises(ValueError): syncplan.receive(self.b, self.id, raw, 'pw-synthetic-a', '0' * 64)
        bad = bytearray(raw); bad[-5] ^= 1
        with self.assertRaises(Exception): syncplan.receive(self.b, self.id, bytes(bad), 'pw-synthetic-a', h)
        self.assertEqual(body(self.b, self.id), ['가상 처음'])                              # 실패해도 정상본 유지
        txt = (self.a.root / syncplan.BASE_FILE).read_text(encoding='utf-8')
        self.assertNotIn('가상', txt); self.assertEqual(set(json.loads(txt)), {PEER_B})
        syncplan.forget_peer(self.a, PEER_B); self.assertEqual(syncplan.load_base(self.a, PEER_B), {})
        self.assertTrue(self.a.path(self.id).exists())                                     # 인증 해제가 원고를 지우지 않음
        (self.a.root / syncplan.BASE_FILE).write_text('{"zz": 1, "' + PEER_B + '": {"x": "y"}}', encoding='utf-8')
        self.assertEqual(syncplan.load_base(self.a, PEER_B), {})


if __name__ == '__main__':
    unittest.main()
