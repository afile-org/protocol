// `npm run check`: every JSON file parses, every $ref in the OpenAPI files resolves, no two operations
// share an operationId, every relative link in the Markdown points at a file here, and the published
// recovery vector still matches (checks/recovery-vector.py, with Python 3 and OpenSSL).
import { execFileSync } from 'node:child_process';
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
    const path = join(dirname(file), target.split('#')[0]);
    if (!existsSync(path)) problems.push(`${relative(root, file)}: link to ${target} goes nowhere`);
  }
}

try {
  execFileSync('python3', [join(root, 'checks/recovery-vector.py')], { stdio: 'pipe' });
} catch (error) {
  problems.push(`checks/recovery-vector.py: ${String(error.stderr || error.message).trim()}`);
}

if (problems.length) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log(`Checked ${files.length} files: JSON parses, $refs resolve, links resolve, recovery vector matches.`);
