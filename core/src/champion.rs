use crate::model::Hint;
use crate::parser::{body, digits, strip_ci};
use crate::skill;

pub fn classify<'a>(name: &'a str, alias: &str) -> Hint<'a> {
    let Some(mut body) = body(name, alias) else {
        return Hint::new(
            if ["play_sfx_hud_", "stop_sfx_hud_"]
                .iter()
                .any(|p| strip_ci(name, p).is_some())
            {
                "interface"
            } else if ["play_mus_", "stop_mus_", "mus_"]
                .iter()
                .any(|p| strip_ci(name, p).is_some())
            {
                "music"
            } else {
                "other"
            },
        );
    };
    let (first, _) = body.split_once('_').unwrap_or((body, ""));
    if first.eq_ignore_ascii_case("hud") || first.eq_ignore_ascii_case("ui") {
        return Hint::new("interface");
    }
    if let Some(rest) = strip_ci(body, alias) {
        body = rest;
        // VO 后也可能出现动作名。交由宿主按同版本名单判定是否属于对话。
        if strip_ci(name, "play_vo_").is_some()
            && let Some(target) = body
                .strip_prefix("VO")
                .and_then(|s| s.strip_suffix("_OnBuffCast"))
            && !target.is_empty()
            && target.bytes().all(|b| b.is_ascii_alphabetic())
        {
            return Hint::new("other").target(target);
        }
    }
    let head = body.split('_').next().unwrap_or_default();
    if let Some(suffix) = strip_ci(head, "idle")
        && (digits(suffix)
            || [
                "in", "out", "in2d", "out2d", "in3d", "out3d", "in5d", "out5d",
            ]
            .iter()
            .any(|v| suffix.eq_ignore_ascii_case(v)))
    {
        return Hint::new("idle");
    }
    for (prefix, detail) in [
        ("basicattack", "basic_attack"),
        ("critattack", "critical_strike"),
    ] {
        if strip_ci(body, prefix).is_some_and(skill::boundary) {
            return Hint::new("attack").detail(detail);
        }
    }
    if head == "AttackP"
        || head
            .strip_prefix("RangedAttack")
            .is_some_and(|s| s.is_empty() || digits(s))
    {
        return Hint::new("attack");
    }
    // 只认动作段起始处的完整单词，Chat 的对象段也可能包含 Attack。
    let end = head.bytes().take_while(u8::is_ascii_alphabetic).count();
    let (verb, suffix) = head.split_at(end);
    let token = match suffix.as_bytes() {
        [] => "",
        [b'2' | b'3' | b'5', b'D', ..] => &suffix[2..],
        _ => return Hint::new("other"),
    };
    // 只转换已定界的 ASCII 动作词，长于最长动作的未知词不必分配。
    let mut word = [0; "joketauntresponse".len()];
    let Some(bytes) = word.get_mut(..verb.len()) else {
        return Hint::new("other");
    };
    bytes.copy_from_slice(verb.as_bytes());
    bytes.make_ascii_lowercase();
    action(core::str::from_utf8(bytes).unwrap_or_default(), token)
}

fn action<'a>(verb: &str, token: &'a str) -> Hint<'a> {
    let (tag, detail) = match verb {
        "firstencounter" => ("first_encounter", ""),
        "kill" => ("kill", ""),
        "killchampion" => ("kill", "champion"),
        "attack" => ("attack", ""),
        "attackchampion" => ("attack", "champion"),
        "assist" => ("assist", ""),
        "taunt" => ("interaction", "taunt"),
        "tauntresponse" => ("interaction", "taunt_response"),
        "joke" => ("interaction", "joke"),
        "jokeresponse" => ("interaction", "joke_response"),
        "joketauntresponse" => ("interaction", "joke_taunt_response"),
        "masteryresponse" => ("interaction", "mastery_response"),
        "laugh" => ("interaction", "laugh"),
        "dance" => ("interaction", "dance"),
        "interaction" => ("interaction", ""),
        "recall" => ("recall", ""),
        "respawn" => ("respawn", ""),
        "die" | "death" => ("death", ""),
        "homeguard" => ("movement", "homeguard"),
        "firstmove" => ("movement", "first_move"),
        "moveorder" => ("movement", "move_order"),
        "move" => ("movement", ""),
        "ping" => ("ping", ""),
        "chat" => ("dialogue", ""),
        "shop" => ("shop", ""),
        "buyitem" => ("item", "buy"),
        "useitem" => ("item", "use"),
        "spell" => ("ability", ""),
        "levelup" => ("level_up", ""),
        "idle" => ("idle", ""),
        _ => return Hint::new("other"),
    };
    let hint = Hint::new(tag).detail(detail);
    if token.is_empty() || token == "General" {
        return if token == "General" && detail.is_empty() {
            hint.detail("generic")
        } else {
            hint
        };
    }
    if tag == "dialogue" {
        let near = token.strip_suffix("Near").unwrap_or(token);
        return hint.target(near.strip_suffix("Far").unwrap_or(near));
    }
    if tag == "movement" {
        for (prefix, detail) in [
            ("FirstAlly", "first_move_ally"),
            ("FirstEnemy", "first_move_enemy"),
        ] {
            if let Some(target) = token.strip_prefix(prefix).filter(|s| !s.is_empty()) {
                return hint.detail(detail).target(target);
            }
        }
    }
    if tag == "ability"
        && let Some(slot) = skill::slot(token.as_bytes()[0])
        && skill::boundary(&token[1..])
    {
        return Hint::new(slot).detail(if token.ends_with("RankOne") {
            "ability_rank_up"
        } else {
            ""
        });
    }
    let resolved = match (tag, token) {
        ("kill", "Double") => "double_kill",
        ("kill", "Triple") => "triple_kill",
        ("kill", "Quadra") => "quadra_kill",
        ("kill", "Penta") => "penta_kill",
        ("kill", "First") => "first_kill",
        ("kill", "Ace") => "ace",
        ("movement", "Long") => "long_distance",
        ("movement", "First") => "first_move",
        ("movement", "Standard") => "standard",
        ("movement", "River") => "river",
        ("movement", "Jungle") => "jungle",
        ("movement", "RReady") => "ultimate_ready",
        ("ping", "AssistMe") => "assist_me",
        ("ping", "Danger") => "danger",
        ("ping", "EnemyMissing") => "enemy_missing",
        ("ping", "OnMyWay") => "on_my_way",
        ("ping", "Target") => "target",
        ("ability", "RankUpGeneral") => "ability_rank_up",
        ("item", "GuardianAngelR") => "guardian_angel",
        (
            "first_encounter" | "kill" | "attack" | "assist" | "interaction" | "respawn"
            | "movement",
            _,
        ) => return hint.target(token),
        _ => detail,
    };
    hint.detail(resolved)
}
