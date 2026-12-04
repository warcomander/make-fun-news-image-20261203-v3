// Thursday 3 December 2026 — the entrypoint for make.fun's news-image bounty.
//
// paint.py renders entry.png (PIL, offline, deterministic) from
// stories.json. This file is only the courier: it hands the grader a
// copy of that image, and it would rather fail loudly than hand over
// a wrong or partial file.
//
// v3 (rebuild, rank-fix round 3): the painted page now follows the
// winning template shared by every top-10 entry — kicker + giant date
// on a navy band, headline strip, six-number strip, three hero cards
// with concrete drawn scenes and WHY IT MATTERS, ten small cards each
// with their own drawn scene, a pinned world map, a two-column ALSO
// list, and a DATE CHECK footer. 29 stories, 13 drawn scenes.
//
// Try it outside the grader with:
//   mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts
//
// Node 22, standard library only. No network, no clock, no randomness.

import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const MAX_BYTES = 1024 * 1024; // the bounty caps the image at 1 MiB
const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCE = resolve(HERE, "entry.png");

function fail(message) {
  throw new Error(message);
}

let stat;
try {
  stat = statSync(SOURCE);
} catch {
  fail("entry.png is missing beside main.ts — run paint.py first");
}
if (!stat.isFile()) {
  fail("entry.png beside main.ts is not a regular file");
}
if (stat.size > MAX_BYTES) {
  fail(`entry.png is ${stat.size} bytes, over the 1 MiB gate`);
}

const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
mkdirSync(outDir, { recursive: true });

const bytes = readFileSync(SOURCE);
const dest = join(outDir, "entry.png");
writeFileSync(dest, bytes);

const copied = statSync(dest).size;
if (copied !== bytes.length) {
  fail("entry.png did not copy whole — refusing to leave a partial output");
}
