import test from 'node:test';
import assert from 'node:assert/strict';

import { resolveApiBase } from '../lib/verification.mjs';

test('ignores api query override on production hosts', () => {
  const resolved = resolveApiBase(
    '?id=DOC123&api=https://attacker.example',
    '',
    { hostname: 'verifsign.github.io' },
  );

  assert.equal(resolved, null);
});

test('keeps api query override available for local development', () => {
  const resolved = resolveApiBase(
    '?id=DOC123&api=http://localhost:5050/',
    '',
    { hostname: 'localhost' },
  );

  assert.equal(resolved, 'http://localhost:5050');
});

test('uses trusted configured API base on production hosts', () => {
  const resolved = resolveApiBase(
    '?id=DOC123&api=https://attacker.example',
    'https://crm.example/',
    { hostname: 'verifsign.github.io' },
  );

  assert.equal(resolved, 'https://crm.example');
});
