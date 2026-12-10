import hashlib
import importlib.util
import json
import sqlite3
import sys
import tempfile
import types
import unittest
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRM_DIR = REPO_ROOT / 'integration' / 'crm'

integration_pkg = types.ModuleType('integration')
integration_pkg.__path__ = [str(REPO_ROOT / 'integration')]
crm_pkg = types.ModuleType('integration.crm')
crm_pkg.__path__ = [str(CRM_DIR)]
sys.modules.setdefault('integration', integration_pkg)
sys.modules['integration.crm'] = crm_pkg

SPEC = importlib.util.spec_from_file_location(
    'integration.crm.signature_service',
    CRM_DIR / 'signature_service.py',
)
signature_module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = signature_module
SPEC.loader.exec_module(signature_module)

SignatureService = signature_module.SignatureService


class FrozenDateTime:
    @classmethod
    def now(cls):
        return datetime(2026, 5, 11, 15, 5)


class SignatureServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db_path = self.root / 'crm.sqlite'
        self.output_dir = self.root / 'qr'
        self.data_dir = self.root / 'envelopes'

        self._old_generate_envelope_id = signature_module.generate_envelope_id
        self._old_format_signe_le = signature_module.format_signe_le
        self._old_datetime = signature_module.datetime
        signature_module.generate_envelope_id = lambda: 'ENVTEST123'
        signature_module.format_signe_le = lambda dt=None: '11/05/2026 a 15:05'
        signature_module.datetime = FrozenDateTime

        self._seed_crm()

    def tearDown(self):
        signature_module.generate_envelope_id = self._old_generate_envelope_id
        signature_module.format_signe_le = self._old_format_signe_le
        signature_module.datetime = self._old_datetime
        self.tmp.cleanup()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _seed_crm(self):
        conn = self._connect()
        try:
            conn.executescript(
                '''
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
                '''
            )
            conn.execute(
                'INSERT INTO organismes (id, nom, gerant) VALUES (?, ?, ?)',
                (7, 'DATA FORMA', 'SITBON RICHARD'),
            )
            conn.execute(
                '''
                INSERT INTO dossiers (id, organisme_id, participant, titre_formation)
                VALUES (?, ?, ?, ?)
                ''',
                (42, 7, 'Baptiste Bleteau', 'Attestation de formation'),
            )
            conn.commit()
        finally:
            conn.close()

    def _service(self):
        return SignatureService(
            self._connect,
            str(self.output_dir),
            'https://verify.example.com/verify',
            code_qr_data_dir=str(self.data_dir),
        )

    def test_signature_envelope_lifecycle_exports_verifiable_payload(self):
        service = self._service()

        created = service.create_for_dossier(42)

        self.assertEqual(created, {
            'envelope_id': 'ENVTEST123',
            'dossier_id': 42,
            'statut': 'En cours',
        })
        with self.assertRaisesRegex(ValueError, 'Enveloppe active'):
            service.create_for_dossier(42)

        recorded = service.record_signature(
            'ENVTEST123',
            'SITBON RICHARD',
            role='Gerant',
            email='gerant@example.test',
            ip='203.0.113.10',
        )
        self.assertEqual(recorded, {
            'envelope_id': 'ENVTEST123',
            'nom': 'SITBON RICHARD',
            'signe_le': '11/05/2026 a 15:05',
        })

        pdf_path = self.root / 'attestation.pdf'
        pdf_bytes = b'contract bytes for hash coverage'
        pdf_path.write_bytes(pdf_bytes)

        sealed = service.seal_envelope('ENVTEST123', str(pdf_path))
        expected_hash = hashlib.sha256(pdf_bytes).hexdigest()

        self.assertEqual(sealed, {
            'envelope_id': 'ENVTEST123',
            'statut': 'Termin\u00e9',
            'hash_pdf': expected_hash,
        })

        payload = service.get_payload('ENVTEST123')
        self.assertEqual(payload, {
            'id': 'ENVTEST123',
            'org': 'DATA FORMA',
            'doc': 'Attestation de formation',
            'statut': 'Termin\u00e9',
            'beneficiaire': 'Baptiste Bleteau',
            'creeLe': '2026-05-11',
            'sha': expected_hash,
            'sigs': [{
                'n': 'SITBON RICHARD',
                'r': 'Gerant',
                'd': '11/05/2026 a 15:05',
                'e': 'gerant@example.test',
                'ip': '203.0.113.10',
            }],
        })

        exported = self.data_dir / 'ENVTEST123.json'
        self.assertEqual(json.loads(exported.read_text(encoding='utf-8')), payload)


if __name__ == '__main__':
    unittest.main()
