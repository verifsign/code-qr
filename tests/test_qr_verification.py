import unittest
import importlib.util
from pathlib import Path
from urllib.parse import urlparse

MODULE_PATH = Path(__file__).resolve().parents[1] / 'integration' / 'crm' / 'qr_verification.py'
SPEC = importlib.util.spec_from_file_location('qr_verification', MODULE_PATH)
qr_verification = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qr_verification)

build_envelope_payload = qr_verification.build_envelope_payload
build_legacy_hash_url = qr_verification.build_legacy_hash_url
build_verification_url = qr_verification.build_verification_url
decode_payload = qr_verification.decode_payload
encode_payload = qr_verification.encode_payload


class QrVerificationTests(unittest.TestCase):
    def test_payload_encoding_round_trips_url_safe_utf8_json(self):
        payload = {
            'id': 'ENV-123',
            'beneficiaire': 'Baptiste Bl\u00e9teau',
            'sigs': [{'n': 'DATA FORMA', 'r': 'G\u00e9rant'}],
        }

        encoded = encode_payload(payload)

        self.assertNotRegex(encoded, r'[+/=]')
        self.assertEqual(decode_payload(encoded), payload)

    def test_build_verification_url_supports_hash_and_id_modes(self):
        payload = {'id': 'ENV-42', 'org': 'DATA FORMA'}

        self.assertEqual(
            build_verification_url('https://verify.example.com/verify/', payload),
            'https://verify.example.com/verify/?id=ENV-42',
        )

        hash_url = build_verification_url(
            'https://verify.example.com/verify',
            payload,
            mode='hash',
        )
        self.assertTrue(hash_url.startswith('https://verify.example.com/verify/#d='))
        self.assertEqual(decode_payload(urlparse(hash_url).fragment[2:]), payload)

        with self.assertRaisesRegex(ValueError, 'data.id'):
            build_verification_url('https://verify.example.com/verify', {})

    def test_legacy_hash_url_preserves_crm_env_stag_and_seal_fields(self):
        url = build_legacy_hash_url(
            'https://verify.example.com/verify',
            'ENV-LEGACY-42',
            'Baptiste Bleteau',
            'DATA FORMA',
            [{'n': 'SITBON RICHARD', 'r': 'Gerant'}],
            seal='11/05/2026 a 15:05',
        )

        payload = decode_payload(urlparse(url).fragment[2:])

        self.assertEqual(payload, {
            'env': 'ENV-LEGACY-42',
            'stag': 'Baptiste Bleteau',
            'org': 'DATA FORMA',
            'sigs': [{'n': 'SITBON RICHARD', 'r': 'Gerant'}],
            'seal': '11/05/2026 a 15:05',
        })

    def test_build_envelope_payload_maps_crm_aliases_and_drops_empty_hash(self):
        payload = build_envelope_payload({
            'envelope_id': 'ENV-ALIAS-7',
            'organisme': 'DATA FORMA',
            'intitule_document': 'Contrat',
            'status': 'En cours',
            'trainee': 'Baptiste Bleteau',
            'createdAt': '2026-05-11',
            'hash_pdf': None,
            'signataires': [
                {
                    'name': 'SITBON RICHARD',
                    'role': 'Gerant',
                    'signedAt': '11/05/2026 a 15:02',
                    'email': 'gerant@example.test',
                    'ip': '203.0.113.10',
                },
                {
                    'n': 'BAPTISTE BLETEAU',
                    'r': 'Stagiaire',
                    'd': '11/05/2026 a 15:04',
                    'e': 'stagiaire@example.test',
                },
            ],
        })

        self.assertEqual(payload, {
            'id': 'ENV-ALIAS-7',
            'org': 'DATA FORMA',
            'doc': 'Contrat',
            'statut': 'En cours',
            'beneficiaire': 'Baptiste Bleteau',
            'creeLe': '2026-05-11',
            'sigs': [
                {
                    'n': 'SITBON RICHARD',
                    'r': 'Gerant',
                    'd': '11/05/2026 a 15:02',
                    'e': 'gerant@example.test',
                    'ip': '203.0.113.10',
                },
                {
                    'n': 'BAPTISTE BLETEAU',
                    'r': 'Stagiaire',
                    'd': '11/05/2026 a 15:04',
                    'e': 'stagiaire@example.test',
                    'ip': None,
                },
            ],
        })


if __name__ == '__main__':
    unittest.main()
