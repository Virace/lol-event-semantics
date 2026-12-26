# lol-audio-event-semantics

Classify League of Legends audio event names offline on standard CPython
3.10+. The native module uses the same Rust rules as the WebAssembly package.
It needs no game files, network access or Python runtime dependencies.

```sh
uv add lol-audio-event-semantics
```

Prebuilt wheels cover Windows x64, Linux (manylinux2014 x86_64 and
aarch64) and macOS 11+ on Apple Silicon. On Intel Macs, install Rust,
Cargo and the Xcode Command Line Tools before building from source.

```python
from lol_audio_event_semantics import parse, resolve_targets, skill_markers

event = {
    "raw_event_name": "Play_vo_AkaliSkin102_FirstEncounter3DEvelynnSkin65",
    "category": "Akali_Skin102_VO",
    "scope": {"kind": "champion", "alias": "Akali"},
}
row = parse(event)
assert row["target"] == "EvelynnSkin65"
assert resolve_targets([row["target"]], ["Evelynn"]) == [
    [{"kind": "specific_skin", "alias": "Evelynn", "skin": "65"}]
]
assert skill_markers([event]) == [row["marker"]]
```

`parse_many(events)` preserves input order, duplicates and original names.
Keep the host classification and group when `excluded == "tft"`.
Verify skin numbers against the current client before displaying them.

For optional action details, use `parse_structures` (since 0.1.1).
It returns one result per input and leaves the classification unchanged.

```python
from lol_audio_event_semantics import parse_structures

attack, = parse_structures([{
    "raw_event_name": "Play_sfx_Annie_AnnieBasicAttack2_OnHit",
    "category": "Annie_Base_SFX",
    "scope": {"kind": "champion", "alias": "Annie"},
}])
assert attack and attack["variant"] == "2" and attack["phase"] == "hit"
```

An unrecognized structure, control event or excluded scope yields `None`.
Keep the original row and fall back to its classification or raw name.

For diagnostics, record `__version__` (Python package), `CORE_VERSION` (Rust
rules) and `PROTOCOL` (data format). The Web package has its own version.

[Full API and build instructions](https://github.com/Virace/lol-event-semantics/tree/main/core)
· [Source](https://github.com/Virace/lol-event-semantics)
· [AGPL-3.0-only](https://github.com/Virace/lol-event-semantics/blob/main/LICENSE)

This is an independent community project. Riot Games does not endorse or sponsor it.
See the packaged NOTICE and THIRD_PARTY_NOTICES.
