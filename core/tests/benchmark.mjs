import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { brotliCompressSync, gzipSync } from 'node:zlib';

// 可传解包目录比较历史发行物，不依赖本地编译目录。
const pkg = process.argv[2] ? pathToFileURL(resolve(process.argv[2], 'pkg/index.js')) :
  new URL(import.meta.resolve('lol-audio-event-semantics-web'));
const { createCore } = await import(pkg.href);
const wasm = readFileSync(new URL('core.wasm', pkg));
const js = readFileSync(pkg);
console.log(process.version, 'WASM/JS/gzip/Brotli (bytes)', wasm.length, js.length,
  gzipSync(wasm).length + gzipSync(js).length,
  brotliCompressSync(wasm).length + brotliCompressSync(js).length);
const [events, tokens, aliases] = JSON.parse(readFileSync(0, 'utf8'));
const batches = [];
for (let i = 0; i < events.length; i += 1024) batches.push(events.slice(i, i + 1024));
const core = await createCore(wasm);
const modes = ['single', 'batch'];
if (core.skillMarkers) modes.push('markers', 'targets');
if (core.parseStructures) modes.push('structures');
for (const mode of modes) {
  const times = [];
  for (let n = 0; n < 6; n++) {
    const start = performance.now();
    if (mode === 'single') {
      for (const event of events) core.parse(event);
    } else if (mode === 'targets') {
      core.resolveTargets(tokens, aliases);
    } else if (mode === 'markers') {
      for (const batch of batches) core.skillMarkers(batch);
    } else if (mode === 'structures') {
      for (const batch of batches) core.parseStructures(batch);
    } else {
      for (const batch of batches) core.parseMany(batch);
    }
    if (n) times.push(performance.now() - start);
  }
  console.log('Web', mode, [...times].sort((a,b) => a-b)[2].toFixed(2), 'ms', times.map(t => t.toFixed(2)));
}
