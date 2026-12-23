"""Run with: python -m unittest discover tests"""
import importlib
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.redact import REDACTED, mask_card_numbers, redact

TEST_PAN = '4111111111111111'  # public test number
RECORD = {
    'userinfo': {'username': 'user', 'key': 'SECRET-user-key', 'useremail': 'SECRET-mail'},
    'method': 'post',
    'url': 'https://x1.cardknox.com/gatewayjson',
    'headers': {'Content-Type': 'application/json', 'Authorization': 'SECRET-header-key'},
    'jsonBody': {'xkey': 'SECRET-server-key', 'xCardnum': TEST_PAN, 'xCvv': 'SECRET-cvv',
                 'xExp': '1230', 'xAmount': '1.00', 'xBillLastName': 'SECRET-name',
                 'xPayload': {'xCommand': 'cc:sale', 'xNewField': 'SECRET-unknown'}},
    'dataFromUser': {'card': TEST_PAN, 'cvv': 'SECRET-cvv', 'invoice': f'inv {TEST_PAN}',
                     'gptoken': 'SECRET-wallet', 'email': ''},
}


class RedactTest(unittest.TestCase):
    def test_sensitive_values_removed_and_useful_ones_kept(self):
        before = json.dumps(RECORD)
        out = redact(RECORD)
        text = json.dumps(out)
        self.assertNotIn('SECRET', text)
        self.assertNotIn(TEST_PAN, text)
        self.assertEqual(out['jsonBody']['xkey'], REDACTED)
        self.assertEqual(out['jsonBody']['xExp'], '1230')
        self.assertEqual(out['jsonBody']['xAmount'], '1.00')
        self.assertEqual(out['jsonBody']['xPayload']['xCommand'], 'cc:sale')
        self.assertEqual(out['dataFromUser']['invoice'], 'inv 411111******1111')
        self.assertEqual(out['dataFromUser']['email'], '')
        self.assertEqual(json.dumps(RECORD), before, 'input must not be modified')

    def test_non_json_response_is_redacted(self):
        self.assertEqual(redact({'apiResponse': 'SECRET text'}), {'apiResponse': REDACTED})

    def test_card_number_masking(self):
        for text, expected in (
                ('4111 1111 1111 1111', '411111******1111'),
                ('4111-1111-1111-1111', '411111******1111'),
                ('ref 10212345678', 'ref 10212345678'),
                ('4111111111111112', '4111111111111112')):  # fails the check digit
            with self.subTest(text=text):
                self.assertEqual(mask_card_numbers(text), expected)
        self.assertEqual(redact({'xInvoice': int(TEST_PAN)}), {'xInvoice': '411111******1111'})

    def test_database_and_log_receive_only_redacted_data(self):
        mongo, mylogs = mock.MagicMock(), mock.MagicMock()
        bson_id = mock.MagicMock()
        fakes = {'pymongo': mongo, 'bson': mock.MagicMock(), 'bson.objectid': bson_id,
                 'models.mylogs': mylogs}
        sys.modules.pop('models.databaselog', None)
        self.addCleanup(sys.modules.pop, 'models.databaselog', None)
        with mock.patch.dict(sys.modules, fakes), \
                mock.patch('builtins.open', lambda *a, **k: io.StringIO('{"client": "x"}')):
            db = importlib.import_module('models.databaselog')
            db.add_item_to_database(RECORD)
            db.update_item_in_database('1', {'apiResponse': {'xResult': 'A', 'xName': 'SECRET',
                                                             'xCardNum': TEST_PAN}})
        collection = mongo.MongoClient.return_value.__getitem__.return_value.__getitem__.return_value
        collection.insert_one.assert_called_once()
        collection.update_one.assert_called_once()
        self.assertEqual(mylogs.add_to_log.call_count, 2)
        written = f'{collection.insert_one.call_args}{collection.update_one.call_args}{mylogs.add_to_log.call_args_list}'
        self.assertNotIn('SECRET', written)
        self.assertNotIn(TEST_PAN, written)
        self.assertIn("'xResult': 'A'", written)


if __name__ == '__main__':
    unittest.main()
