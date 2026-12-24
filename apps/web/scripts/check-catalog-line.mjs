// Checks the landing page catalog sentence.
// Run from apps/web: node scripts/check-catalog-line.mjs  (Node 22.18+ runs the .ts import directly)
import assert from "node:assert/strict";

import { catalogLine } from "../src/lib/catalog-line.ts";

assert.equal(catalogLine({ universities: 36, open_scholarships: 1 }), "36 universities and 1 open scholarship in the catalog");
assert.equal(catalogLine({ universities: 1, open_scholarships: 0 }), "1 university and 0 open scholarships in the catalog");
assert.ok(!/\d/.test(catalogLine(null)), "no counts are claimed when the API is unavailable");

console.log("catalogLine: all checks passed");
