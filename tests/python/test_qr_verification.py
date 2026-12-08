import unittest
from urllib.parse import unquote, urlparse

from integration.crm.qr_verification import (
    build_envelope_payload,
    build_legacy_hash_url,
    build_verification_url,
    decode_payload,
    encode_payload,
)


class QrVerificationTests(unittest.TestCase):
    def test_payload_encoding_round_trips_unicode_without_padding(self):
        payload = {
            'id': 'ENV-123',
            'beneficiaire': 'Élodie & François',
            'sigs': [{'n': 'Gérant', 'd': '02/07/2026 à 10:15'}],
        }

        encoded = encode_payload(payload)

        self.assertRegex(encoded, r'^[A-Za-z0-9_-]+$')
        self.assertNotIn('=', encoded)
        self.assertEqual(decode_payload(encoded), payload)

    def test_build_verification_url_requires_id_for_short_mode(self):
        self.assertEqual(
            build_verification_url('https://verifsign.example/code-qr', {'id': 'A B'}),
            'https://verifsign.example/code-qr/?id=A B',
        )
        with self.assertRaisesRegex(ValueError, 'data.id requis'):
            build_verification_url('https://verifsign.example/code-qr', {})

    def test_crm_aliases_map_into_stable_envelope_fields(self):
        payload = build_envelope_payload({
            'envelope_id': 'ALIAS-42',
            'organisme': 'DATA FORMA',
            'intitule_document': 'Convention',
            'status': 'En cours',
            'stagiaire': 'JEAN DUPONT',
            'createdAt': '2026-07-01',
            'sha256': 'deadbeef',
            'signataires': [
                {
                    'name': 'Jane Manager',
                    'role': 'Direction',
                    'signedAt': '02/07/2026 à 10:15',
                    'email': 'jane@example.invalid',
                    'ip': '203.0.113.10',
                },
            ],
        })

        self.assertEqual(payload, {
            'id': 'ALIAS-42',
            'org': 'DATA FORMA',
            'doc': 'Convention',
            'statut': 'En cours',
            'beneficiaire': 'JEAN DUPONT',
            'creeLe': '2026-07-01',
            'sha': 'deadbeef',
            'sigs': [
                {
                    'n': 'Jane Manager',
                    'r': 'Direction',
                    'd': '02/07/2026 à 10:15',
                    'e': 'jane@example.invalid',
                    'ip': '203.0.113.10',
                },
            ],
        })

    def test_legacy_hash_url_embeds_current_crm_fields(self):
        url = build_legacy_hash_url(
            'https://verifsign.example/code-qr/',
            'ENV-LEGACY',
            'BAPTISTE BLETEAU',
            'DATA FORMA',
            [{'n': 'Direction', 'r': 'Gérant'}],
            '12/05/2026 à 09:30',
        )
        encoded = urlparse(url).fragment.removeprefix('d=')

        self.assertEqual(url.split('#d=', 1)[0], 'https://verifsign.example/code-qr/')
        self.assertEqual(decode_payload(unquote(encoded)), {
            'env': 'ENV-LEGACY',
            'stag': 'BAPTISTE BLETEAU',
            'org': 'DATA FORMA',
            'sigs': [{'n': 'Direction', 'r': 'Gérant'}],
            'seal': '12/05/2026 à 09:30',
        })


if __name__ == '__main__':
    unittest.main()
