"""Cross-platform tests for build_docx.py. Run from the repo root:  python -m unittest discover -s tests -v"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "generate-resume"
sys.path.insert(0, str(SKILL / "scripts"))

try:
    import build_docx as bd  # noqa: E402
except ImportError:  # python-docx not installed
    bd = None


@unittest.skipIf(bd is None, "python-docx not installed")
class FindSoffice(unittest.TestCase):
    def test_falls_back_to_app_bundle_when_not_on_path(self):
        # macOS: LibreOffice.app is installed but soffice isn't on PATH.
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "LibreOffice.app" / "Contents" / "MacOS" / "soffice"
            fake.parent.mkdir(parents=True)
            fake.write_text("")
            with mock.patch.object(bd.shutil, "which", return_value=None), \
                    mock.patch.object(bd, "SOFFICE_FALLBACKS", ["/nonexistent/soffice", str(fake)]):
                self.assertEqual(bd.find_soffice(), str(fake))

    def test_missing_libreoffice_gives_install_hint(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(bd, "find_soffice", return_value=None), \
                mock.patch.object(bd.sys, "platform", "darwin"):
            with self.assertRaisesRegex(RuntimeError, "brew install --cask libreoffice"):
                bd.to_pdf(Path(tmp) / "x.docx")


@unittest.skipIf(bd is None, "python-docx not installed")
class Build(unittest.TestCase):
    def build(self, tmp):
        spec = bd.json.loads((SKILL / "templates" / "resume-spec.example.json").read_text(encoding="utf-8"))
        profile = bd.find_profile(str(SKILL / "templates" / "profile.example.json"))
        # Spaces and parentheses, like the real output names: "<Name> - <Role> (<Company>).docx"
        out = Path(tmp) / "Job Search" / "Acme - Senior PM (Payments)" / "Jordan Avery - Senior PM (Acme).docx"
        out.parent.mkdir(parents=True)
        return Path(bd.build(spec, str(out), profile))

    def test_docx_builds_in_folder_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(self.build(tmp).is_file())

    @unittest.skipIf(bd is None or bd.find_soffice() is None, "LibreOffice not installed")
    def test_pdf_converts(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf, _pages = bd.to_pdf(self.build(tmp))
            self.assertTrue(pdf.is_file())
            self.assertGreater(pdf.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
