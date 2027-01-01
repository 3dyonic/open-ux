// The landing page quotes the catalog. Fail when the quotes or counts drift.
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { CARD_TITLES, JOBS, REQUESTS } from "../src/landing-data.js";

const catalog = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../catalog");
const read = async (file) => JSON.parse(await readFile(path.join(catalog, file), "utf8"));

const problems = [];
const same = (what, page, source) => {
  if (page !== source) problems.push(`${what}: page "${page}" / catalog "${source}"`);
};

const [jobs, index, manifest] = await Promise.all(["jobs.json", "index.json", "manifest.json"].map(read));
const rulePaths = new Map(
  manifest.categories.flatMap((c) => c.sources.flatMap((s) => s.rules.map((r) => [r.id, r.path]))),
);

for (const job of JOBS) {
  same(`${job.id} title`, job.title, jobs.containers.find((c) => c.id === job.id)?.title);
  same(`${job.id} count`, job.count, (index.guidelines ?? index.items ?? index).filter((row) => row.container === job.id).length);
  same(`${job.id} cards`, job.cards.join(), jobs.cards.filter((c) => c.container === job.id).map((c) => c.title).join());
}
same("containers", JOBS.length, jobs.containers.length);

for (const request of REQUESTS) {
  const card = jobs.cards.find((c) => c.id === request.card);
  same(`${request.id} card`, CARD_TITLES[request.card], card?.title);
  same(`${request.id} container`, request.container, card?.container);
  for (const rule of request.rules) {
    const record = await read(rulePaths.get(rule.id));
    same(rule.id, rule.text, record.overview);
    same(`${rule.id} card`, request.card, record.card);
    if (!record.citation[0].source.startsWith(rule.source)) problems.push(`${rule.id}: source ${rule.source}`);
  }
  const reason = await read(`rationale/${request.reason.id}.json`);
  same(`${request.reason.id} claim`, request.reason.text, reason.claim);
  same(`${request.reason.id} title`, request.reason.title, reason.title);
  const work = reason.explainer.work.find((w) => w.url === request.reason.url);
  if (!work?.source.startsWith(request.reason.source)) problems.push(`${request.reason.id}: source ${request.reason.source}`);
}

if (problems.length) {
  console.error(problems.join("\n"));
  process.exitCode = 1;
} else {
  console.log("landing page matches the catalog");
}
