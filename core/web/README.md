# lol-audio-event-semantics-web

Classify League of Legends audio event names offline using the same Rust
rules as the Python package. Includes ES modules, TypeScript declarations
and one WebAssembly asset. No game files or runtime dependencies are needed.

```sh
npm install lol-audio-event-semantics-web
```

In Node.js, load the bundled bytes once and reuse the instance.

```js
import { readFile } from 'node:fs/promises';
import { createCore } from 'lol-audio-event-semantics-web';

const url = import.meta.resolve('lol-audio-event-semantics-web/core.wasm');
const core = await createCore(await readFile(new URL(url)));
const event = {
  raw_event_name: 'Play_vo_AkaliSkin102_FirstEncounter3DEvelynnSkin65',
  category: 'Akali_Skin102_VO',
  scope: { kind: 'champion', alias: 'Akali' },
};
const [row] = core.parseMany([event]);
console.log(core.resolveTargets([row.target], ['Evelynn']));
// [[{ kind: 'specific_skin', alias: 'Evelynn', skin: '65' }]]
```

In a browser, pass the same asset as an ArrayBuffer to `createCore`.
`parseMany` and `skillMarkers` preserve order and duplicate inputs.
Keep the host classification and group for `excluded === 'tft'`.
Verify skin numbers against the current client before displaying them.

For optional action details, use `parseStructures` (since 0.1.1).
It returns one result per input and leaves the classification unchanged.

```js
const [attack] = core.parseStructures([{
  raw_event_name: 'Play_sfx_Annie_AnnieBasicAttack2_OnHit',
  category: 'Annie_Base_SFX',
  scope: { kind: 'champion', alias: 'Annie' },
}]);
console.log(attack?.variant, attack?.phase);
// 2 hit
```

An unrecognized structure, control event or excluded scope yields `null`.
Keep the original row and fall back to its classification or raw name.

For diagnostics, record `core.version` (npm package), `core.coreVersion`
(Rust rules) and `core.protocol` (data format). The Python package has its
own version.

[Browser example, API and build instructions](https://github.com/Virace/lol-event-semantics/tree/main/core)
· [Source](https://github.com/Virace/lol-event-semantics)
· [AGPL-3.0-only](https://github.com/Virace/lol-event-semantics/blob/main/LICENSE)

This is an independent community project. Riot Games does not endorse or sponsor it.
See the packaged NOTICE.
