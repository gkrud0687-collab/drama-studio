"""v1.55 인물 편의(03-11)·종합 검토 필수 시험(03-12). 가상 데이터만."""
import json, tempfile, time, unittest, os
from pathlib import Path
from app_store import StudioCatalog, FolderPassword
from characters import Duplicate, KEYS


def png_bytes(w=1200, h=900, seed=0):
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtGui import QImage
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(['x'])
    import random
    rnd = random.Random(seed); raw = bytes(rnd.getrandbits(8) for _ in range(w * h * 3)) if w * h <= 10000 else rnd.randbytes(w * h * 3)
    img = QImage(raw, w, h, w * 3, QImage.Format_RGB888).copy()       # 무작위 점 = 압축이 거의 안 되는 최악의 경우
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly); img.save(buf, 'PNG'); return bytes(ba)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 인물 작품', '웹드라마'); self.w = self.r.open(self.wid)
        self.a = self.w.add_character('가상 가람'); self.b = self.w.add_character('가상 가온')
        self.e = self.w.add_episode('1회'); self.s = self.w.add_scene(self.e, 'S#1')
        self.w.sync_scene(self.s, [{'kind': 'action', 'body': '가상 지문'}, {'kind': 'dialogue', 'body': '가상 대사 하나', 'speaker': self.a},
                                   {'kind': 'dialogue', 'body': '이름만 적힌 대사', 'label': '가상 행인'}])

    def tearDown(self):
        try: self.w.close()
        except Exception: pass


class Convenience(Base):
    def test_flags_batch_archive_autocomplete(self):
        w = self.w
        w.set_char_flags([self.a, self.b], favorite=True); w.set_char_flags([self.b], pinned=True, archived=True)
        f = w.char_flags(); self.assertTrue(f[self.a]['favorite'] and f[self.b]['pinned'] and f[self.b]['archived'])
        with self.assertRaises(ValueError): w.set_char_flags([self.a], deleted=True)
        with self.assertRaises(ValueError): w.set_char_flags([self.a], favorite=1)
        self.assertNotIn(self.b, [c['id'] for c in w.speaker_candidates('가상', None, 50)])                       # 보관함: 자동완성 기본 제외
        self.assertIn(self.b, [c['id'] for c in w.speaker_candidates('가상', None, 50, include_archived=True)])   # 선택 시 포함
        self.assertIn(self.b, [c['id'] for c in w.characters()])                                                 # 보관해도 데이터·원고 그대로
        w.set_roles([self.a, self.b], '조연'); self.assertEqual({w.profile(c)['A:역할'] for c in (self.a, self.b)}, {'조연'})
        with self.assertRaises(ValueError): w.set_roles([self.a], '없는 역할')
        w.save(); w.close(); self.w = w = self.r.open(self.wid); self.assertTrue(w.char_flags()[self.b]['archived'])

    def test_lookups(self):
        w = self.w; c = w.add_character('가상 무대사')
        m = w.add_rel_map('가상 관계도'); w.add_node(m, self.a); w.add_node(m, self.b); w.add_edge(m, self.a, self.b, kind='친구')
        self.assertEqual(set(w.char_usage()), {self.a})                       # 미사용 = b, c
        self.assertEqual(w.related_ids(), {self.a, self.b})                   # 관계 미등록 = c
        self.assertEqual([(n, k) for n, k, _ in w.unregistered_speakers()], [('가상 행인', 1)])
        self.assertEqual([r[0] for r in w.character_scenes(self.a)], [self.s])
        # 03-12 노드 제거와 인물 삭제 분리
        w.remove_node(m, self.b, confirmed=True); self.assertIn(self.b, [x['id'] for x in w.characters()]); self.assertEqual(w.related_ids(), set())

    def test_compare_and_completion(self):
        w = self.w
        w.update_profile(self.a, {'A:나이': '30', 'A:성별': '여'}); w.update_profile(self.b, {'A:나이': '30', 'A:성별': '남'})
        rows = {k: st for k, _v, st in w.compare_characters([self.a, self.b], ['A:나이', 'A:성별', 'B:키'])}
        self.assertEqual(rows, {'A:나이': '같음', 'A:성별': '다름', 'B:키': '비어 있음'})
        c, d, e = (w.add_character(n) for n in ('가상 셋', '가상 넷', '가상 다섯'))
        self.assertEqual(len(w.compare_characters([self.a, self.b, c, d], ['A:나이'])[0][1]), 4)
        for bad in ([self.a], [self.a, self.b, c, d, e]):
            with self.assertRaises(ValueError): w.compare_characters(bad, ['A:나이'])
        with self.assertRaises(ValueError): w.compare_characters([self.a, self.b], ['평가'])
        self.assertEqual(w.completion(self.a, ['A:나이', 'A:성별', 'D:성격', '엉뚱한 키']), (2, 3, ['D:성격']))

    def test_templates_and_bulk(self):
        w = self.w; w.update_profile(self.a, {'C:직업': '가상 직업', 'A:별명': '가상 별명', 'A:역할': '주연'})
        t = w.save_char_template('가상 틀', self.a); data = w.char_templates()[0]['data']
        self.assertNotIn('A:이름', data); self.assertNotIn('A:별명', data); self.assertEqual(data['C:직업'], '가상 직업')
        n = w.add_from_template(t, '가상 새 인물'); p = w.profile(n)
        self.assertEqual((p['A:이름'], p['C:직업'], p['A:역할'], p['A:별명']), ('가상 새 인물', '가상 직업', '주연', ''))
        with self.assertRaises(Duplicate): w.add_from_template(t, '가상 가람')
        added, skipped = w.add_characters_bulk(['가상 하나', ' ', '가상 가람', '가상하나', '가상 둘'], temporary=True)
        self.assertEqual(len(added), 2); self.assertEqual(skipped, ['가상 가람', '가상하나'])
        self.assertTrue(all(w.char_flags()[c]['temporary'] for c in added))
        with self.assertRaises(PermissionError): w.delete_char_template(t)
        w.delete_char_template(t, confirmed=True); self.assertEqual(w.char_templates(), [])

    def test_todo_priority_hidden(self):
        w = self.w
        t1 = w.add_todo('가상 할 일 높음', due='2026-12-10', link={'kind': 'character', 'id': self.a}, priority=1)
        t2 = w.add_todo('가상 할 일 숨김', link={'kind': 'character', 'id': self.a})
        w.set_todo(t2, hidden=True); w.set_todo(t1, done=True)
        self.assertEqual([t['id'] for t in w.todos()], [t1]); self.assertEqual(len(w.todos(include_hidden=True)), 2)
        with self.assertRaises(ValueError): w.add_todo('x', priority=5)
        w.save(); w.close(); self.w = w = self.r.open(self.wid); self.assertTrue({t['id']: t for t in w.todos(include_hidden=True)}[t2]['hidden'])


