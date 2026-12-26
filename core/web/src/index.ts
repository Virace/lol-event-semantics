declare const __PACKAGE_VERSION__: string;

export type Scope = { kind: 'champion'; alias: string } | { kind: 'map' | 'unknown' };
export interface Event {
  raw_event_name: string;
  category: string;
  scope: Scope;
}

export interface Marker {
  action: string;
  kind: string;
  subject: string | null;
  marker: string;
  slot: string;
}

export interface Analysis {
  raw_event_name: string;
  excluded: 'tft' | null;
  tag: string;
  group: string;
  detail: string;
  slot: '' | 'P' | 'Q' | 'W' | 'E' | 'R';
  marker: Marker | null;
  target: string;
  target_alias: string;
  target_skin: string | null;
}

// 对应 Rust structure 的静态标签与原名片段。后者绝不能按内存地址缓存。
const labelsOfStructure = ['slot', 'phase', 'component', 'segment', 'side', 'condition', 'dimension', 'distance'] as const;
const partsOfStructure = ['variant', 'spell_variant', 'phase_variant', 'target', 'cue', 'cue_id', 'chat_id', 'take'] as const;

/** 整名中的显式结构。未出现的细节省略，编号保留原始拼写。 */
export type Structure = {
  raw_event_name: string;
  subject: string | null;
  action: string;
} & Partial<Record<typeof labelsOfStructure[number] | typeof partsOfStructure[number], string>>;

export type Candidate =
  | { kind: 'champion'; alias: string }
  | { kind: 'specific_skin'; alias: string; skin: string }
  | { kind: 'skin_line' | 'region' | 'monster'; key: string };

interface Native extends WebAssembly.Exports {
  memory: WebAssembly.Memory;
  protocol(): number;
  fields(): number;
  input_start(): number;
  analyze(nameEnd: number, categoryEnd: number, end: number, kind: number, markersOnly: number): number;
  structure(nameEnd: number, categoryEnd: number, end: number, kind: number): number;
  resolve(rosterEnd: number, end: number): number;
  group_id(length: number, champion: number): number;
}

