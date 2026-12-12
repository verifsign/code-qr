import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildEnvelopePayload,
  buildLegacyHashPayload,
  buildLegacyHashUrl,
  buildVerificationUrl,
  decodePayload,
  encodePayload,
  normalizePayload,
} from '../lib/verification.mjs';

test('encodePayload and decodePayload round-trip unicode CRM data', () => {
  const payload = {
    id: 'ENV-42',
    beneficiaire: 'Élodie Dupont',
    sigs: [{ n: 'Gérant DATA FORMA', d: '02/07/2026 à 10:15' }],
  };

  const encoded = encodePayload(payload);

  assert.doesNotMatch(encoded, /[+/=]/);
  assert.deepEqual(decodePayload(encoded), payload);
});

test('normalizePayload converts legacy CRM hash payloads into verification records', () => {
  const legacy = buildLegacyHashPayload(
    'A7B7434617A74',
    'BAPTISTE BLETEAU',
    'DATA FORMA',
    [{ n: 'SITBON RICHARD', r: 'Gérant', d: '11/05/2026 à 15:02' }],
    '11/05/2026 à 15:05',
    { doc: 'Convention', sha: 'abc123' },
  );

  assert.deepEqual(normalizePayload(legacy), {
    id: 'A7B7434617A74',
    org: 'DATA FORMA',
    beneficiaire: 'BAPTISTE BLETEAU',
    statut: 'Terminé',
    scelleLe: '11/05/2026 à 15:05',
    sigs: [{ n: 'SITBON RICHARD', r: 'Gérant', d: '11/05/2026 à 15:02' }],
    doc: 'Convention',
    sha: 'abc123',
  });
});

test('buildLegacyHashUrl embeds decodable legacy payload in the hash fragment', () => {
  const payload = buildLegacyHashPayload(
    'ENV123',
    'JEAN DUPONT',
    'DATA FORMA',
    [],
    '',
    { statut: 'En cours' },
  );

  const url = buildLegacyHashUrl('https://verifsign.example/verify', payload);

  assert.match(url, /^https:\/\/verifsign\.example\/verify\/#d=/);
  const encoded = new URL(url).hash.replace(/^#d=/, '');
  assert.deepEqual(decodePayload(encoded), {
    env: 'ENV123',
    stag: 'JEAN DUPONT',
    org: 'DATA FORMA',
    sigs: [],
    statut: 'En cours',
  });
});

test('buildVerificationUrl encodes id mode and rejects missing ids', () => {
  assert.equal(
    buildVerificationUrl('https://verifsign.example/verify', { id: 'A B/42' }),
    'https://verifsign.example/verify/?id=A%20B%2F42',
  );

  assert.throws(
    () => buildVerificationUrl('https://verifsign.example/verify', {}, 'id'),
    /data\.id is required/,
  );
});

test('buildEnvelopePayload maps CRM aliases and signataire date fields', () => {
  const payload = buildEnvelopePayload({
    envelopeId: 'ENV456',
    organisme: 'DATA FORMA',
    intituleDocument: 'Attestation finale',
    status: 'Terminé',
    stagiaire: 'MARIE MARTIN',
    createdAt: '2026-07-01',
    sha256: 'deadbeef',
    signataires: [
      {
        name: 'Direction',
        role: 'Gérant',
        email: 'direction@example.test',
        ip: '203.0.113.10',
        dateHeureEnregistree: '02/07/2026 à 10:15',
      },
    ],
  });

  assert.deepEqual(payload, {
    id: 'ENV456',
    org: 'DATA FORMA',
    doc: 'Attestation finale',
    statut: 'Terminé',
    beneficiaire: 'MARIE MARTIN',
    creeLe: '2026-07-01',
    sha: 'deadbeef',
    sigs: [
      {
        n: 'Direction',
        r: 'Gérant',
        d: '02/07/2026 à 10:15',
        e: 'direction@example.test',
        ip: '203.0.113.10',
      },
    ],
  });
});
