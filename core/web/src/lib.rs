//! 仅供单线程 wasm32 实例使用。每次同步调用期间不回调宿主。
#![cfg(target_arch = "wasm32")]
#![no_std]

use core::arch::wasm32;
use lol_event_core::{
    Scope, Step, Target, parse_fields, parse_structure, resolve_target, skill_marker,
};

type Span = [u32; 2];
type Fields = [Span; 18];
const EMPTY: Fields = [[0; 2]; 18];
static mut RESULTS: Fields = EMPTY;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    wasm32::unreachable()
}

unsafe extern "C" {
    static __heap_base: u8;
}

/// 此模块无分配器，链接器保留的栈和静态数据之后全部用于输入。
#[unsafe(no_mangle)]
pub extern "C" fn input_start() -> usize {
    (&raw const __heap_base) as usize
}

/// 仅在回调内借用输入，先检查线性内存边界，禁止跨调用持有切片。
fn with_input(len: usize, run: impl FnOnce(&str) -> bool) -> bool {
    let start = input_start();
    if len > isize::MAX as usize
        || (start as u64 + len as u64) > wasm32::memory_size::<0>() as u64 * 65536
    {
        return false;
    }
    // SAFETY: 该范围完全位于当前实例的输入区，内存由 WASM 初始化，执行期间 JS 不写入。
    let bytes = unsafe { core::slice::from_raw_parts(start as *const u8, len) };
    core::str::from_utf8(bytes).is_ok_and(run)
}

fn publish(fields: Fields) {
    // SAFETY: 实例间不共享内存。JS 只在同步调用结束后读取静态输出区。
    unsafe { RESULTS = fields };
}

/// 输出引用静态标签或本次输入的子串，JS 在下次调用前读完。
fn span(text: &str) -> Span {
    [text.as_ptr() as u32, text.len() as u32]
}

#[unsafe(no_mangle)]
pub extern "C" fn protocol() -> u32 {
    lol_event_core::PROTOCOL
}

#[unsafe(no_mangle)]
pub extern "C" fn fields() -> *mut Fields {
    let mut fields = EMPTY;
    fields[0] = span(lol_event_core::VERSION);
    publish(fields);
    &raw mut RESULTS
}

#[unsafe(no_mangle)]
pub extern "C" fn group_id(length: usize, champion: bool) -> bool {
    with_input(length, |tag| {
        let mut fields = EMPTY;
        fields[0] = span(lol_event_core::group_id(tag, champion));
        publish(fields);
        true
    })
}

fn with_event(
    name_end: usize,
    category_end: usize,
    end: usize,
    kind: u32,
    run: impl FnOnce(&str, &str, Scope<&str>),
) -> bool {
    with_input(end, |text| {
        let (Some(name), Some(category), Some(alias)) = (
            text.get(..name_end),
            text.get(name_end..category_end),
            text.get(category_end..),
        ) else {
            return false;
        };
        let scope = match kind {
            1 => Scope::Champion { alias },
            2 => Scope::Map,
            _ => Scope::Unknown,
        };
        run(name, category, scope);
        true
    })
}

/// 前九项是静态标签，其余是原名片段。动作为空表示整条无结果。
#[unsafe(no_mangle)]
pub extern "C" fn structure(name_end: usize, category_end: usize, end: usize, kind: u32) -> bool {
    with_event(
        name_end,
        category_end,
        end,
        kind,
        |name, category, scope| {
            let Some(row) = parse_structure(name, category, &scope) else {
                publish(EMPTY);
                return;
            };
            publish([
                span(row.action),
                span(row.slot),
                span(row.phase),
                span(row.component),
                span(row.segment),
                span(row.side),
                span(row.condition),
                span(row.dimension),
                span(row.distance),
                span(row.subject),
                span(row.variant),
                span(row.spell_variant),
                span(row.phase_variant),
                span(row.target),
                span(row.cue),
                span(row.cue_id),
                span(row.chat_id),
                span(row.take),
            ]);
        },
    )
}

/// 0..4 和 12 是静态标签，4..7 是目标段，7..12 是检索证据。
#[unsafe(no_mangle)]
pub extern "C" fn analyze(
    name_end: usize,
    category_end: usize,
    end: usize,
    kind: u32,
    markers_only: bool,
) -> bool {
    with_event(
        name_end,
        category_end,
        end,
        kind,
        |name, category, scope| {
            let mut fields = EMPTY;
            let marker = if markers_only {
                skill_marker(name, category, &scope)
            } else {
                let data = parse_fields(name, category, &scope);
                fields[0] = span(data.tag);
                fields[1] = span(data.group);
                fields[2] = span(data.detail);
                fields[3] = span(data.slot);
                fields[4] = span(data.target);
                fields[5] = span(data.target_alias);
                fields[6] = span(data.target_skin.unwrap_or_default());
                fields[12] = span(data.excluded.unwrap_or_default());
                data.marker
            };
            if let Some(m) = marker {
                fields[7] = span(m.action);
                fields[8] = span(m.kind);
                fields[9] = span(m.subject.unwrap_or_default());
                fields[10] = span(m.marker);
                fields[11] = span(m.slot);
            }
            publish(fields);
        },
    )
}

/// 名单只写入一次。输入末尾的对齐空间按 token 字节数复用，返回原名单下标。
#[unsafe(no_mangle)]
pub extern "C" fn resolve(roster_end: usize, end: usize) -> bool {
    with_input(end, |text| {
        let Some((roster, token)) = text.split_at_checked(roster_end) else {
            return false;
        };
        let start = (input_start() + end).next_multiple_of(align_of::<Step>());
        let size = token.len() as u64 * size_of::<Step>() as u64;
        if size > isize::MAX as u64
            || start as u64 + size > wasm32::memory_size::<0>() as u64 * 65536
        {
            return false;
        }
        // SAFETY: 已检查对齐、长度及内存上界，且不与 text 重叠。Step 仅含两个 usize，
        // 任意初始位模式均有效，调用期间没有其他引用访问该区域。
        let steps = unsafe { core::slice::from_raw_parts_mut(start as *mut Step, token.len()) };
        let mut fields = EMPTY;
        match resolve_target(token, roster.split('\0'), steps) {
            Target::Subject { kind, key } => {
                fields[0] = span(kind);
                fields[1] = span(key);
            }
            Target::Skin { index, skin } => {
                fields[2] = span(skin);
                fields[3][0] = index as u32;
            }
            Target::Champions(names) => {
                fields[3] = [names.as_ptr() as u32, names.len() as u32];
            }
        }
        publish(fields);
        true
    })
}
