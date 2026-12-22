use crate::model::Hint;
use crate::parser::{contains_ci, strip_ci};

/// 只看完整段，避免为大小写折叠与分段分配整串和数组。
fn has(text: &str, token: &str) -> bool {
    text.split('_').any(|s| s.eq_ignore_ascii_case(token))
}

/// HUD 和公共系统里的 Kill/Attack 描述的是提示，不能套用英雄动作。
pub fn classify(name: &str, category: &str) -> Hint<'static> {
    let mut parts = name.split('_').skip(1);
    let kind = parts.next().unwrap_or_default();
    let subject = parts.next().unwrap_or_default();
    let system = category.split('_').next().unwrap_or_default();
    if has(category, "hud") || has(name, "hud") || subject.eq_ignore_ascii_case("ui") {
        let detail = if contains_ci(category, "voicechat") {
            "voice_chat"
        } else if has(name, "pings") || has(name, "ping") {
            "ping"
        } else if has(name, "attackfail") {
            "attack_failed"
        } else if has(name, "chat") {
            "chat"
        } else {
            ""
        };
        return Hint::new("interface").detail(detail);
    }
    let is = |key| system.eq_ignore_ascii_case(key);
    Hint::new(if is("announcer") {
        "announcer"
    } else if is("items") {
        "item"
    } else if strip_ci(category, "misc_emotes").is_some() {
        "emote"
    } else if is("mus") || is("music") || kind.eq_ignore_ascii_case("mus") {
        "music"
    } else if is("env") {
        if contains_ci(category, "buildings") {
            "building"
        } else {
            "environment"
        }
    } else if is("npc") {
        if contains_ci(category, "minions") {
            "minion"
        } else {
            "map_unit"
        }
    } else if is("mode") {
        if has(name, "augment") {
            "augment"
        } else if has(category, "ultimates") {
            "ultimate_ability"
        } else if subject.eq_ignore_ascii_case("env") {
            "environment"
        } else {
            "mode"
        }
    } else if category.eq_ignore_ascii_case("misc_gameplay_sfx") {
        if subject.eq_ignore_ascii_case("perks") {
            "rune"
        } else if strip_ci(subject, "summoner").is_some() {
            "summoner_spell"
        } else {
            "match"
        }
    } else if strip_ci(category, "misc_event").is_some() {
        "event"
    } else if category.eq_ignore_ascii_case("misc_global_sfx")
        && subject.eq_ignore_ascii_case("practicedummy")
    {
        "map_unit"
    } else {
        "other"
    })
}
