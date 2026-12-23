"""Run with: python -m unittest discover tests

Exercises the real routes with the database, network and config.json faked.
"""
import importlib
import io
import json
import os
import sys
import unittest
from unittest import mock

from flask import Flask

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CONFIG = {'xKey': 'server-key', 'lbendpoint': 'x1.cardknox.com',
          'allowed_lbendpoints': ['extra.example.com']}
FAKED = ['models.user_settings', 'models.apiconnector', 'models.databaselog',
         'models.handleRecaptcha', 'models.invoiceDB']
BAD_HOSTS = ['evil.example', 'x1.cardknox.com.evil.example', 'evilcardknox.com',
             'other.cardknox.com', 'x1.cardknox.com@evil.example',
             'evil.example/x1.cardknox.com', 'evil.example#x1.cardknox.com',
             'x1.cardknox.com:8443', '127.0.0.1', {'a': 'b'}, ['x1.cardknox.com'], 5]


class GatewayEndpointTest(unittest.TestCase):
    def setUp(self):
        fakes = {name: mock.MagicMock() for name in FAKED}
        for name in ('routes.settings', 'routes.cardknox_transactions'):
            sys.modules.pop(name, None)
        patcher = mock.patch.dict(sys.modules, fakes)
        patcher.start()
        self.addCleanup(patcher.stop)
        with mock.patch('builtins.open', lambda *a, **k: io.StringIO(json.dumps(CONFIG))):
            settings = importlib.import_module('routes.settings')
            transactions = importlib.import_module('routes.cardknox_transactions')

        self.users = settings.users_collection
        self.manager = transactions.UserSettingsManager
        self.send = transactions.send_api_request
        self.send.return_value = {'xResult': 'A'}
        self.log = transactions.add_item_to_database

        app = Flask(__name__)
        app.secret_key = 'test'
        app.register_blueprint(settings.settings_bp)
        app.register_blueprint(transactions.cardknox_transactions_bp)
        self.client = app.test_client()
        with self.client.session_transaction() as s:
            s['username'] = 'user'

    def void(self, **settings):
        self.manager.return_value.user_settings = settings
        return self.client.post('/sendtocardknox', json={'tranzType': 'void', 'refnum': '1'})

    def test_save_rejects_unknown_hosts(self):
        for host in BAD_HOSTS:
            with self.subTest(host=host):
                r = self.client.post('/save_settings', json={'lbendpoint': host})
                self.assertEqual(r.status_code, 400)
        self.users.update_one.assert_not_called()

    def test_save_normalizes_allowed_host(self):
        r = self.client.post('/save_settings', json={'lbendpoint': ' X2.Cardknox.com '})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.users.update_one.call_args[0][1],
                         {'$set': {'lbendpoint': 'x2.cardknox.com'}})

    def test_save_without_endpoint_still_works(self):
        for body in ({'phone': '1'}, {'lbendpoint': ''}):
            self.assertEqual(self.client.post('/save_settings', json=body).status_code, 200)

    def test_key_never_sent_to_previously_saved_bad_host(self):
        for host in BAD_HOSTS:
            with self.subTest(host=host):
                self.assertEqual(self.void(lbendpoint=host).status_code, 400)
        self.send.assert_not_called()
        self.log.assert_not_called()

    def test_transactions_use_allowed_or_default_host(self):
        for saved, expected in ((None, 'x1.cardknox.com'), ('', 'x1.cardknox.com'),
                                ('b1.cardknox.com', 'b1.cardknox.com'),
                                ('extra.example.com', 'extra.example.com')):
            with self.subTest(saved=saved):
                self.void(lbendpoint=saved)
                self.assertEqual(self.send.call_args.kwargs['url'], f'https://{expected}/gatewayjson')

    def test_key_not_returned_to_browser(self):
        for settings in ({}, {'key': 'user-key'}):
            r = self.void(command='cc:sale', **settings)
            self.assertEqual(r.get_json()['ckRequest'], {'xCommand': 'cc:voidrefund'})
            self.assertEqual(self.send.call_args.kwargs['jsonBody']['xkey'],
                             settings.get('key', 'server-key'))
            self.assertNotIn('-key', r.get_data(as_text=True))

    def test_device_calls_ignore_saved_endpoint(self):
        self.manager.return_value.user_settings = {
            'lbendpoint': 'evil.example', 'deviceSerialNumber': '1',
            'deviceMake': 'm', 'deviceFriendlyName': 'f'}
        self.client.post('/sendtocardknox', json={'tranzType': 'createdevice'})
        self.assertEqual(self.send.call_args.kwargs['url'], 'https://device.cardknox.com/v1/device')


if __name__ == '__main__':
    unittest.main()
