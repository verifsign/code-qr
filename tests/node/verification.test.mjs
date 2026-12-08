import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildEnvelopePayload,
  buildLegacyHashPayload,
  buildLegacyHashUrl,
  buildVerificationUrl,
  decodePayload,
  encodePayload,
  normalizePayload,
} from '../../lib/verification.mjs';

test('payload encoding round-trips unicode into URL-safe base64', () => {
  const payload = {
    id: 'ENV-123',
    beneficiaire: 'Élodie & François',
    sigs: [{ n: 'Gérant', d: '02/07/2026 à 10:15' }],
  };

  const encoded = encodePayload(payload);

  assert.match(encoded, /^[A-Za-z0-9_-]+$/);
  assert.equal(encoded.includes('='), false);
  assert.deepEqual(decodePayload(encoded), payload);
});

test('legacy CRM hash payloads normalize to the current verification shape', () => {
  const legacy = buildLegacyHashPayload(
    'ENV-LEGACY',
    'BAPTISTE BLETEAU',
    'DATA FORMA',
    [{ n: 'Direction', r: 'Gérant', d: '11/05/2026 à 15:02' }],
    '12/05/2026 à 09:30',
    { doc: 'Attestation', sha: 'abc123' },
  );
  const url = buildLegacyHashUrl('https://verifsign.example/code-qr', legacy);
  const encoded = new URL(url).hash.slice('#d='.length);

  assert.equal(url, 'https://verifsign.example/code-qr/#d=' + encoded);
  assert.deepEqual(normalizePayload(decodePayload(encoded)), {
    id: 'ENV-LEGACY',
    org: 'DATA FORMA',
    beneficiaire: 'BAPTISTE BLETEAU',
    statut: 'Terminé',
    scelleLe: '12/05/2026 à 09:30',
    sigs: [{ n: 'Direction', r: 'Gérant', d: '11/05/2026 à 15:02' }],
    doc: 'Attestation',
    sha: 'abc123',
  });
});

test('CRM aliases map into stable envelope fields and short id URLs', () => {
  const payload = buildEnvelopePayload({
    envelopeId: 'ALIAS-42',
    organisme: 'DATA FORMA',
    intituleDocument: 'Convention',
    status: 'En cours',
    stagiaire: 'JEAN DUPONT',
    createdAt: '2026-07-01',
    sha256: 'deadbeef',
    signataires: [
      {
        name: 'Jane Manager',
        role: 'Direction',
        signedAt: '02/07/2026 à 10:15',
        email: 'jane@example.invalid',
        ip: '203.0.113.10',
      },
    ],
  });

  assert.deepEqual(payload, {
    id: 'ALIAS-42',
    org: 'DATA FORMA',
    doc: 'Convention',
    statut: 'En cours',
    beneficiaire: 'JEAN DUPONT',
    creeLe: '2026-07-01',
    sha: 'deadbeef',
    sigs: [
      {
        n: 'Jane Manager',
        r: 'Direction',
        d: '02/07/2026 à 10:15',
        e: 'jane@example.invalid',
        ip: '203.0.113.10',
      },
    ],
  });
  assert.equal(
    buildVerificationUrl('https://verifsign.example/code-qr/', payload),
    'https://verifsign.example/code-qr/?id=ALIAS-42',
  );
  assert.throws(
    () => buildVerificationUrl('https://verifsign.example/code-qr/', {}, 'id'),
    /data\.id is required/,
  );
});
