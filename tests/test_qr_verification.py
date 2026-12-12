import unittest
import sys
import types
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
integration_pkg = types.ModuleType('integration')
integration_pkg.__path__ = [str(ROOT / 'integration')]
crm_pkg = types.ModuleType('integration.crm')
crm_pkg.__path__ = [str(ROOT / 'integration' / 'crm')]
sys.modules.setdefault('integration', integration_pkg)
sys.modules.setdefault('integration.crm', crm_pkg)

from integration.crm.qr_verification import (
    build_envelope_payload,
    build_legacy_hash_url,
    build_verification_url,
    decode_payload,
    encode_payload,
)


class QrVerificationTests(unittest.TestCase):
    def test_payload_encoding_round_trips_unicode_without_standard_base64_chars(self):
        payload = {
            'id': 'ENV-42',
            'beneficiaire': 'Élodie Dupont',
            'sigs': [{'n': 'Gérant DATA FORMA', 'd': '02/07/2026 à 10:15'}],
        }

        encoded = encode_payload(payload)

        self.assertNotRegex(encoded, r'[+/=]')
        self.assertEqual(decode_payload(encoded), payload)

    def test_build_verification_url_uses_id_mode_and_rejects_missing_id(self):
        url = build_verification_url('https://verifsign.example/verify', {'id': 'A B/42'})

        self.assertEqual(urlparse(url).scheme, 'https')
        self.assertEqual(urlparse(url).netloc, 'verifsign.example')
        self.assertEqual(urlparse(url).path, '/verify/')
        self.assertEqual(unquote(urlparse(url).query), 'id=A B/42')

        with self.assertRaisesRegex(ValueError, 'data.id requis'):
            build_verification_url('https://verifsign.example/verify', {})

    def test_build_legacy_hash_url_embeds_decodable_current_crm_payload(self):
        url = build_legacy_hash_url(
            'https://verifsign.example/verify',
            'ENV123',
            'JEAN DUPONT',
            'DATA FORMA',
            [{'n': 'Direction', 'd': '02/07/2026 à 10:15'}],
            '02/07/2026 à 14:30',
        )

        parsed = urlparse(url)
        self.assertEqual(parsed.geturl().split('#', 1)[0], 'https://verifsign.example/verify/')
        self.assertEqual(
            decode_payload(parsed.fragment.removeprefix('d=')),
            {
                'env': 'ENV123',
                'stag': 'JEAN DUPONT',
                'org': 'DATA FORMA',
                'sigs': [{'n': 'Direction', 'd': '02/07/2026 à 10:15'}],
                'seal': '02/07/2026 à 14:30',
            },
        )

    def test_build_envelope_payload_maps_snake_and_camel_case_aliases(self):
        payload = build_envelope_payload({
            'envelope_id': 'ENV456',
            'organisme': 'DATA FORMA',
            'intitule_document': 'Attestation finale',
            'status': 'Terminé',
            'stagiaire': 'MARIE MARTIN',
            'cree_le': '2026-07-01',
            'hash_pdf': 'deadbeef',
            'signataires': [
                {
                    'name': 'Direction',
                    'role': 'Gérant',
                    'email': 'direction@example.test',
                    'ip': '203.0.113.10',
                    'signe_le': '02/07/2026 à 10:15',
                },
            ],
        })

        self.assertEqual(payload, {
            'id': 'ENV456',
            'org': 'DATA FORMA',
            'doc': 'Attestation finale',
            'statut': 'Terminé',
            'beneficiaire': 'MARIE MARTIN',
            'creeLe': '2026-07-01',
            'sha': 'deadbeef',
            'sigs': [
                {
                    'n': 'Direction',
                    'r': 'Gérant',
                    'd': '02/07/2026 à 10:15',
                    'e': 'direction@example.test',
                    'ip': '203.0.113.10',
                },
            ],
        })


if __name__ == '__main__':
    unittest.main()
