import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
integration_pkg = types.ModuleType('integration')
integration_pkg.__path__ = [str(ROOT / 'integration')]
crm_pkg = types.ModuleType('integration.crm')
crm_pkg.__path__ = [str(ROOT / 'integration' / 'crm')]
sys.modules.setdefault('integration', integration_pkg)
sys.modules.setdefault('integration.crm', crm_pkg)

import integration.crm.signature_service as signature_service
from integration.crm.signature_service import SignatureService


class SignatureServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, 'crm.sqlite')
        self.output_dir = os.path.join(self.tmp.name, 'output')
        self.data_dir = os.path.join(self.tmp.name, 'envelopes')
        self._old_generate_envelope_id = signature_service.generate_envelope_id
        self._ids = iter(['ENV001', 'ENV002'])
        signature_service.generate_envelope_id = lambda: next(self._ids)

        conn = self._connect()
        try:
            conn.executescript("""
                CREATE TABLE organismes (
                    id INTEGER PRIMARY KEY,
                    nom TEXT NOT NULL,
                    gerant TEXT
                );
                CREATE TABLE dossiers (
                    id INTEGER PRIMARY KEY,
                    organisme_id INTEGER NOT NULL,
                    participant TEXT NOT NULL,
                    titre_formation TEXT,
                    FOREIGN KEY (organisme_id) REFERENCES organismes(id)
                );
            """)
            conn.execute(
                'INSERT INTO organismes (id, nom, gerant) VALUES (?, ?, ?)',
                (1, 'DATA FORMA', 'SITBON RICHARD'),
            )
            conn.execute(
                'INSERT INTO dossiers (id, organisme_id, participant, titre_formation) VALUES (?, ?, ?, ?)',
                (10, 1, 'BAPTISTE BLETEAU', 'Convention de stage'),
            )
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        signature_service.generate_envelope_id = self._old_generate_envelope_id
        self.tmp.cleanup()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _service(self):
        return SignatureService(
            self._connect,
            self.output_dir,
            'https://verifsign.example/verify',
            format_date_fr=lambda value: f'fr:{value}',
            code_qr_data_dir=self.data_dir,
        )

    def test_signature_lifecycle_orders_signers_hashes_pdf_and_exports_payload(self):
        service = self._service()

        created = service.create_for_dossier(
            10,
            signataires_initiaux=[
                {
                    'name': 'SITBON RICHARD',
                    'role': 'Gérant',
                    'email': 'direction@example.test',
                    'signed': True,
                },
                {
                    'name': 'Unsigned Person',
                    'role': 'Observateur',
                },
            ],
        )
        self.assertEqual(created, {
            'envelope_id': 'ENV001',
            'dossier_id': 10,
            'statut': 'En cours',
        })

        service.record_signature(
            'ENV001',
            'BAPTISTE BLETEAU',
            role='Stagiaire',
            email='stagiaire@example.test',
            ip='203.0.113.11',
            signe_le='03/07/2026 à 09:30',
        )

        payload = service.get_payload('ENV001')
        self.assertEqual(payload['id'], 'ENV001')
        self.assertEqual(payload['org'], 'DATA FORMA')
        self.assertEqual(payload['doc'], 'Convention de stage')
        self.assertEqual(payload['statut'], 'En cours')
        self.assertEqual(payload['beneficiaire'], 'BAPTISTE BLETEAU')
        self.assertRegex(payload['creeLe'], r'^fr:\d{4}-\d{2}-\d{2}$')
        self.assertEqual([sig['n'] for sig in payload['sigs']], ['SITBON RICHARD', 'BAPTISTE BLETEAU'])
        self.assertEqual(payload['sigs'][1]['d'], '03/07/2026 à 09:30')

        pdf_path = os.path.join(self.tmp.name, 'attestation.pdf')
        with open(pdf_path, 'wb') as pdf:
            pdf.write(b'signed pdf bytes')

        sealed = service.seal_envelope('ENV001', pdf_path=pdf_path)

        expected_sha = hashlib.sha256(b'signed pdf bytes').hexdigest()
        self.assertEqual(sealed['hash_pdf'], expected_sha)
        self.assertEqual(sealed['statut'], 'Terminé')

        exported_path = os.path.join(self.data_dir, 'ENV001.json')
        with open(exported_path, encoding='utf-8') as exported:
            exported_payload = json.load(exported)

        self.assertEqual(exported_payload['id'], 'ENV001')
        self.assertEqual(exported_payload['sha'], expected_sha)
        self.assertEqual(exported_payload['statut'], 'Terminé')
        self.assertEqual([sig['n'] for sig in exported_payload['sigs']], ['SITBON RICHARD', 'BAPTISTE BLETEAU'])

    def test_create_for_dossier_rejects_duplicate_active_envelope(self):
        service = self._service()
        service.create_for_dossier(10)

        with self.assertRaisesRegex(ValueError, 'Enveloppe active déjà : ENV001'):
            service.create_for_dossier(10)


if __name__ == '__main__':
    unittest.main()
