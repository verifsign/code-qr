import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / 'integration' / 'crm' / 'qr_verification.py'
SPEC = spec_from_file_location('qr_verification', MODULE_PATH)
qr_verification = module_from_spec(SPEC)
SPEC.loader.exec_module(qr_verification)

build_legacy_hash_url = qr_verification.build_legacy_hash_url
build_verification_url = qr_verification.build_verification_url


class QrVerificationTests(unittest.TestCase):
    def test_build_verification_url_uses_server_id(self):
        self.assertEqual(
            build_verification_url('https://verifsign.github.io/code-qr', {'id': 'ENV-123'}),
            'https://verifsign.github.io/code-qr/?id=ENV-123',
        )

    def test_hash_mode_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'mode hash non support'):
            build_verification_url('https://verifsign.github.io/code-qr', {'id': 'ENV-123'}, 'hash')

        with self.assertRaisesRegex(ValueError, 'mode hash non support'):
            build_legacy_hash_url(
                'https://verifsign.github.io/code-qr',
                'ENV-123',
                'Stagiaire',
                'Organisme',
                [],
                '12/05/2026',
            )


if __name__ == '__main__':
    unittest.main()