class Backup(Base):
    def test_export_restore(self):
        w = self.w; w.update_profile(self.a, {'C:직업': '가상 직업', 'J:작가 메모': '가상 비밀 메모'})
        img = png_bytes(64, 48, 1); w.set_main_image(self.a, img); w.add_ref_image(self.a, png_bytes(40, 40, 2), '의상', '가상 의상')
        raw = w.export_character(self.a)
        for t in ('가상 가람', '가상 직업', '가상 비밀 메모'): self.assertNotIn(t.encode('utf-8'), raw)   # 암호화
        part = w.export_character(self.a, parts=['profile'], groups=['A'])
        self.assertNotIn('C:직업', w.read_character_backup(part)['profile'])
        doc = w.read_character_backup(raw); self.assertTrue(doc['exists']); self.assertEqual(len(doc['images']), 2)
        # 덮어쓰기: 이전 값은 이력에 남음
        w.update_profile(self.a, {'C:직업': '바뀐 직업'}); w.delete_main_image(self.a, confirmed=True)
        self.assertEqual(w.restore_character_backup(raw, 'existing'), self.a)
        self.assertEqual(w.profile(self.a)['C:직업'], '가상 직업'); self.assertEqual(w.main_image(self.a), img)
        # 새 ID: 원고·관계는 따라오지 않음
        n = w.restore_character_backup(raw, 'new'); self.assertNotEqual(n, self.a); self.assertEqual(w.impact(n), (0, 0))
        self.assertEqual(len(w.ref_images(n)), 1)
        # 다른 작품: 기존 인물 없음 → 새 인물로만, 그 작품 원고는 그대로
        w2 = self.r.open(self.r.create('가상 다른 작품', '웹드라마'))
        try:
            d2 = w2.read_character_backup(raw); self.assertFalse(d2['exists'])
            with self.assertRaises(ValueError): w2.restore_character_backup(raw, 'existing')
            c2 = w2.restore_character_backup(raw, 'new'); self.assertEqual(w2.profile(c2)['C:직업'], '가상 직업')
        finally: w2.close()
        # 다른 비밀번호 폴더·손상 파일 거부
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'other-pass'); r3 = StudioCatalog(d, 'other-pass'); w3 = r3.open(r3.create('가상', '웹드라마'))
        try:
            with self.assertRaises(ValueError): w3.read_character_backup(raw)
        finally: w3.close()
        for bad in (b'', b'DSCHAR1\nxx', raw[:-5], b'PK' + raw):
            with self.assertRaises(ValueError): w.read_character_backup(bad)

    def test_restore_rolls_back_on_limit(self):
        import charimages
        w = self.w; w.set_main_image(self.a, png_bytes(32, 32, 3)); raw = w.export_character(self.a)
        before = (len(w.characters()), w.image_counts())
        old = charimages.MAX_IMAGES_PER_WORK; charimages.MAX_IMAGES_PER_WORK = 1
        try:
            with self.assertRaises(ValueError): w.restore_character_backup(raw, 'new')
        finally: charimages.MAX_IMAGES_PER_WORK = old
        self.assertEqual((len(w.characters()), w.image_counts()), before)


