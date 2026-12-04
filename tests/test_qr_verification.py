import hashlib
import json
import sqlite3
import sys
import tempfile
import types
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CRM_DIR = ROOT / 'integration' / 'crm'


def load_crm_module(name):
    module_name = f'integration.crm.{name}'
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = spec_from_file_location(module_name, CRM_DIR / f'{name}.py')
    module = module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# Avoid importing integration.crm.__init__, which pulls in Flask-only blueprint code.
integration_pkg = types.ModuleType('integration')
integration_pkg.__path__ = [str(ROOT / 'integration')]
sys.modules.setdefault('integration', integration_pkg)
crm_pkg = types.ModuleType('integration.crm')
crm_pkg.__path__ = [str(CRM_DIR)]
sys.modules.setdefault('integration.crm', crm_pkg)

qr_verification = load_crm_module('qr_verification')
signature_service = load_crm_module('signature_service')

build_envelope_payload = qr_verification.build_envelope_payload
build_legacy_hash_url = qr_verification.build_legacy_hash_url
build_verification_url = qr_verification.build_verification_url
decode_payload = qr_verification.decode_payload
encode_payload = qr_verification.encode_payload
SignatureService = signature_service.SignatureService


class QrVerificationTests(unittest.TestCase):
    def test_encode_decode_payload_preserves_unicode(self):
        payload = {
            'id': 'A7B7434617A74',
            'org': 'DATA FORMA',
            'beneficiaire': 'Baptiste Bléteau',
            'sigs': [{'n': 'Zoë Martin', 'r': 'Gérant', 'd': '11/05/2026 à 15:02'}],
        }

        encoded = encode_payload(payload)

        self.assertRegex(encoded, r'^[A-Za-z0-9_-]+$')
        self.assertEqual(decode_payload(encoded), payload)

    def test_build_verification_url_uses_stable_trailing_slash(self):
        self.assertEqual(
            build_verification_url('https://verifsign.github.io/code-qr', {'id': 'ENV-123'}),
            'https://verifsign.github.io/code-qr/?id=ENV-123',
        )

    def test_build_legacy_hash_url_embeds_current_crm_fields(self):
        url = build_legacy_hash_url(
            'https://verifsign.github.io/code-qr/',
            'ENV-123',
            'Baptiste Bleteau',
            'DATA FORMA',
            [{'n': 'Marie Dupont', 'r': 'Responsable', 'd': '11/05/2026 à 15:02'}],
            '12/05/2026 à 09:30',
        )

        self.assertTrue(url.startswith('https://verifsign.github.io/code-qr/#d='))
        self.assertEqual(
            decode_payload(url.split('#d=', 1)[1]),
            {
                'env': 'ENV-123',
                'stag': 'Baptiste Bleteau',
                'org': 'DATA FORMA',
                'sigs': [{'n': 'Marie Dupont', 'r': 'Responsable', 'd': '11/05/2026 à 15:02'}],
                'seal': '12/05/2026 à 09:30',
            },
        )

    def test_build_envelope_payload_maps_crm_aliases_and_omits_empty_hash(self):
        payload = build_envelope_payload({
            'envelope_id': 'ENV-123',
            'organisme': 'DATA FORMA',
            'intitule_document': 'Attestation de formation',
            'status': 'Terminé',
            'stagiaire': 'Baptiste Bleteau',
            'cree_le': '2026-05-11',
            'hash_pdf': None,
            'signataires': [{
                'nom': 'Marie Dupont',
                'role': 'Gérante',
                'signe_le': '11/05/2026 à 15:02',
                'email': 'marie@example.test',
                'ip': '127.0.0.1',
            }],
        })

        self.assertEqual(payload, {
            'id': 'ENV-123',
            'org': 'DATA FORMA',
            'doc': 'Attestation de formation',
            'statut': 'Terminé',
            'beneficiaire': 'Baptiste Bleteau',
            'creeLe': '2026-05-11',
            'sigs': [{
                'n': 'Marie Dupont',
                'r': 'Gérante',
                'd': '11/05/2026 à 15:02',
                'e': 'marie@example.test',
                'ip': '127.0.0.1',
            }],
        })


