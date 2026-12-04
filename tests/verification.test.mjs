import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildLegacyHashPayload,
  buildLegacyHashUrl,
  buildVerificationUrl,
  getTrustedQueryApiBase,
} from '../lib/verification.mjs';

test('builds verification URLs only for trusted id lookups', () => {
  assert.equal(
    buildVerificationUrl('https://verifsign.github.io/code-qr', { id: 'A B/42' }),
    'https://verifsign.github.io/code-qr/?id=A%20B%2F42',
  );

  assert.throws(
    () => buildVerificationUrl('https://verifsign.github.io/code-qr', { id: 'ENV-42' }, 'hash'),
    /hash mode is not supported/,
  );
});

test('rejects legacy hash QR URLs because their payload can be modified', () => {
  const payload = buildLegacyHashPayload('ENV-42', 'Stagiaire', 'Organisme', [], '12/05/2026');

  assert.throws(
    () => buildLegacyHashUrl('https://verifsign.github.io/code-qr/', payload),
    /hash mode is not supported/,
  );
});

test('rejects third-party API overrides from public verifier pages', () => {
  const apiBase = getTrustedQueryApiBase(
    'https://attacker.example',
    'https://verifsign.github.io/code-qr/?id=ENV-42&api=https://attacker.example',
  );

  assert.equal(apiBase, null);
});

test('allows local API overrides only from local verifier pages', () => {
  assert.equal(
    getTrustedQueryApiBase(
      'http://localhost:5050',
      'http://localhost:4173/?id=ENV-42&api=http://localhost:5050',
    ),
    'http://localhost:5050',
  );

  assert.equal(
    getTrustedQueryApiBase(
      'http://localhost:5050',
      'https://verifsign.github.io/code-qr/?id=ENV-42&api=http://localhost:5050',
    ),
    null,
  );
});
