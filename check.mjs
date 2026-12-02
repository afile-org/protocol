// `npm run check`: every JSON file parses, every $ref in the OpenAPI files resolves, no two operations
// share an operationId, every relative link in the Markdown points at a file here, and the 0.2
// fixtures are accepted or refused as they say (by the shapes in messages.schema.json).
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';

const root = dirname(new URL(import.meta.url).pathname);
const problems = [];
const walk = (dir) =>
  readdirSync(dir).flatMap((name) => {
    if (name === '.git' || name === 'node_modules') return [];
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
const files = walk(root);

for (const file of files.filter((f) => f.endsWith('.json'))) {
  let doc;
  try {
    doc = JSON.parse(readFileSync(file, 'utf8'));
  } catch (error) {
    problems.push(`${relative(root, file)}: ${error.message}`);
    continue;
  }
  if (!file.endsWith('openapi.json')) continue;
  const ids = new Set();
  for (const ops of Object.values(doc.paths ?? {}))
    for (const op of Object.values(ops))
      if (op?.operationId) {
        if (ids.has(op.operationId)) problems.push(`${relative(root, file)}: operationId ${op.operationId} is used twice`);
        ids.add(op.operationId);
      }
  const refs = JSON.stringify(doc).match(/"\$ref":"#[^"]*"/g) ?? [];
  for (const ref of new Set(refs)) {
    const path = ref.slice(9, -1).split('/').slice(1).map((p) => p.replaceAll('~1', '/').replaceAll('~0', '~'));
    let at = doc;
    for (const part of path) at = at?.[part];
    if (at === undefined) problems.push(`${relative(root, file)}: ${ref.slice(8)} points at nothing`);
  }
}

for (const file of files.filter((f) => f.endsWith('.md'))) {
  for (const [, target] of readFileSync(file, 'utf8').matchAll(/\]\(([^)\s]+)\)/g)) {
    if (/^(https?:|mailto:|#)/.test(target)) continue;
    // 0.1 is frozen as it was published; a link out of its folder may name a file that has since moved.
    if (relative(root, file).startsWith('spec/0.1/') && target.startsWith('../../')) continue;
    const path = join(dirname(file), target.split('#')[0]);
    if (!existsSync(path)) problems.push(`${relative(root, file)}: link to ${target} goes nowhere`);
  }
}

// A small check of the fixtures, with no dependencies: the required fields of each shape and the
// rules the discovery shape adds. The schema itself is the full contract.
const schema = JSON.parse(readFileSync(join(root, 'spec/0.2/messages.schema.json'), 'utf8'));
const fixtures = JSON.parse(readFileSync(join(root, 'spec/0.2/fixtures.json'), 'utf8'));
const https = (value) => typeof value === 'string' && /^https:\/\//.test(value);
const plainPage = (value) => typeof value === 'string' && /^https:\/\/[^/?#@]+(?:\/[^?#]*)?$/.test(value);
function accepted(shape, message) {
  const definition = schema.definitions[shape];
  if (!definition || typeof message !== 'object' || message === null) return false;
  if (definition.required.some((field) => !(field in message))) return false;
  if (shape === 'error')
    return typeof message.error === 'string' && Object.keys(message).every((key) => key in definition.properties);
  const storage = message.agent_storage;
  return (
    https(message.api_base) &&
    message.operations.length > 0 &&
    (message.server_info_url === undefined || plainPage(message.server_info_url)) &&
    (!message.profiles.includes('agent-storage') ||
      (https(storage?.agents_url) && storage.quota_bytes >= 1 && storage.max_item_bytes >= 1)) &&
    (!message.profiles.includes('person-link') || plainPage(message.link_url))
  );
}
for (const [index, fixture] of fixtures.entries())
  if (accepted(fixture.shape, fixture.message) !== fixture.valid)
    problems.push(`spec/0.2/fixtures.json: fixture ${index} (${fixture.shape}) should be ${fixture.valid ? 'accepted' : 'refused'}`);

if (problems.length) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log(`Checked ${files.length} files: JSON parses, $refs resolve, links resolve, ${fixtures.length} fixtures hold.`);