class SignatureServiceTests(unittest.TestCase):
    def make_get_db(self, db_path):
        def get_db():
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            return conn

        return get_db

    def seed_crm_tables(self, get_db):
        conn = get_db()
        try:
            conn.executescript('''
                CREATE TABLE organismes (
                    id INTEGER PRIMARY KEY,
                    nom TEXT NOT NULL,
                    gerant TEXT
                );
                CREATE TABLE dossiers (
                    id INTEGER PRIMARY KEY,
                    organisme_id INTEGER NOT NULL,
                    participant TEXT NOT NULL,
                    titre_formation TEXT
                );
            ''')
            conn.execute(
                'INSERT INTO organismes (id, nom, gerant) VALUES (?, ?, ?)',
                (1, 'DATA FORMA', 'Mme Responsable'),
            )
            conn.execute(
                'INSERT INTO dossiers (id, organisme_id, participant, titre_formation) VALUES (?, ?, ?, ?)',
                (7, 1, 'Baptiste Bleteau', 'Attestation de formation'),
            )
            conn.commit()
        finally:
            conn.close()

    def test_signature_service_signs_seals_exports_and_rejects_late_signatures(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            get_db = self.make_get_db(tmp_path / 'crm.sqlite')
            self.seed_crm_tables(get_db)

            export_dir = tmp_path / 'exports'
            service = SignatureService(
                get_db,
                str(tmp_path / 'output'),
                'https://verifsign.github.io/code-qr/',
                format_date_fr=lambda value: f'FR:{value}',
                code_qr_data_dir=str(export_dir),
            )

            created = service.create_for_dossier(
                7,
                intitule_document='Attestation finale',
                signataires_initiaux=[{'nom': 'Draft Signer', 'signed': False}],
            )
            envelope_id = created['envelope_id']

            with self.assertRaisesRegex(ValueError, 'active'):
                service.create_for_dossier(7)

            service.record_signature(
                envelope_id,
                nom='Marie Dupont',
                role='Responsable',
                email='marie@example.test',
                ip='192.0.2.1',
                signe_le='11/05/2026 à 15:02',
            )

            pdf_path = tmp_path / 'attestation.pdf'
            pdf_bytes = b'attestation-content'
            pdf_path.write_bytes(pdf_bytes)
            expected_hash = hashlib.sha256(pdf_bytes).hexdigest()

            sealed = service.seal_envelope(envelope_id, pdf_path=str(pdf_path))

            self.assertEqual(sealed['statut'], 'Terminé')
            self.assertEqual(sealed['hash_pdf'], expected_hash)
            with self.assertRaisesRegex(ValueError, 'déjà scellée'):
                service.record_signature(envelope_id, nom='Late Signer')

            exported = json.loads((export_dir / f'{envelope_id}.json').read_text(encoding='utf-8'))
            self.assertEqual(exported['id'], envelope_id)
            self.assertEqual(exported['org'], 'DATA FORMA')
            self.assertEqual(exported['doc'], 'Attestation finale')
            self.assertEqual(exported['statut'], 'Terminé')
            self.assertEqual(exported['beneficiaire'], 'Baptiste Bleteau')
            self.assertEqual(exported['sha'], expected_hash)
            self.assertEqual(exported['sigs'], [{
                'n': 'Marie Dupont',
                'r': 'Responsable',
                'd': '11/05/2026 à 15:02',
                'e': 'marie@example.test',
                'ip': '192.0.2.1',
            }])
            self.assertRegex(exported['creeLe'], r'^FR:\d{4}-\d{2}-\d{2}$')


if __name__ == '__main__':
    unittest.main()
