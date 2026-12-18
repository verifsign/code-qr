import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

import { resolveApiBase, shouldLoadEmbeddedPayloads } from '../lib/verification.mjs';

assert.equal(resolveApiBase(undefined), null);
assert.equal(resolveApiBase(''), null);
assert.equal(resolveApiBase('https://crm.example.test/'), 'https://crm.example.test');
assert.equal(shouldLoadEmbeddedPayloads(undefined), false);
assert.equal(shouldLoadEmbeddedPayloads('true'), false);
assert.equal(shouldLoadEmbeddedPayloads(true), true);

const indexHtml = await readFile(new URL('../index.html', import.meta.url), 'utf8');
assert.equal(
  indexHtml.includes("params.get('api')"),
  false,
  'verification links must not be able to select an arbitrary API origin',
);
assert.equal(
  indexHtml.includes('VERIF_ALLOW_EMBEDDED_PAYLOADS'),
  true,
  'embedded URL payloads must be guarded by deployer-controlled config',
);

console.log('security tests passed');
