import contextlib
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from gs1_check_digit import cli, scan


class CliTests(unittest.TestCase):
    def run_main(self, args, reader=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(args, reader)
        return code, stdout.getvalue(), stderr.getvalue()

    def content(self, data, expected, code=1):
        self.assertEqual(self.run_main(['saved'], lambda path: data), (code, expected + '\n', ''))

    def test_arguments(self):
        reader = mock.Mock(side_effect=AssertionError('reader called'))
        for flag in ('-h', '--help'):
            with self.subTest(flag=flag):
                self.assertEqual(self.run_main([flag], reader), (0, 'gs1-check-digit: check one saved GS1 digit string\n' + cli.USAGE, ''))
        for args in ([], ['a', 'b'], ['-h', 'a'], ['--unknown'], ['-'], ['-flag\ninjected']):
            with self.subTest(args=args):
                self.assertEqual(self.run_main(args, reader), (2, '', cli.USAGE))
        reader.assert_not_called()

    def test_help_columns(self):
        for width in ('20', '80'):
            result = subprocess.run([sys.executable, '-B', '-m', 'gs1_check_digit', '--help'], env={'COLUMNS': width}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'gs1-check-digit: check one saved GS1 digit string\nusage: gs1-check-digit <file>\n', b''))

    def test_reader_errors(self):
        for result in ('unreadable', 'too-large'):
            self.content(result, 'error ' + result)
        self.assertEqual(self.run_main(['missing'], mock.Mock(side_effect=OSError())), (1, 'error unreadable\n', ''))
        self.assertEqual(self.run_main(['missing-file']), (1, 'error unreadable\n', ''))
        self.assertEqual(self.run_main([os.path.dirname(__file__)]), (1, 'error unreadable\n', ''))

    def test_symlink_not_opened(self):
        with mock.patch.object(cli.os, 'lstat', return_value=mock.Mock(st_mode=0o120777)), mock.patch.object(cli.os, 'open') as opened:
            self.assertEqual(self.run_main(['link']), (1, 'error unreadable\n', ''))
            opened.assert_not_called()

    def test_read_error_and_no_follow(self):
        with mock.patch.object(cli.os, 'lstat', return_value=mock.Mock(st_mode=0o100644)), mock.patch.object(cli.os, 'open', return_value=42) as opened, mock.patch.object(cli.os, 'read', side_effect=IsADirectoryError(21, 'directory')), mock.patch.object(cli.os, 'close') as close:
            self.assertEqual(self.run_main(['file']), (1, 'error unreadable\n', ''))
            opened.assert_called_once_with('file', os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
            close.assert_called_once_with(42)

    def test_real_reader_limits_reads(self):
        with mock.patch.object(cli.os, 'lstat', return_value=mock.Mock(st_mode=0o100644)), mock.patch.object(cli.os, 'open', return_value=42), mock.patch.object(cli.os, 'read', side_effect=[b'1' * 32, b'1' * 33]) as read, mock.patch.object(cli.os, 'close'):
            self.assertEqual(self.run_main(['file']), (1, 'error too-large\n', ''))
            self.assertEqual(read.call_args_list, [mock.call(42, 65), mock.call(42, 33)])

    def test_size_boundaries(self):
        cases = [(b'A' * 65, 'too-large'), (b'A' * 64, 'bad-char'), (b'6291041500213' + b'A' * 52, 'too-large'), (b'1' * 64, 'bad-length'), (b'1' * 63 + b'\n', 'bad-length'), (b'1' * 64 + b'\n', 'too-large')]
        for data, error in cases:
            with self.subTest(data=data):
                self.content(data, 'error ' + error)

    def test_bad_content(self):
        cases = [(b'6291041500213\r\n', 'bad-line'), (b'\r', 'bad-line'), (b'6291041500213\n6291041500213\n', 'bad-line'), (b'', 'bad-length'), (b'\n', 'bad-length'), (b'629104 1500213\n', 'bad-char'), (b'629104150021-3\n', 'bad-char'), (b'(6291041500213', 'bad-char'), (b'6291041500213\t', 'bad-char'), (b'6291041500213\x0b', 'bad-char'), (b'629104150021' + bytes([0xd9, 0xa1]), 'bad-char'), (bytes([0]) + b'6291041500213', 'bad-char'), (b'1234567A', 'bad-char'), (b'GTIN 6291041500213\n', 'bad-char'), (b'ZZZZQQQQ', 'bad-char')]
        cases += [(b'1' * length, 'bad-length') for length in (7, 9, 10, 11, 15, 16, 19)]
        for data, error in cases:
            with self.subTest(data=data):
                self.content(data, 'error ' + error)

    def test_valid_digits(self):
        cases = {'gtin-8': ['00000000', '00000031', '00000062', '00000093', '00000024', '00000055', '00000086', '00000017', '00000048', '00000079', '12345670'], 'gtin-12': ['000000000000', '123456789012'], 'gtin-13': ['0000000000000', '6291041500213'], 'gtin-14': ['00000000000000', '10000000000007'], 'gsin': ['00000000000000000', '11111111111111118', '99999999999999992'], 'sscc': ['000000000000000000', '111111111111111115']}
        for kind, values in cases.items():
            for value in values:
                with self.subTest(value=value):
                    self.content(value.encode('ascii') + b'\n', 'gs1 ' + kind + ' ' + value, 0)
        self.content(b'6291041500213', 'gs1 gtin-13 6291041500213', 0)
        for value in cases['gtin-8'][:10]:
            altered = value[:-1] + ('1' if value[-1] == '0' else '0')
            self.content(altered.encode('ascii'), 'error bad-check')
        for value in ('6291041500214', '6291041500211', '12345678', '111111111111111117', '11111111111111115'):
            self.content(value.encode('ascii') + b'\n', 'error bad-check')

    def test_samples_and_modules(self):
        for path, expected, code in [('samples/clean.txt', 'gs1 gtin-13 6291041500213\n', 0), ('samples/failing.txt', 'error bad-check\n', 1)]:
            self.assertEqual(self.run_main([path]), (code, expected, ''))
        for module in ('gs1_check_digit', 'gs1_check_digit.cli'):
            result = subprocess.run([sys.executable, '-B', '-m', module, 'samples/clean.txt'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'gs1 gtin-13 6291041500213\n', b''))
        with open('samples/clean.txt', 'rb') as source:
            self.assertEqual(source.read(), b'6291041500213\n')
        with open('samples/failing.txt', 'rb') as source:
            self.assertEqual(source.read(), b'6291041500214\n')


class ScanTests(unittest.TestCase):
    def test_classifier(self):
        for path, mode, data, expected in [('.git', 0o120777, b'', 'symlink: .git'), ('samples/clean.txt', 0o120777, b'', 'symlink: samples/clean.txt'), ('a/b', 0o100644, bytes([0]), 'nul: a/b'), ('a/b', 0o100644, bytes([255]), 'utf8: a/b'), ('a/__pycache__', 0o040755, b'', 'pycache: a/__pycache__'), ('.git', 0o100644, bytes([0]), None)]:
            with self.subTest(path=path):
                self.assertEqual(scan.classify_entry(path, mode, data), expected)

    def test_git_directory_skipped(self):
        entry = mock.Mock(name='entry')
        entry.name = '.git'
        entry.stat.return_value.st_mode = 0o040755
        entries = mock.MagicMock()
        entries.__enter__.return_value = [entry]
        with mock.patch.object(scan.os, 'scandir', return_value=entries) as scandir:
            self.assertIsNone(scan.scan_tree('fake'))
            scandir.assert_called_once_with('fake')

    def test_real_tree_clean(self):
        self.assertIsNone(scan.scan_tree('.'))


class PackagingTests(unittest.TestCase):
    def test_metadata_readme_and_check(self):
        with open('pyproject.toml', encoding='utf-8') as source:
            metadata = source.read()
        for text in ('name = "gs1-check-digit"', 'version = "0.1.0"', 'requires-python = ">=3.9"', 'license = "MIT"', 'dependencies = []', 'description = "Check one saved GTIN, GSIN, or SSCC digit string with the GS1 check digit."', 'keywords = ["gtin", "gsin", "sscc", "gs1", "check-digit", "identifier"]', 'gs1-check-digit = "gs1_check_digit.cli:main"', 'packages = ["gs1_check_digit"]', 'https://github.com/bde-labs/gs1-check-digit/issues'):
            self.assertIn(text, metadata)
        with open('README.md', encoding='utf-8') as source:
            readme = source.read()
        self.assertTrue(readme.startswith('Check one saved GTIN, GSIN, or SSCC digit string with the GS1 check digit.'))
        for text in ('https://github.com/bde-labs/gs1-check-digit/actions/workflows/checks.yml/badge.svg', 'Python 3.9+', 'uvx --from git+https://github.com/bde-labs/gs1-check-digit gs1-check-digit samples/clean.txt', 'pipx install git+https://github.com/bde-labs/gs1-check-digit', 'python3 -B -m gs1_check_digit', 'gs1 gtin-13 6291041500213', 'What it checks', 'Scope and non-goals', 'Contributing'):
            self.assertIn(text, readme)
        with open('check', encoding='utf-8') as source:
            check = source.read()
        self.assertIn('python3 -B', check)
        self.assertIn('unittest discover', check)
        self.assertNotIn('mktemp', check)
        for name in ('__init__.py', '__main__.py', 'cli.py', 'scan.py'):
            with open('gs1_check_digit/' + name, encoding='utf-8') as source:
                package = source.read()
            for forbidden in ('argparse', 'urllib', 'ipaddress', 'socket', 'pathlib'):
                self.assertNotIn(forbidden, package)


if __name__ == '__main__':
    unittest.main()
