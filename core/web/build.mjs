import { execFileSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import binaryen from 'binaryen';
import { transformSync } from 'esbuild';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import { join, resolve } from 'node:path';
import { homedir } from 'node:os';

// npm 与 Cargo 必须标识同一份内核。使用 Cargo 的实际输出目录，兼容自定义 target。
const metadata = JSON.parse(execFileSync('cargo', ['metadata', '--locked', '--no-deps', '--format-version', '1']));
const { version } = JSON.parse(readFileSync('package.json', 'utf8'));
if (metadata.packages.find(p => p.name === 'lol-event-core')?.version !== version) {
  throw new Error('请先同步 Core 与 npm 版本');
}
const target = 'wasm32-unknown-unknown';
const cargo = process.env.CARGO_HOME || join(homedir(), '.cargo');
const sysroot = execFileSync('rustc', ['--print', 'sysroot'], { encoding: 'utf8' }).trim();
const flags = [`--remap-path-prefix=${cargo}=crates`, `--remap-path-prefix=${resolve('..')}=.`,
  `--remap-path-prefix=${sysroot}=rust`];
execFileSync('cargo', ['build', '--locked', '--target', target, '--profile', 'web',
  '--config', `target.${target}.rustflags=${JSON.stringify(flags)}`], { stdio: 'inherit' });
// 只交付压缩后的 JS 与 WASM，构建工具不进入运行时。
const js = transformSync(readFileSync('pkg/index.js'), { minify: true, target: 'es2022' }).code;
let wasm = readFileSync(join(metadata.target_directory, target, 'web', 'lol_event_core_web.wasm'));
const module = binaryen.readBinary(wasm);
const f = binaryen.Features;
module.setFeatures(f.MutableGlobals | f.BulkMemory | f.BulkMemoryOpt | f.SignExt |
  f.NontrappingFPToInt | f.Multivalue | f.ReferenceTypes);
binaryen.setOptimizeLevel(2);
binaryen.setShrinkLevel(2);
for (;;) {
  module.optimize();
  const next = module.emitBinary();
  if (next.length >= wasm.length) break;
  wasm = next;
}
module.dispose();
if (!WebAssembly.validate(wasm)) throw new Error('无效的 WASM');
writeFileSync('pkg/core.wasm', wasm);
writeFileSync('pkg/index.js', js);
console.log('WASM/JS/gzip/Brotli (bytes)', wasm.length, Buffer.byteLength(js),
  gzipSync(wasm).length + gzipSync(js).length, brotliCompressSync(wasm).length + brotliCompressSync(js).length);
mkdirSync('../../dist/core/web', { recursive: true });
