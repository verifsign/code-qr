import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildEnvelopePayload,
  buildLegacyHashPayload,
  buildLegacyHashUrl,
  buildVerificationUrl,
  decodePayload,
  normalizePayload,
} from '../lib/verification.mjs';

test('legacy CRM hash payloads normalize to the verification page contract', () => {
  const legacyPayload = buildLegacyHashPayload(
    'A7B7434617A74',
    'BAPTISTE BLETEAU',
    'DATA FORMA',
    [{ n: 'Alice Martin', r: 'Gerante', d: '11/05/2026 a 15:02' }],
    '11/05/2026 a 15:05',
    { doc: 'Attestation eIDAS', sha: 'abc123' },
  );

  assert.deepEqual(normalizePayload(legacyPayload), {
    id: 'A7B7434617A74',
    org: 'DATA FORMA',
    beneficiaire: 'BAPTISTE BLETEAU',
    statut: 'Termin\u00e9',
    scelleLe: '11/05/2026 a 15:05',
    sigs: [{ n: 'Alice Martin', r: 'Gerante', d: '11/05/2026 a 15:02' }],
    doc: 'Attestation eIDAS',
    sha: 'abc123',
  });
});

test('legacy hash verification URLs preserve embedded payload data', () => {
  const payload = buildLegacyHashPayload(
    'ENV-42',
    'Stagiaire avec espaces',
    'Org & Co',
    [],
    '',
    { doc: 'Contrat <test>' },
  );

  const url = buildLegacyHashUrl('https://verifsign.example/verify', payload);
  const encodedPayload = new URL(url).hash.replace(/^#d=/, '');

  assert.equal(url, 'https://verifsign.example/verify/#d=' + encodedPayload);
  assert.deepEqual(decodePayload(encodedPayload), payload);
});

test('id verification URLs require an id and URL-encode it', () => {
  assert.equal(
    buildVerificationUrl('https://verifsign.example/base', { id: 'ENV 42/2026' }),
    'https://verifsign.example/base/?id=ENV%2042%2F2026',
  );

  assert.throws(
    () => buildVerificationUrl('https://verifsign.example/base', { doc: 'missing id' }),
    /data\.id is required/,
  );
});

test('CRM records are mapped to the compact envelope payload used by QR codes', () => {
  assert.deepEqual(buildEnvelopePayload({
    envelopeId: 'ENV-123',
    organisme: 'DATA FORMA',
    intituleDocument: 'Attestation',
    status: 'En cours',
    stagiaire: 'BAPTISTE BLETEAU',
    createdAt: '2026-05-11',
    sha256: 'deadbeef',
    signataires: [{
      nom: 'Alice Martin',
      role: 'Gerante',
      signeLe: '11/05/2026 a 15:02',
      email: 'alice@example.test',
      ip: '127.0.0.1',
    }],
  }), {
    id: 'ENV-123',
    org: 'DATA FORMA',
    doc: 'Attestation',
    statut: 'En cours',
    beneficiaire: 'BAPTISTE BLETEAU',
    creeLe: '2026-05-11',
    sha: 'deadbeef',
    sigs: [{
      n: 'Alice Martin',
      r: 'Gerante',
      d: '11/05/2026 a 15:02',
      e: 'alice@example.test',
      ip: '127.0.0.1',
    }],
  });
});
