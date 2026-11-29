// Usage: node scripts/compare-shapes.mjs out/mock.json out/real.json   -> lists keys the UI (mock) expects that the backend lacks, and type clashes.
import { readFileSync } from 'node:fs';
const [m, r] = process.argv.slice(2).map((f) => JSON.parse(readFileSync(f, 'utf8')));
const type = (v) => (v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v);
let problems = 0; const out = [];
function walk(a, b, path, ep) {
  if (a === null || b === null || a === undefined) return;
  if (b === undefined) { out.push(`${ep}: MISSING ${path}`); problems++; return; }
  if (type(a) !== type(b)) { out.push(`${ep}: TYPE ${path} expected ${type(a)} got ${type(b)}`); problems++; return; }
  if (Array.isArray(a)) { if (a.length && b.length) { const merged = {}; for (const it of b) if (it && typeof it === 'object') for (const [k, v] of Object.entries(it)) if (!(k in merged) || (merged[k] === null && v !== null)) merged[k] = v; walk(a[0], typeof a[0] === 'object' ? merged : b[0], path + '[]', ep); } return; }
  if (typeof a === 'object') for (const k of Object.keys(a)) walk(a[k], b[k], path ? `${path}.${k}` : k, ep);
}
for (const ep of Object.keys(m)) {
  const A = m[ep], B = r[ep];
  if (!B) { out.push(`${ep}: no real response recorded`); continue; }
  if (A.status < 300 && B.status >= 300) { out.push(`${ep}: real backend returned HTTP ${B.status} ${JSON.stringify(B.body?.error || B.body).slice(0, 120)} (mock ${A.status})`); problems++; continue; }
  if (A.status >= 300) { if (B.status !== A.status) out.push(`${ep}: status mock ${A.status} vs real ${B.status}`); continue; }
  walk(A.body, B.body, '', ep);
}
console.log(out.join('\n') || 'no differences'); console.log(`\n${problems} problem(s)`);
