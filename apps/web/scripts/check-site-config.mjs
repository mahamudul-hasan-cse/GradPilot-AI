import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(join(root, "../src/lib/site-config.ts"), "utf8");

assert.match(source, /productName:\s*"GradPilot AI"/);
assert.match(source, /\[LEGAL_ENTITY_NAME\]/);
assert.match(source, /\[LEGAL_CONTACT_EMAIL\]/);
assert.ok(!source.includes("$19") && !source.includes("$49"), "site-config must not show monthly prices");
assert.match(source, /free/i);

console.log("site-config: launch checks passed");