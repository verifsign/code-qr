import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildLegacyHashPayload,
  getTrustedQueryApiBase,
  getVerificationState,
  normalizePayload,
} from '../lib/verification.mjs';

test('embedded hash payloads are never treated as verified', () => {
  const forged = normalizePayload(buildLegacyHashPayload(
    'FORGED-ENV',
    'Victime',
    'Faux Organisme',
    [{ n: 'Attaquant', r: 'Gerant', d: '06/12/2026 a 11:00' }],
    '06/12/2026 a 11:01',
  ));

  assert.equal(forged.statut, 'Terminé');

  const state = getVerificationState(forged, { trusted: false });

  assert.equal(state.trusted, false);
  assert.equal(state.complete, false);
  assert.equal(state.label, 'Données QR non vérifiées');
  assert.doesNotMatch(state.label, /signature vérifiée/i);
});

test('trusted complete registry payloads keep the verified badge', () => {
  const state = getVerificationState({
    id: 'ENV-123',
    statut: 'Terminé',
    sigs: [{ n: 'Marie', d: '06/12/2026 a 11:00' }],
  }, { trusted: true });

  assert.equal(state.trusted, true);
  assert.equal(state.complete, true);
  assert.equal(state.label, 'Signature vérifiée — Enveloppe terminée');
});

test('query api overrides are limited to same-origin or local development APIs', () => {
  assert.equal(
    getTrustedQueryApiBase('/crm', 'https://verifsign.github.io/code-qr/?id=ENV-123'),
    'https://verifsign.github.io/crm',
  );
  assert.equal(
    getTrustedQueryApiBase('http://127.0.0.1:5050', 'http://localhost:4173/?id=ENV-123'),
    'http://127.0.0.1:5050',
  );
  assert.equal(
    getTrustedQueryApiBase('https://evil.example/api', 'https://verifsign.github.io/code-qr/?id=ENV-123'),
    null,
  );
  assert.equal(
    getTrustedQueryApiBase('javascript:alert(1)', 'https://verifsign.github.io/code-qr/?id=ENV-123'),
    null,
  );
});
