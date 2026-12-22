/// 按稳定标签分组。宿主完成名单校正后可再次计算。
pub fn group_id(tag: &str, champion: bool) -> &'static str {
    if champion {
        match tag {
            "attack" | "kill" | "assist" => "combat",
            "P" | "Q" | "W" | "E" | "R" | "ability" => "ability",
            "first_encounter" | "dialogue" | "interaction" => "interaction",
            "movement" | "idle" | "recall" | "death" | "respawn" => "action",
            "shop" | "item" | "ping" | "level_up" | "interface" => "match",
            "music" => "music",
            _ => "other",
        }
    } else {
        match tag {
            "interface" | "announcer" | "emote" => "ui_alerts",
            "item" | "rune" | "summoner_spell" | "augment" | "ultimate_ability" => "gameplay",
            "environment" | "building" | "minion" | "map_unit" | "music" => "scene",
            "event" | "match" | "mode" => "mode",
            _ => "other",
        }
    }
}
