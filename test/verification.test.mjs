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

const TERMINE = 'Termin\u00e9';

test('payload encoding round-trips URL-safe UTF-8 JSON', () => {
  const payload = {
    id: 'ENV-123',
    beneficiaire: 'Baptiste Bl\u00e9teau',
    sigs: [{ n: 'DATA FORMA', r: 'G\u00e9rant' }],
  };

  const encoded = encodePayload(payload);

  assert.doesNotMatch(encoded, /[+/=]/);
  assert.deepEqual(decodePayload(encoded), payload);
});

test('legacy CRM hash payload normalizes to the verification page shape', () => {
  const legacyPayload = buildLegacyHashPayload(
    'ENV-LEGACY-42',
    'Baptiste Bleteau',
    'DATA FORMA',
    [{ n: 'SITBON RICHARD', r: 'Gerant', d: '11/05/2026 a 15:02' }],
    '11/05/2026 a 15:05',
    { doc: 'Attestation de formation', sha: 'abc123' },
  );

  const url = buildLegacyHashUrl('https://verify.example.com/verify', legacyPayload);
  const encodedHash = new URL(url).hash.slice('#d='.length);
  const decoded = decodePayload(encodedHash);

  assert.deepEqual(decoded, legacyPayload);
  assert.deepEqual(normalizePayload(decoded), {
    id: 'ENV-LEGACY-42',
    org: 'DATA FORMA',
    beneficiaire: 'Baptiste Bleteau',
    statut: TERMINE,
    scelleLe: '11/05/2026 a 15:05',
    sigs: [{ n: 'SITBON RICHARD', r: 'Gerant', d: '11/05/2026 a 15:02' }],
    doc: 'Attestation de formation',
    sha: 'abc123',
  });
});

test('ID verification URLs are rooted consistently and encode the envelope id', () => {
  assert.equal(
    buildVerificationUrl('https://verify.example.com/verify/', { id: 'A/B 42' }),
    'https://verify.example.com/verify/?id=A%2FB%2042',
  );

  assert.throws(
    () => buildVerificationUrl('https://verify.example.com/verify', {}, 'id'),
    /data\.id is required/,
  );
});

test('CRM envelope aliases are mapped into compact signer payloads', () => {
  const payload = buildEnvelopePayload({
    envelopeId: 'ENV-ALIAS-7',
    organisme: 'DATA FORMA',
    intituleDocument: 'Contrat',
    status: 'En cours',
    trainee: 'Baptiste Bleteau',
    createdAt: '2026-05-11',
    sha256: 'hash-value',
    signataires: [
      {
        name: 'SITBON RICHARD',
        role: 'Gerant',
        signedAt: '11/05/2026 a 15:02',
        email: 'gerant@example.test',
        ip: '203.0.113.10',
      },
      {
        n: 'BAPTISTE BLETEAU',
        r: 'Stagiaire',
        d: '11/05/2026 a 15:04',
        e: 'stagiaire@example.test',
      },
    ],
  });

  assert.deepEqual(payload, {
    id: 'ENV-ALIAS-7',
    org: 'DATA FORMA',
    doc: 'Contrat',
    statut: 'En cours',
    beneficiaire: 'Baptiste Bleteau',
    creeLe: '2026-05-11',
    sha: 'hash-value',
    sigs: [
      {
        n: 'SITBON RICHARD',
        r: 'Gerant',
        d: '11/05/2026 a 15:02',
        e: 'gerant@example.test',
        ip: '203.0.113.10',
      },
      {
        n: 'BAPTISTE BLETEAU',
        r: 'Stagiaire',
        d: '11/05/2026 a 15:04',
        e: 'stagiaire@example.test',
        ip: undefined,
      },
    ],
  });
});
