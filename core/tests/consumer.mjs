// 仅从已安装的 npm 包加载，不引用工作区的源文件或构建目录。
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { createInterface } from 'node:readline';
import { createCore } from 'lol-audio-event-semantics-web';

const asset = new URL(import.meta.resolve('lol-audio-event-semantics-web/core.wasm'));
const bytes = await readFile(asset);
const core = await createCore(bytes);
const manifest = JSON.parse(await readFile(new URL('../package.json', asset), 'utf8'));
assert.equal(manifest.license, 'AGPL-3.0-only');
assert.equal(manifest.version, core.version);
for (const name of ['LICENSE', 'NOTICE']) {
  const text = async url => (await readFile(url, 'utf8')).replaceAll('\r\n', '\n');
  assert.equal(await text(new URL('../' + name, asset)), await text(new URL('../../' + name, import.meta.url)));
}
console.log(JSON.stringify([core.version, core.protocol]));
for await (const line of createInterface({ input: process.stdin })) {
  const batch = JSON.parse(line);
  if (batch.reject) {
    let rejected = false;
    try {
      core.parseMany(batch.reject);
    } catch (error) {
      if (!(error instanceof TypeError)) throw error;
      rejected = true;
    }
    console.log(JSON.stringify(rejected));
  } else if (batch.groups) {
    console.log(JSON.stringify(batch.groups.map(([tag, champion]) => core.groupId(tag, champion))));
  } else if ('tokens' in batch) {
    console.log(JSON.stringify(core.resolveTargets(batch.tokens, batch.aliases)));
  } else if (batch.markers) {
    console.log(JSON.stringify(core.skillMarkers(batch.markers)));
  } else {
    console.log(JSON.stringify(Array.isArray(batch) ? core.parseMany(batch) : core.parse(batch)));
  }
}
