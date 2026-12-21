import unittest
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import connection_ui
from connection_ui import ConnectionPage


class _Var:
    def __init__(self, value=''):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


def _immediate(fn, *args):
    future = Future()
    try:
        future.set_result(fn(*args))
    except Exception as error:
        future.set_exception(error)
    return future


def make_page(user='  kullanici-1 ', password='sifre123'):
    page = object.__new__(ConnectionPage)
    page.license_pending = None
    page.license_auth_result = None
    page.license_session_key = None
    page.damon_pending = None
    page.damon_session_obj = None
    page.license_user = _Var(user)
    page.license_password = _Var(password)
    page.license_result = _Var('')
    page.status = _Var('')
    page.license_button = MagicMock()
    page.damon_button = MagicMock()
    page.frame = MagicMock()
    page.executor = SimpleNamespace(submit=_immediate)
    return page


class ConnectionLicenseUiTests(unittest.TestCase):
    def require_client(self):
        if connection_ui.farmex_auth_client is None:
            self.skipTest('cryptography yok; farmex_auth_client yuklenemedi')

    def test_damon_login_success(self):
        self.require_client()
        if connection_ui.damon_session is None:
            self.skipTest('damon_session yuklenemedi')
        page = make_page()
        fake_session = object()
        with patch.object(connection_ui.damon_session, 'establish_session',
                          return_value=(fake_session, 0x0C, bytes(4463))) as est:
            page.damon_login()
            est.assert_called_once_with('kullanici-1', 'sifre123')
        page.damon_poll()
        self.assertIs(page.damon_session_obj, fake_session)
        self.assertIn('4463', page.license_result.value)
        self.assertEqual(page.license_password.value, '')
        self.assertIsNone(page.damon_pending)

    def test_damon_login_failure(self):
        self.require_client()
        if connection_ui.damon_session is None:
            self.skipTest('damon_session yuklenemedi')
        page = make_page()
        with patch.object(connection_ui.damon_session, 'establish_session',
                          return_value=(None, 5, b"")):
            page.damon_login()
        page.damon_poll()
        self.assertIsNone(page.damon_session_obj)
        self.assertIn('Baglanti Hatasi', page.license_result.value)
        self.assertEqual(page.license_password.value, '')

    def test_license_login_success(self):
        self.require_client()
        auth = connection_ui.farmex_auth_client
        page = make_page()
        expected = auth.AuthResult(
            status=auth.STATUS_OK, session_key=b'K' * 32,
            field_dword=42, field_word=7)
        with patch.object(auth, 'login', return_value=expected) as login:
            page.license_login()
            login.assert_called_once_with('kullanici-1', 'sifre123')
        page.license_poll()
        self.assertIn('Giris Basarili', page.license_result.value)
        self.assertIn('Alan(dword)=42 Alan(word)=7', page.license_result.value)
        self.assertNotIn((b'K' * 32).hex(), page.license_result.value)
        self.assertEqual(page.license_session_key, b'K' * 32)
        self.assertIs(page.license_auth_result, expected)
        self.assertEqual(page.status.value, 'Lisans oturumu hazır')
        self.assertEqual(page.license_password.value, '')
        self.assertIsNone(page.license_pending)
        self.assertEqual(page.license_button.state.call_args[0][0], ['!disabled'])

    def test_license_login_failure_message(self):
        self.require_client()
        auth = connection_ui.farmex_auth_client
        page = make_page()
        failed = auth.AuthResult(status=7, error_byte=0x67)
        with patch.object(auth, 'login', return_value=failed):
            page.license_login()
        page.license_poll()
        self.assertIn('Sifre Hatali', page.license_result.value)
        self.assertIn('0x67', page.license_result.value)
        self.assertIsNone(page.license_session_key)
        self.assertIsNone(page.license_auth_result)
        self.assertEqual(page.license_password.value, '')
        self.assertEqual(page.status.value, 'Lisans girişi başarısız')

    def test_license_login_ignored_while_pending(self):
        page = make_page()
        page.license_pending = Future()
        page.executor = SimpleNamespace(submit=MagicMock())
        page.license_login()
        page.executor.submit.assert_not_called()
        page.license_button.state.assert_not_called()

    def test_license_login_exception(self):
        self.require_client()
        auth = connection_ui.farmex_auth_client
        page = make_page()
        with patch.object(auth, 'login', side_effect=RuntimeError('boom')):
            page.license_login()
        page.license_poll()
        self.assertIn('tamamlanamadı: boom', page.license_result.value)
        self.assertIsNone(page.license_session_key)
        self.assertEqual(page.license_password.value, '')
        self.assertIsNone(page.license_pending)

    def test_license_login_without_client_returns_status_5(self):
        page = make_page()
        with patch.object(connection_ui, 'farmex_auth_client', None):
            self.assertEqual(connection_ui._license_status_message(5),
                             'Baglanti Hatasi')
            page.license_login()
        page.license_poll()
        self.assertIn('Baglanti Hatasi', page.license_result.value)
        self.assertIsNone(page.license_session_key)
        self.assertEqual(page.license_password.value, '')


if __name__ == '__main__':
    unittest.main()
