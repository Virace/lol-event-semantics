//! 离线解析当前声明，保留原名、动作线索与独立的检索证据。

#![cfg_attr(not(feature = "json"), no_std)]

mod champion;
mod group;
mod map;
mod model;
mod parser;
mod skill;
mod structure;
mod targets;

pub use group::group_id;
#[cfg(feature = "json")]
pub use model::Event;
use model::Hint;
pub use model::{Analysis, Marker, Scope};
pub use structure::{Structure, parse_structure};
pub use targets::{Step, Target, resolve_target};

pub const VERSION: &str = env!("CARGO_PKG_VERSION");
pub const PROTOCOL: u32 = 1;

/// 解析单条声明，未知和不支持的范围保留原名占位。
#[cfg(feature = "json")]
pub fn parse(event: &Event) -> Analysis<'_> {
    parse_fields(&event.raw_event_name, &event.category, &event.scope)
}

fn is_tft(s: &str) -> bool {
    s.as_bytes()
        .windows(3)
        .any(|part| matches!(part, [b'T' | b't', b'F' | b'f', b'T' | b't']))
}

fn excluded(name: &str, category: &str, scope: &Scope<impl AsRef<str>>) -> bool {
    is_tft(name)
        || is_tft(category)
        || matches!(scope, Scope::Champion { alias } if is_tft(alias.as_ref()))
}

/// 仅返回检索证据。范围与排除规则与完整解析一致。
pub fn skill_marker<'a>(
    name: &'a str,
    category: &str,
    scope: &Scope<impl AsRef<str>>,
) -> Option<Marker<'a>> {
    let Scope::Champion { alias } = scope else {
        return None;
    };
    let alias = alias.as_ref();
    let marker = skill::marker(name, alias)?;
    (!alias.trim().is_empty() && !excluded(name, category, scope)).then_some(marker)
}

/// 直接借用绑定传入的字符串，返回的动态片段只指向原名。
pub fn parse_fields<'a>(
    name: &'a str,
    category: &str,
    scope: &Scope<impl AsRef<str>>,
) -> Analysis<'a> {
    let mut marker = None;
    let excluded = excluded(name, category, scope).then_some("tft");
    let hint = match scope {
        _ if excluded.is_some() => Hint::new("other"),
        Scope::Champion { alias } if !alias.as_ref().trim().is_empty() => {
            let alias = alias.as_ref();
            marker = skill::marker(name, alias);
            match marker
                .as_ref()
                .and_then(|m| skill::slot(m.slot.as_bytes()[0]))
            {
                Some(slot) => Hint::new(slot),
                None => champion::classify(name, alias),
            }
        }
        Scope::Map => map::classify(name, category),
        _ => Hint::new("other"),
    };
    let (target_alias, target_skin) = parser::target_parts(hint.target);
    Analysis {
        raw_event_name: name,
        excluded,
        tag: hint.tag,
        group: group_id(hint.tag, matches!(scope, Scope::Champion { .. })),
        detail: hint.detail,
        slot: match hint.tag {
            "P" | "Q" | "W" | "E" | "R" => hint.tag,
            _ => "",
        },
        marker,
        target: hint.target,
        target_alias,
        target_skin,
    }
}

/// 仅对协议错误返回失败，未知事件和相同声明各自保留一行。
#[cfg(feature = "json")]
pub fn parse_batch_json(input: &[u8]) -> Result<Vec<u8>, serde_json::Error> {
    let events: Vec<Event> = serde_json::from_slice(input)?;
    let results: Vec<_> = events.iter().map(parse).collect();
    serde_json::to_vec(&results)
}
