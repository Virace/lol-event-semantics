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
async function verify() {
  // 独立发版时只读取共享样例，不依赖 Python 安装包或其构建环境。
  const fixtures = async name => JSON.parse(await readFile(new URL('./fixtures/' + name, import.meta.url), 'utf8'));
  const cases = await fixtures('baseline.json');
  const events = cases.map(row => row.input);
  const expected = cases.map(row => ({ ...row.expected, raw_event_name: row.input.raw_event_name }));
  assert.equal(core.protocol, 1);
  assert.ok(core.coreVersion);
  assert.deepEqual([core.groupId('dialogue', true), core.groupId('item', true), core.groupId('item', false)],
    ['interaction', 'match', 'gameplay']);
  assert.deepEqual(core.parseMany([]), []);
  assert.deepEqual(core.parse(events[0]), expected[0]);
  assert.deepEqual(core.parseMany(events), expected);
  assert.deepEqual(core.skillMarkers(events), expected.map(row => row.marker));
  const structures = await fixtures('structures.json');
  const parsed = structures.map(({ input, expected }) =>
    expected && { ...expected, raw_event_name: input.raw_event_name });
  assert.deepEqual(core.parseStructures(structures.map(row => row.input)), parsed);
  const excluded = cases.filter(row => row.expected.excluded).map(row => row.input);
  assert.deepEqual(core.parseStructures(excluded), excluded.map(() => null));
  for (const { tokens, aliases, expected } of await fixtures('targets.json')) {
    assert.deepEqual(core.resolveTargets(tokens, aliases), expected);
  }
  const alias = '\ufeff测试🎧';
  const event = { raw_event_name: 'Play_vo_' + alias + 'Skin01_' + alias + 'QCast',
    category: '测试', scope: { kind: 'champion', alias } };
  const long = { ...event, raw_event_name: '空\0🎧'.repeat(40000), scope: { kind: 'unknown' } };
  const batch = [event, long, events[0], event];
  const rows = core.parseMany(batch);
  assert.deepEqual(core.skillMarkers(batch), rows.map(row => row.marker));
  assert.deepEqual(rows[0], rows[3]);
  assert.deepEqual(rows[2], expected[0]);
  assert.deepEqual(rows[0].marker, { action: 'Play', kind: 'vo', subject: alias + 'Skin01', marker: alias + 'Q', slot: 'Q' });
  assert.equal(rows[1].raw_event_name, long.raw_event_name);
  assert.equal(rows[1].marker, null);
  for (const bad of [{ ...event, extra: true }, { ...event, scope: { kind: 'map', alias } },
    { ...event, raw_event_name: '\ud800' }, { ...event, category: null }, { raw_event_name: '', category: '' }]) {
    assert.throws(() => core.parseMany([events[0], bad]), TypeError);
    assert.throws(() => core.parseStructures([events[0], bad]), TypeError);
  }
  assert.deepEqual(core.parse(events[0]), expected[0]);
  console.log(core.version, core.coreVersion, core.protocol, cases.length, 'fixtures', structures.length, 'structures');
}

if (process.argv.includes('--verify')) {
  await verify();
} else {
  console.log(JSON.stringify([core.coreVersion, core.protocol]));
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
    } else if (batch.structures) {
      console.log(JSON.stringify(core.parseStructures(batch.structures)));
    } else {
      console.log(JSON.stringify(Array.isArray(batch) ? core.parseMany(batch) : core.parse(batch)));
    }
  }
}
