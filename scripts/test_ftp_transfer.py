"""Credential handling uses temporary dummy files and mocked FTP; no real secrets/network."""
import argparse
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

PATH = Path(__file__).resolve().parents[1] / 'skills/chilo-ftp-transfer/scripts/ftp_transfer.py'
SPEC = importlib.util.spec_from_file_location('ftp_transfer', PATH)
ftp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ftp)


@unittest.skipUnless(os.name == 'posix', 'POSIX permission storage')
class Credentials(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'private/ftp.netrc'

    def configure(self, value='dummy test password', overwrite=False):
        output = io.StringIO()
        args = argparse.Namespace(credentials_file=self.path, overwrite=overwrite)
        with mock.patch.object(ftp.getpass, 'getpass', return_value=value), contextlib.redirect_stdout(output):
            ftp.configure_credentials(args)
        self.assertNotIn(value, output.getvalue())

    def test_configure_roundtrip_quotes_and_private_mode(self):
        value = 'test-only space "quote" \\backslash\ttab'
        self.configure(value)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(ftp.load_password(self.path), value)
        self.assertEqual(list(self.path.parent.glob('.ftp.netrc-*')), [])

    def test_configure_never_connects_or_overwrites_implicitly(self):
        args = ['ftp_transfer', '--credentials-file', str(self.path), 'configure']
        with mock.patch.object(sys, 'argv', args), mock.patch.object(ftp, 'connect') as connect, \
             mock.patch.object(ftp.getpass, 'getpass', return_value='test-only'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ftp.main(), 0)
        connect.assert_not_called()
        with mock.patch.object(ftp.getpass, 'getpass') as prompt, self.assertRaises(FileExistsError):
            ftp.configure_credentials(argparse.Namespace(credentials_file=self.path, overwrite=False))
        prompt.assert_not_called()
        self.configure('replacement-test', overwrite=True)
        self.assertEqual(ftp.load_password(self.path), 'replacement-test')

    def test_absent_file_prompts_but_unsafe_existing_file_does_not(self):
        with mock.patch.object(ftp.getpass, 'getpass', return_value='dummy') as prompt:
            self.assertEqual(ftp.load_password(self.path), 'dummy')
        prompt.assert_called_once()
        with mock.patch.object(ftp.getpass, 'getpass', return_value=''), self.assertRaisesRegex(ValueError, 'nonempty'):
            ftp.load_password(self.path)
        self.configure()
        self.path.chmod(0o644)
        with mock.patch.object(ftp.getpass, 'getpass') as prompt, self.assertRaisesRegex(ValueError, '0600'):
            ftp.load_password(self.path)
        prompt.assert_not_called()

    def test_symlink_wrong_host_wrong_owner_and_malformed_fail_closed(self):
        self.configure()
        link = self.path.with_name('link')
        link.symlink_to(self.path)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            ftp.load_password(link)
        for text in ('default login ftp password dummy', 'machine 10.0.0.6 login other password dummy',
                     'machine 10.0.0.6 login ftp password dummy unexpected-dummy-secret-token'):
            self.path.write_text(text)
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as caught:
                    ftp.load_password(self.path)
                self.assertNotIn('unexpected-dummy-secret-token', str(caught.exception))
        with mock.patch.object(ftp.os, 'getuid', return_value=os.getuid()+1), self.assertRaisesRegex(ValueError, 'current user'):
            ftp.load_password(self.path)

    def test_connect_keeps_password_in_process_and_closes_failed_connection(self):
        self.configure()
        client = mock.Mock()
        with mock.patch.object(ftp.ftplib, 'FTP', return_value=client), mock.patch.object(ftp.getpass, 'getpass') as prompt:
            self.assertIs(ftp.connect(self.path), client)
        prompt.assert_not_called()
        client.login.assert_called_once_with(ftp.USERNAME, 'dummy test password')
        client.connect.assert_called_once_with(ftp.HOST, 21, timeout=ftp.TIMEOUT_SECONDS)
        client.login.side_effect = ftp.ftplib.error_perm('530 login denied')
        with mock.patch.object(ftp.ftplib, 'FTP', return_value=client), self.assertRaises(ftp.ftplib.error_perm):
            ftp.connect(self.path)
        client.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