class Review0312(Base):
    """03-12 필수 시험 목록 중 데이터 수준에서 확인 가능한 것."""
    def test_registration_and_duplicates(self):
        w = self.w
        with self.assertRaises(Duplicate): w.add_character('가상가람')           # 공백만 다른 같은 이름
        h = w.add_character('가상 가람', allow_duplicate=True); self.assertNotEqual(h, self.a)
        t = w.add_character('가상 임시', temporary=True); self.assertTrue(w.char_flags()[t]['temporary'])
        w.update_profile(self.b, {'A:나이': '20', 'D:성격': '가상 성격'})          # 상세 등록
        w.save()
        w2 = self.r.open(self.r.create('가상 작품2', '웹드라마'))
        try: w2.add_character('가상 가람'); w2.save()                              # 작품 간 같은 이름은 허용(각자 ID)
        finally: w2.close()
        w.close(); names, errors = self.r.names(); self.w = self.r.open(self.wid)
        self.assertEqual(errors, []); self.assertGreaterEqual(sum(n == '가상 가람' for _w, _c, n in names), 3)

    def test_rename_keeps_body_and_links(self):
        w = self.w; m = w.add_rel_map('가상'); w.add_node(m, self.a); w.add_node(m, self.b); e = w.add_edge(m, self.a, self.b)
        body_before = [b[4] for b in w.blocks(self.s)]
        w.rename_character(self.a, '가상 새이름')
        self.assertEqual([b[4] for b in w.blocks(self.s)], body_before)            # 본문 보존
        self.assertEqual([b[2] for b in w.blocks(self.s) if b[1] == 'dialogue' and b[2]], [self.a])   # 화자 ID 유지
        self.assertEqual(w.edges(m)[0]['id'], e)

    def test_duplicate_trash_restore_conflict(self):
        w = self.w; d = w.duplicate_character(self.a); self.assertNotEqual(d, self.a); self.assertEqual(w.impact(d), (0, 0))
        w.trash_character(self.a, confirmed=True); w.add_character('가상 가람')
        with self.assertRaises(Duplicate): w.restore_character(self.a)
        w.restore_character(self.a, allow_duplicate=True)
        self.assertEqual([b[2] for b in w.blocks(self.s) if b[2]], [self.a])

    def test_scene_move_and_version_counts(self):
        w = self.w; e2 = w.add_episode('2회'); s2 = w.add_scene(e2, 'S#2')
        w.sync_scene(s2, [{'kind': 'dialogue', 'body': '가상 둘째 대사', 'speaker': self.a}])
        self.assertEqual([r[0] for r in w.character_scenes(self.a)], [self.s, s2]); self.assertEqual(w.char_usage()[self.a], (2, 2))
        w.move_scene_to(s2, self.e, 0, confirmed=True)
        self.assertEqual([r[0] for r in w.character_scenes(self.a)], [s2, self.s])     # 순서는 원고를 따라감 (따로 저장 안 함)
        v = w.save_version('가상 버전')
        w.sync_scene(s2, [{'kind': 'action', 'body': '대사 지움'}]); self.assertEqual(w.char_usage()[self.a], (1, 1))
        w.restore_version_scene(v, s2); self.assertEqual(w.char_usage()[self.a], (2, 2))

    def test_bulk_images_save_time(self):
        """대량 이미지(03-12): 20명 × 대표 1장(1200×900, 압축 안 되는 무작위 점 PNG = 최악의 경우) 저장 시간 측정. 결과는 기록용으로 출력."""
        w = self.w; ids = [w.add_character(f'가상 이미지 {i}') for i in range(20)]
        for i, c in enumerate(ids): w.set_main_image(c, png_bytes(1200, 900, i + 5))
        size = sum(len(w.main_image(c)) for c in ids)
        t = time.perf_counter(); w.save(); first = time.perf_counter() - t
        w.update_profile(ids[0], {'A:나이': '1'}); t = time.perf_counter(); w.save(); second = time.perf_counter() - t
        print(f'\n[측정] 이미지 20장 합계 {size / 1e6:.1f}MB, 작품 파일 {self.r.path(self.wid).stat().st_size / 1e6:.1f}MB, 저장 {first:.2f}초 / 글자 한 칸 바꾼 뒤 저장 {second:.2f}초')
        self.assertLess(second, 30)

    def test_files_stay_in_scope(self):
        w = self.w; w.save(); before = {p.name for p in Path(self.d).iterdir()}
        w.export_character(self.a); w.read_character_backup(w.export_character(self.a))   # 바이트만 돌려줌, 파일은 화면에서 사용자가 고른 곳에만
        self.assertEqual({p.name for p in Path(self.d).iterdir()}, before)
        import charextras, ui_charextras
        for mod in (charextras, ui_charextras):
            src = Path(mod.__file__).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'QtNetwork', 'requests'): self.assertNotIn(bad, src)


if __name__ == '__main__':
    unittest.main()
