"""v1.53 등장인물 이미지 (synthetic data only, 프로그램이 직접 그린 가상 이미지)."""
import struct, tempfile, unittest, zlib
from pathlib import Path
from app_store import StudioCatalog, FolderPassword
import charimages


def png(w=4, h=6, color=(200, 180, 90)):
    """가상 PNG (외부 이미지 아님)."""
    raw = b''.join(b'\x00' + bytes(color) * w for _ in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


class CharImages(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); root = Path(self.t.name); FolderPassword.initialise(root, 'pw-a')
        self.r = StudioCatalog(root, 'pw-a'); self.id = self.r.create('가상 인물 이미지 작품', '웹드라마')
        self.w = self.r.open(self.id); self.c = self.w.add_character('가상인물 가'); self.d = self.w.add_character('가상인물 나')

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def test_main_image_replace_delete_encrypted(self):
        w = self.w; a, b = png(4, 6), png(8, 8, (10, 20, 30))
        self.assertIsNone(w.main_image(self.c), '미등록 → 화면은 기본 실루엣')
        w.set_main_image(self.c, a); self.assertEqual(w.main_image(self.c), a)
        w.set_main_image(self.c, b); self.assertEqual(w.main_image(self.c), b, '대표 이미지는 1장, 바꾸면 교체')
        self.assertEqual(list(w.main_image_map()), [self.c]); self.assertEqual(w.image_counts()[self.c], (True, 0))
        w.save(); raw = self.r.path(self.id).read_bytes(); self.assertNotIn(b[16:40], raw, '작품 암호화 파일 안에만 저장')
        with self.assertRaises(PermissionError): w.delete_main_image(self.c)
        w.delete_main_image(self.c, confirmed=True); self.assertIsNone(w.main_image(self.c))

    def test_reject_bad_images(self):
        w = self.w
        for bad in (b'not png', b'GIF89a' + b'0' * 40, png(0, 1) if False else png()[:20]):
            with self.assertRaises(ValueError): w.set_main_image(self.c, bad)
        big = bytearray(png()); big[16:24] = struct.pack('>II', 5000, 10)
        with self.assertRaises(ValueError): w.add_ref_image(self.c, bytes(big))
        with self.assertRaises(ValueError): w.set_main_image('0' * 32, png())
        with self.assertRaises(ValueError): w.add_ref_image(self.c, png(), category='')
        with self.assertRaises(ValueError): w.add_ref_image(self.c, png(), category='가' * 21)

    def test_reference_images_order_meta_main(self):
        w = self.w
        ids = [w.add_ref_image(self.c, png(2 + i, 3), cat, f'가상 제목 {i}', '가상 설명') for i, cat in enumerate(charimages.REF_CATEGORIES)]
        custom = w.add_ref_image(self.c, png(), '가상 소품 분류', '사용자 정의')
        refs = w.ref_images(self.c); self.assertEqual([x['id'] for x in refs], ids + [custom])
        self.assertEqual([x['category'] for x in refs][:6], list(charimages.REF_CATEGORIES)); self.assertEqual(refs[-1]['category'], '가상 소품 분류')
        w.move_ref_image(custom, -10); self.assertEqual(w.ref_images(self.c, False)[0]['id'], custom)
        w.update_ref_image(ids[0], category='전신', title='바뀐 제목', note='바뀐 설명')
        x = next(r for r in w.ref_images(self.c, False) if r['id'] == ids[0]); self.assertEqual((x['category'], x['title'], x['note']), ('전신', '바뀐 제목', '바뀐 설명'))
        w.make_ref_main(ids[2]); self.assertEqual(w.main_image(self.c), w.image_png(ids[2])); self.assertEqual(len(w.ref_images(self.c)), 7, '참고 이미지는 그대로')
        with self.assertRaises(PermissionError): w.delete_ref_image(ids[1])
        w.delete_ref_image(ids[1], confirmed=True); self.assertEqual(len(w.ref_images(self.c)), 6)
        self.assertEqual(w.ref_images(self.d), [], '다른 인물과 섞이지 않음')
        for i in range(charimages.MAX_REFS_PER_CHARACTER - 6): w.add_ref_image(self.d, png())
        self.assertEqual(len(w.ref_images(self.d)), charimages.MAX_REFS_PER_CHARACTER - 6)

    def test_limit_duplicate_trash_restore(self):
        w = self.w
        for _ in range(charimages.MAX_REFS_PER_CHARACTER): w.add_ref_image(self.c, png())
        with self.assertRaises(ValueError): w.add_ref_image(self.c, png())
        w.set_main_image(self.d, png(5, 5)); w.add_ref_image(self.d, png(3, 3), '의상', '가상 의상')
        new = w.duplicate_character(self.d)
        self.assertEqual(w.main_image(new), w.main_image(self.d), '복제 시 이미지 포함'); self.assertEqual([x['title'] for x in w.ref_images(new)], ['가상 의상'])
        w.trash_character(self.d, confirmed=True); self.assertIsNotNone(w.main_image(self.d), '휴지통 이동 시 이미지 보존')
        w.restore_character(self.d, allow_duplicate=True); self.assertIsNotNone(w.main_image(self.d))
        w.save(); w2 = self.r.open(self.id)
        try: self.assertEqual(w2.main_image(self.d), png(5, 5)); self.assertEqual(len(w2.ref_images(self.c)), charimages.MAX_REFS_PER_CHARACTER)
        finally: w2.close()


if __name__ == '__main__':
    unittest.main()
