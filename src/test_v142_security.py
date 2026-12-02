"""v1.42 static security checks (source level). This is NOT an OS-level network/file
monitor; that test (T13B/T13C) must still be run on Windows."""
import ast, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORBIDDEN = {'socket', 'http', 'urllib', 'requests', 'ssl', 'ftplib', 'smtplib', 'telnetlib', 'xmlrpc', 'httpx', 'aiohttp',
             'subprocess', 'webbrowser', 'openai', 'anthropic', 'transformers', 'torch', 'tensorflow', 'sklearn', 'google',
             'PySide6.QtNetwork', 'PySide6.QtWebEngineWidgets', 'PySide6.QtWebEngineCore', 'PySide6.QtWebChannel', 'PySide6.QtWebSockets'}


def imports(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names: yield a.name
        elif isinstance(n, ast.ImportFrom) and n.module:
            yield n.module
            for a in n.names: yield n.module + '.' + a.name


class StaticSecurity(unittest.TestCase):
    def app_files(self):
        return [p for p in HERE.glob('*.py') if not p.name.startswith('test_')]

    def test_no_network_or_ai_imports(self):
        bad = []
        for p in self.app_files():
            for m in imports(p):
                if any(m == f or m.startswith(f + '.') for f in FORBIDDEN): bad.append((p.name, m))
        self.assertEqual(bad, [])

    def test_no_dynamic_code(self):
        bad = []
        for p in self.app_files():
            for n in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ('eval', 'exec', 'compile'): bad.append(p.name)
        self.assertEqual(bad, [])

    def test_entry_point_enables_strict_mode(self):
        src = (HERE / 'app_main.py').read_text(encoding='utf-8')
        self.assertLess(src.index('core.enable_strict()'), src.index('from app_store import'))

    def test_assets_have_no_remote_references(self):
        # SVG icons must not reference external resources
        bad = [p.name for p in (HERE / 'assets').rglob('*.svg') if b'http' in p.read_bytes().replace(b'http://www.w3.org', b'')]
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
