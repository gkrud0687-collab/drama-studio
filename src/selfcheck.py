"""Self-check for a built program (`DramaStudio --selfcheck REPORT.txt`).

Runs only on synthetic data inside a new temporary folder, which is deleted afterwards.
Intended for the first Windows run: verifies the OS write lock, encrypted save/reopen,
backup policy and Korean text round-trip on the real target OS. No network access."""
import os, platform, sys, tempfile, traceback
from pathlib import Path


def run(report_path):
    lines, ok = [], True
    def check(name, fn):
        nonlocal ok
        try:
            fn(); lines.append(f'PASS  {name}')
        except Exception as e:
            ok = False; lines.append(f'FAIL  {name}: {type(e).__name__}: {e}')
            lines.append(''.join(traceback.format_exception(e)).replace('\n', '\n      '))
    import core
    from app_store import StudioCatalog, FolderPassword
    from protection import BusyVault
    lines.append(f'드라마 집필실 selfcheck · {platform.platform()} · Python {platform.python_version()} · frozen={getattr(sys, "frozen", False)}')
    with tempfile.TemporaryDirectory(prefix='drama-selfcheck-') as t:
        PW = 'synthetic-selfcheck-pw'
        st = {}
        def init():
            FolderPassword.initialise(t, PW); assert FolderPassword.verify(t, PW) and not FolderPassword.verify(t, 'x')
            st['r'] = StudioCatalog(t, PW); st['id'] = st['r'].create('가상 점검 작품', '숏드라마')
        check('폴더 비밀번호 및 작품 생성', init)
        def save_reopen():
            r, id = st['r'], st['id']; w = r.open(id)
            e = w.add_episode('가상 1회'); s = w.add_scene(e, 'S#1. 가상')
            c = w.add_character('가상인물 가')
            w.sync_scene(s, [{'id': None, 'kind': 'dialogue', 'body': '한글 대사 😀\n둘째 줄', 'speaker': c, 'label': ''}])
            w.save(); w.close(); w = r.open(id)
            assert w.blocks(s)[0][4] == '한글 대사 😀\n둘째 줄'; w.close()
            assert all('한글 대사'.encode() not in p.read_bytes() for p in Path(t).iterdir() if p.is_file())
        check('암호화 저장 및 다시 열기 (평문 미노출)', save_reopen)
        def lock():
            r, id = st['r'], st['id']
            with r.write_guard(id):
                other = StudioCatalog(t, PW)
                try:
                    with other.write_guard(id): raise AssertionError('second writer was not blocked')
                except BusyVault:
                    pass
            with r.write_guard(id): pass  # released correctly
        check('운영체제 저장 잠금 (두 번째 쓰기 차단 및 해제)', lock)
        def backups():
            r, id = st['r'], st['id']; w = r.open(id)
            for i in range(5): w.rename(f'가상 {i}'); w.save()
            w.close(); kinds = [d['kind'] for d in r.backup_details(id)]
            assert kinds.count('auto') == 1, kinds
        check('자동 백업 하루 1회 정책', backups)
        def svg_icons():
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([sys.argv[0]])
            import ui_icons
            assert ui_icons.available(), 'QtSvg 없음'
            names = ui_icons.names(); assert len(names) == 50, len(names)
            bad = [n for n in names if ui_icons.pixmap(n, '#3C3B30', 24) is None]; assert not bad, bad
        check('SVG 선 아이콘 50개 그리기(QtSvg)', svg_icons)
        def script_output():
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication([sys.argv[0]])   # 글꼴·조판에 필요 (창은 열지 않음)
            import typeset, zipfile, io
            r, id = st['r'], st['id']; w = r.open(id)
            try:
                t = w.template(w.current_template_id())
                pdf, lay = typeset.pdf_bytes(w, t); assert pdf.startswith(b'%PDF') and lay.pages >= 1
                lines.append(f'INFO  양식 글꼴 {t["font"]} -> 사용 글꼴 {lay.font_name} (대체 {"예" if lay.substituted else "아니요"}), {lay.pages}쪽')
                z = zipfile.ZipFile(io.BytesIO(w.docx_with_template(t))); assert '한글 대사'.encode() in z.read('word/document.xml')
                assert '한글 대사' in w.text_with_template(t)
            finally:
                w.close()
        check('대본 양식 PDF·DOCX·TXT 출력', script_output)
        def ko_buttons():
            from PySide6.QtCore import QTranslator, QLibraryInfo
            tr = QTranslator(); assert tr.load('qtbase_ko', QLibraryInfo.path(QLibraryInfo.TranslationsPath)), 'qtbase_ko.qm 없음'
        check('표준 단추 한국어 번역 파일 포함', ko_buttons)
    lines.append('RESULT ' + ('PASS' if ok else 'FAIL'))
    text = '\n'.join(lines) + '\n'
    if report_path:
        Path(report_path).write_text(text, encoding='utf-8')
    try: print(text)
    except Exception: pass
    return 0 if ok else 1
