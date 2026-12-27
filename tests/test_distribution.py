"""Build-gate tests using only synthetic ZIP fixtures, never installed."""
import base64
import csv
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

from scripts.check_distribution import EXPECTED_VERSION, ROOT, verify

PREFIX = "gio_localguard-" + EXPECTED_VERSION + ".dist-info/"
RECORD = PREFIX + "RECORD"


def with_record(files):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    for name, data in files.items():
        if name != RECORD:
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
            writer.writerow([name, "sha256=" + digest, len(data)])
    writer.writerow([RECORD, "", ""])
    return {**files, RECORD: stream.getvalue().encode("utf-8")}


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.wheel = Path(self.folder.name) / "synthetic.whl"
        self.files = with_record({
            "localguard/__init__.py": (ROOT / "localguard/__init__.py").read_bytes(),
            "localguard/__main__.py": (ROOT / "localguard/__main__.py").read_bytes(),
            PREFIX + "licenses/LICENSE": (ROOT / "LICENSE").read_bytes(),
            PREFIX + "METADATA": (
                "Name: gio-localguard\nVersion: " + EXPECTED_VERSION + "\nLicense-Expression: MIT\n"
            ).encode(),
            PREFIX + "WHEEL": b"synthetic fixture",
            PREFIX + "top_level.txt": b"localguard\n",
        })

    def write(self, files, duplicate=None):
        with zipfile.ZipFile(self.wheel, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
            if duplicate is not None:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    archive.writestr(duplicate, files[duplicate])

    def test_valid_fixture(self):
        self.write(self.files)
        verify(self.wheel)

    def test_duplicate_zip_member(self):
        self.write(self.files, duplicate="localguard/__init__.py")
        with self.assertRaises(ValueError):
            verify(self.wheel)

    def test_stale_record(self):
        self.write({**self.files, "localguard/__init__.py": b"# synthetic alteration"})
        with self.assertRaises(ValueError):
            verify(self.wheel)

    def test_updated_record_does_not_override_source_match(self):
        self.write(with_record({**self.files, "localguard/__init__.py": b"# synthetic alteration"}))
        with self.assertRaises(ValueError):
            verify(self.wheel)

    def test_duplicate_or_missing_record_row(self):
        lines = self.files[RECORD].splitlines(keepends=True)
        for body in (b"".join(lines[:-1]), b"".join([*lines[:-1], lines[0], lines[-1]])):
            with self.subTest(body=body):
                self.write({**self.files, RECORD: body})
                with self.assertRaises(ValueError):
                    verify(self.wheel)

    def test_incorrect_record_size(self):
        lines = self.files[RECORD].splitlines(keepends=True)
        lines[0] = lines[0].rsplit(b",", 1)[0] + b",0\r\n"
        self.write({**self.files, RECORD: b"".join(lines)})
        with self.assertRaises(ValueError):
            verify(self.wheel)

    def test_duplicate_metadata_or_dependency(self):
        for value in (b"Name: gio-localguard\n", b"Requires-Dist: synthetic-dependency\n"):
            with self.subTest(value=value):
                files = {**self.files, PREFIX + "METADATA": self.files[PREFIX + "METADATA"] + value}
                self.write(with_record(files))
                with self.assertRaises(ValueError):
                    verify(self.wheel)