/** 传入同包的 WASM 字节或模块。实例独立复用缓冲区，无需联网。 */
export async function createCore(source: BufferSource | WebAssembly.Module) {
  const module = source instanceof WebAssembly.Module ? source : await WebAssembly.compile(source);
  const wasm = (await WebAssembly.instantiate(module)).exports as Native;
  if (wasm.protocol() !== 1 || !wasm.fields || !wasm.resolve || !wasm.structure) throw new Error('不兼容的事件协议');
  const encoder = new TextEncoder();
  const decoder = new TextDecoder('utf-8', { ignoreBOM: true });
  const output = wasm.fields();
  const labels = new Map<number, string>();
  let bytes = new Uint8Array(0);
  let fields: Uint32Array;

  // 仅扩容时可能发生 memory.grow，此时重建两个视图。
  function ensure(length: number) {
    if (length <= bytes.length) return;
    const capacity = Math.max(length, 1024, 2 * bytes.length);
    if (capacity > 0x7fffffff) throw new RangeError('输入超长');
    const ptr = wasm.input_start();
    const missing = ptr + capacity - wasm.memory.buffer.byteLength;
    if (missing > 0) wasm.memory.grow(Math.ceil(missing / 65536));
    bytes = new Uint8Array(wasm.memory.buffer, ptr);
    fields = new Uint32Array(wasm.memory.buffer, output, 36);
  }

  function write(text: string, offset: number) {
    for (let i = 0; i < text.length; i++) {
      const c = text.charCodeAt(i);
      if (c > 127) {
        if (/[\ud800-\udfff]/u.test(text)) throw new TypeError('无效的 Unicode');
        return offset + encoder.encodeInto(text, bytes.subarray(offset)).written;
      }
      bytes[offset + i] = c;
    }
    return offset + text.length;
  }

  // 只缓存内核返回的静态标签，原名和目标片段不进入缓存。
  function label(i: number): string {
    const ptr = fields[2 * i], length = fields[2 * i + 1];
    if (!length) return '';
    const key = ptr * 256 + length;
    let text = labels.get(key);
    if (text === undefined) {
      text = decoder.decode(new Uint8Array(wasm.memory.buffer, ptr, length));
      labels.set(key, text);
    }
    return text;
  }

  ensure(1);
  const coreVersion = label(0);

  function groupId(tag: string, champion: boolean): string {
    if (typeof tag !== 'string' || typeof champion !== 'boolean') throw new TypeError('无效的分组参数');
    ensure(3 * tag.length);
    if (!wasm.group_id(write(tag, 0), Number(champion))) throw new TypeError('无效的标签');
    return label(0);
  }

  type Mode = 'classification' | 'markers' | 'structures';
  function analyze(event: Event, mode: Mode): Analysis | Marker | Structure | null {
    const { raw_event_name: name, category, scope } = event;
    const kind = scope.kind;
    const alias = kind === 'champion' ? scope.alias : '';
    if (typeof name !== 'string' || typeof category !== 'string' || typeof alias !== 'string'
        || (kind !== 'champion' && kind !== 'map' && kind !== 'unknown')
        || Object.keys(event).length !== 3 || Object.keys(scope).length !== (kind === 'champion' ? 2 : 1)) {
      throw new TypeError('无效的事件声明');
    }
    ensure(3 * (name.length + category.length + alias.length));
    const n = write(name, 0), c = write(category, n), end = write(alias, c);
    const scopeId = kind === 'champion' ? 1 : kind === 'map' ? 2 : 0;
    const valid = mode === 'structures' ? wasm.structure(n, c, end, scopeId)
      : wasm.analyze(n, c, end, scopeId, Number(mode === 'markers'));
    if (!valid) {
      throw new TypeError('无效的事件编码');
    }

    // 原名为 ASCII 时，UTF-8 字节偏移可直接作为字符串下标。
    function part(i: number) {
      const start = fields[2 * i] - bytes.byteOffset, length = fields[2 * i + 1];
      if (!length) return '';
      return n === name.length ? name.slice(start, start + length)
        : decoder.decode(bytes.subarray(start, start + length));
    }
    if (mode === 'structures') {
      if (!fields[1]) return null;
      const result: Structure = { raw_event_name: name, action: label(0), subject: part(9) || null };
      for (let i = 0; i < labelsOfStructure.length; i++) {
        if (fields[2 * i + 3]) result[labelsOfStructure[i]] = label(i + 1);
      }
      for (let i = 0; i < partsOfStructure.length; i++) {
        if (fields[2 * i + 21]) result[partsOfStructure[i]] = part(i + 10);
      }
      return result;
    }
    const marker = fields[15] ? {
      action: part(7), kind: part(8), subject: part(9) || null, marker: part(10), slot: part(11),
    } : null;
    if (mode === 'markers') return marker;
    return {
      raw_event_name: name,
      excluded: (label(12) || null) as Analysis['excluded'],
      tag: label(0), group: label(1), detail: label(2), slot: label(3) as Analysis['slot'],
      target: part(4), target_alias: part(5), target_skin: part(6) || null,
      marker,
    };
  }

  function parse(event: Event): Analysis {
    return analyze(event, 'classification') as Analysis;
  }

  function batch(events: readonly Event[], mode: Mode) {
    if (!Array.isArray(events)) throw new TypeError('需要事件数组');
    const results = new Array<Analysis | Marker | Structure | null>(events.length);
    for (let i = 0; i < events.length; i++) results[i] = analyze(events[i], mode);
    return results;
  }

  function parseMany(events: readonly Event[]): Analysis[] {
    return batch(events, 'classification') as Analysis[];
  }

  /** 按需提取结构，不改变分类。无法完整判定时返回 null 占位。 */
  function parseStructures(events: readonly Event[]): (Structure | null)[] {
    return batch(events, 'structures') as (Structure | null)[];
  }

  /** 仅取检索证据，未命中保留 null。 */
  function skillMarkers(events: readonly Event[]): (Marker | null)[] {
    return batch(events, 'markers') as (Marker | null)[];
  }

  /** 每个完整对象段对应一行，指定皮肤仍须在当前客户端核实。 */
  function resolveTargets(tokens: readonly string[], championAliases: readonly string[]): Candidate[][] {
    if (!Array.isArray(tokens) || !Array.isArray(championAliases)) throw new TypeError('需要字符串数组');
    for (const alias of championAliases) {
      if (typeof alias !== 'string' || alias.includes('\0')) throw new TypeError('无效的英雄内部名');
    }
    const roster = championAliases.join('\0');
    ensure(3 * roster.length);
    const offset = write(roster, 0);
    const results: Candidate[][] = [];
    for (const token of tokens) {
      if (typeof token !== 'string') throw new TypeError('需要字符串对象段');
      // 输入最多每个 UTF-16 码元 3 字节，每个输入字节预留一个双 u32 的 Step。
      ensure(offset + 27 * token.length + 4);
      if (!wasm.resolve(offset, write(token, offset))) throw new TypeError('无效的对象编码');
      if (fields[1]) {
        results.push([{ kind: label(0) as 'skin_line' | 'region' | 'monster', key: label(1) }]);
      } else if (fields[5]) {
        results.push([{ kind: 'specific_skin', alias: championAliases[fields[6]], skin: token.slice(-fields[5]) }]);
      } else {
        const indices = new Uint32Array(wasm.memory.buffer, fields[6], fields[7] * 2);
        const row: Candidate[] = [];
        for (let i = 0; i < indices.length; i += 2) row.push({ kind: 'champion', alias: championAliases[indices[i]] });
        results.push(row);
      }
    }
    return results;
  }

  return { version: __PACKAGE_VERSION__, coreVersion, protocol: wasm.protocol(), groupId, parseMany, parse, parseStructures, skillMarkers, resolveTargets };
}
