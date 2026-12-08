import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from integration.crm.signature_service import SignatureService


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def seed_crm_tables(db_path):
    conn = connect(db_path)
    try:
        conn.execute(
            'CREATE TABLE organismes (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, gerant TEXT)'
        )
        conn.execute(
            '''
            CREATE TABLE dossiers (
                id INTEGER PRIMARY KEY,
                organisme_id INTEGER NOT NULL,
                titre_formation TEXT,
                participant TEXT
            )
            '''
        )
        conn.execute(
            'INSERT INTO organismes (id, nom, gerant) VALUES (1, ?, ?)',
            ('DATA FORMA', 'Direction'),
        )
        conn.execute(
            '''
            INSERT INTO dossiers (id, organisme_id, titre_formation, participant)
            VALUES (10, 1, ?, ?)
            ''',
            ('Convention de stage', 'BAPTISTE BLETEAU'),
        )
        conn.commit()
    finally:
        conn.close()


class SignatureServiceTests(unittest.TestCase):
    def make_service(self, tmpdir):
        db_path = os.path.join(tmpdir, 'crm.sqlite')
        seed_crm_tables(db_path)
        return SignatureService(
            get_db=lambda: connect(db_path),
            output_folder=os.path.join(tmpdir, 'output'),
            verif_base_url='https://verifsign.example/code-qr/',
            format_date_fr=lambda value: f'fr:{value}',
            code_qr_data_dir=os.path.join(tmpdir, 'exports'),
        )

    def test_create_records_initial_signatures_and_blocks_duplicate_active_envelope(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.make_service(tmpdir)

            with patch('integration.crm.signature_service.generate_envelope_id', return_value='ENV123'):
                created = service.create_for_dossier(
                    10,
                    signataires_initiaux=[
                        {'nom': 'Unsigned Person'},
                        {
                            'name': 'Jane Manager',
                            'role': 'Direction',
                            'email': 'jane@example.invalid',
                            'ip': '203.0.113.10',
                            'signed': True,
                        },
                    ],
                )

            self.assertEqual(created, {
                'envelope_id': 'ENV123',
                'dossier_id': 10,
                'statut': 'En cours',
            })
            payload = service.get_payload('ENV123')
            self.assertEqual(payload['id'], 'ENV123')
            self.assertEqual(payload['org'], 'DATA FORMA')
            self.assertEqual(payload['doc'], 'Convention de stage')
            self.assertEqual(payload['beneficiaire'], 'BAPTISTE BLETEAU')
            self.assertEqual(len(payload['sigs']), 1)
            self.assertEqual(payload['sigs'][0]['n'], 'Jane Manager')

            with self.assertRaisesRegex(ValueError, 'Enveloppe active déjà'):
                service.create_for_dossier(10)

    def test_seal_computes_pdf_hash_exports_payload_and_rejects_late_signature(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.make_service(tmpdir)
            pdf_path = os.path.join(tmpdir, 'attestation.pdf')
            pdf_bytes = b'pdf bytes for deterministic sha'
            with open(pdf_path, 'wb') as f:
                f.write(pdf_bytes)

            with patch('integration.crm.signature_service.generate_envelope_id', return_value='ENV999'):
                service.create_for_dossier(10)
            service.record_signature(
                'ENV999',
                nom='Jane Manager',
                role='Direction',
                email='jane@example.invalid',
                ip='203.0.113.10',
                signe_le='02/07/2026 à 10:15',
            )

            with patch('integration.crm.signature_service.format_signe_le', return_value='03/07/2026 à 09:00'):
                sealed = service.seal_envelope('ENV999', pdf_path=pdf_path)

            expected_hash = hashlib.sha256(pdf_bytes).hexdigest()
            self.assertEqual(sealed, {
                'envelope_id': 'ENV999',
                'statut': 'Terminé',
                'hash_pdf': expected_hash,
            })

            export_path = os.path.join(tmpdir, 'exports', 'ENV999.json')
            with open(export_path, encoding='utf-8') as f:
                exported = json.load(f)
            self.assertEqual(exported['statut'], 'Terminé')
            self.assertEqual(exported['sha'], expected_hash)
            self.assertEqual(exported['sigs'][0]['d'], '02/07/2026 à 10:15')

            with self.assertRaisesRegex(ValueError, 'Enveloppe déjà scellée'):
                service.record_signature('ENV999', nom='Late Signer')


if __name__ == '__main__':
    unittest.main()
