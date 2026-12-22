#[cfg(feature = "json")]
use serde::{Deserialize, Serialize};

/// 范围由调用者确认。未知来源不能直接套用地图规则。
#[derive(Debug)]
#[cfg_attr(
    feature = "json",
    derive(Deserialize),
    serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)
)]
pub enum Scope<T> {
    Champion { alias: T },
    Map,
    Unknown,
}

/// 一次声明。哈希、位置和来源身份留在宿主。
#[cfg(feature = "json")]
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Event {
    pub raw_event_name: String,
    pub category: String,
    pub scope: Scope<String>,
}

/// 技能检索必须能还原原始匹配段，不能从分类槽位构造。
#[derive(Debug)]
#[cfg_attr(feature = "json", derive(Serialize))]
pub struct Marker<'a> {
    pub action: &'a str,
    pub kind: &'a str,
    pub subject: Option<&'a str>,
    pub marker: &'a str,
    pub slot: &'a str,
}

/// 仅提供初判。候选代号未经过当前客户端的名单核实。
#[derive(Debug)]
#[cfg_attr(feature = "json", derive(Serialize))]
pub struct Analysis<'a> {
    pub raw_event_name: &'a str,
    pub excluded: Option<&'static str>,
    pub tag: &'static str,
    pub group: &'static str,
    pub detail: &'static str,
    pub slot: &'static str,
    pub marker: Option<Marker<'a>>,
    pub target: &'a str,
    pub target_alias: &'a str,
    pub target_skin: Option<&'a str>,
}

pub(crate) struct Hint<'a> {
    pub tag: &'static str,
    pub detail: &'static str,
    pub target: &'a str,
}

impl<'a> Hint<'a> {
    pub fn new(tag: &'static str) -> Self {
        Self {
            tag,
            detail: "",
            target: "",
        }
    }

    pub fn detail(self, detail: &'static str) -> Self {
        Self { detail, ..self }
    }

    pub fn target(self, target: &'a str) -> Self {
        Self { target, ..self }
    }
}
