import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

import { getTrustedApiBase } from '../lib/verification.mjs';

assert.equal(
  getTrustedApiBase(
    '?id=FAKE&api=https://attacker.example',
    null,
    { protocol: 'https:', hostname: 'verifsign.github.io' },
  ),
  null,
  'hosted verification pages must not trust query-string API overrides',
);

assert.equal(
  getTrustedApiBase(
    '?id=LOCAL&api=http://localhost:5050/',
    null,
    { protocol: 'http:', hostname: 'localhost' },
  ),
  'http://localhost:5050',
  'local development pages can still use a query-string API override',
);

assert.equal(
  getTrustedApiBase(
    '?id=REAL&api=https://attacker.example',
    'https://crm.example.com/',
    { protocol: 'https:', hostname: 'verifsign.github.io' },
  ),
  'https://crm.example.com',
  'an explicitly configured API base remains available for trusted deployments',
);

const browserContext = {
  URLSearchParams,
  window: {},
};
vm.createContext(browserContext);
vm.runInContext(readFileSync('lib/verification.js', 'utf8'), browserContext);

assert.equal(
  browserContext.window.Verification.getTrustedApiBase(
    '?id=FAKE&api=https://attacker.example',
    null,
    { protocol: 'https:', hostname: 'verifsign.github.io' },
  ),
  null,
  'the browser bundle must enforce the same hosted-page protection',
);
