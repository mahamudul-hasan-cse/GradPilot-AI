// Checks when the documents list refreshes itself.
// Run from apps/web: node scripts/check-document-status.mjs  (Node 22.18+ runs the .ts import directly)
import assert from "node:assert/strict";

import { documentsPollInterval } from "../src/lib/document-status.ts";

const now = Date.parse("2026-12-24T16:00:00Z");
const recent = "2026-12-24T15:59:50Z";

assert.equal(documentsPollInterval(undefined, now), false);
assert.equal(documentsPollInterval([], now), false);
assert.equal(documentsPollInterval([{ status: "parsed", created_at: recent }], now), false);
for (const status of ["uploaded", "queued", "processing"]) {
  assert.equal(documentsPollInterval([{ status, created_at: recent }], now), 3_000, status);
}
assert.equal(
  documentsPollInterval([{ status: "queued", created_at: "2026-12-24T15:00:00Z" }], now),
  false,
  "an interrupted document must not poll forever",
);

console.log("documentsPollInterval: all checks passed");
