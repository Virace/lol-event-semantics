//! 语音动作按整段匹配。对话目标和动作段保留原拼写，交给宿主核实对象。
use super::{Structure, identifier, numbered};
use crate::{parser::digits, skill};

pub(super) fn parse<'a>(cue: &'a str, row: &mut Structure<'a>) -> Option<()> {
    if cue.starts_with("Chat3D") {
        let (word, tail) = cue.split_once('_')?;
        return dialogue(word, tail, row);
    }
    if cue.starts_with("Spell") {
        return voice_spell(cue, row);
    }
    if let Some(target) = cue
        .strip_prefix("With")
        .and_then(|t| t.strip_suffix("Dance3D"))
        && identifier(target)
    {
        row.action = "dance";
        row.condition = "with";
        row.dimension = "3D";
        row.target = target;
        return Some(());
    }
    let (word, tail) = cue.split_at(cue.find(|c: char| c.is_ascii_digit())?);
    let (dimension, detail) = tail.split_at_checked(2)?;
    row.dimension = match dimension {
        "2D" => "2D",
        "3D" => "3D",
        _ => return None,
    };
    let (action, condition) = match (word, dimension, detail) {
        ("Attack", "2D", "General") => ("attack", "general"),
        ("Death", "3D", "") => ("death", ""),
        ("Dance", "3D", "General") => ("dance", "general"),
        ("Joke", "3D", "General") => ("joke", "general"),
        ("Taunt", "3D", "General") => ("taunt", "general"),
        ("Laugh", "3D", "General") => ("laugh", "general"),
        ("Recall", "3D", "General") => ("recall", "general"),
        ("Respawn", "2D", "General") => ("respawn", "general"),
        ("TauntResponse", "3D", "General") => ("taunt_response", "general"),
        ("JokeResponse", "3D", "General") => ("joke_response", "general"),
        ("DanceResponse", "3D", "General") => ("dance_response", "general"),
        ("FirstEncounter", _, "General") => ("first_encounter", "general"),
        ("FirstEncounter", _, token) if identifier(token) => {
            row.target = token;
            ("first_encounter", "")
        }
        ("Move", "2D", "First") => ("move", "first_move"),
        ("Move", "2D", "Long") => ("move", "long_move"),
        ("Move", "2D", "Standard") => ("move", "standard"),
        ("Kill", "3D", "General") => ("kill", "general"),
        ("Kill", "3D", "First") => ("kill", "first_kill"),
        ("Kill", "3D", "Double") => ("kill", "double_kill"),
        ("Kill", "3D", "Triple") => ("kill", "triple_kill"),
        ("Kill", "3D", "Quadra") => ("kill", "quadra_kill"),
        ("Kill", "3D", "Penta") => ("kill", "penta_kill"),
        ("Assist", "3D", "General") => ("assist", "general"),
        ("Ping", _, "OnMyWay") => ("ping", "on_my_way"),
        ("Ping", _, "AssistMe") => ("ping", "assist_me"),
        ("Ping", _, "Danger") => ("ping", "danger"),
        ("Ping", _, "EnemyMissing") => ("ping", "enemy_missing"),
        ("Shop", "2D", "Open") => ("shop_open", "open"),
        ("Shop", "2D", "Close") => ("shop_close", "close"),
        ("UseItem", "2D", "Potion" | "HealthPotion") => ("use_item", "potion"),
        ("UseItem", "2D", "Ward") => ("use_item", "ward"),
        ("BuyItem", "2D", "General") => ("buy_item", "general"),
        ("LevelUp", "2D", "General") => ("level_up", "general"),
        ("LevelUp", "2D", "Six") => ("level_up", "six"),
        ("LevelUp", "2D", "Eleven") => ("level_up", "eleven"),
        ("LevelUp", "2D", "Fifteen") => ("level_up", "fifteen"),
        ("LevelUp", "2D", "Eighteen") => ("level_up", "eighteen"),
        _ => return None,
    };
    row.action = action;
    row.condition = condition;
    Some(())
}

/// 仅解释动作名中明示的对象方向和处理阶段。Stop 片段不改变最前面的 Play。
pub(super) fn effect(token: &str, tail: &str, row: &mut Structure<'_>) -> bool {
    let [letter] = token.as_bytes() else {
        return false;
    };
    let Some(slot) = skill::slot(*letter).filter(|&s| s != "P") else {
        return false;
    };
    let (phase, side, component) = match tail {
        "OnEnemy_start" => ("start", "enemy", ""),
        "Sound_Processing_Start" => ("start", "", "sound_processing"),
        "Sound_Processing_Stop" => ("stop", "", "sound_processing"),
        _ => return false,
    };
    row.action = "spell";
    row.slot = slot;
    row.phase = phase;
    row.side = side;
    row.component = component;
    true
}

fn voice_spell<'a>(cue: &'a str, row: &mut Structure<'a>) -> Option<()> {
    let rest = if let Some(rest) = cue.strip_prefix("Spell3D") {
        row.dimension = "3D";
        rest
    } else {
        row.dimension = "2D";
        cue.strip_prefix("Spell2D")?
    };
    row.action = "spell";
    row.slot = skill::slot(*rest.as_bytes().first()?)?;
    let phase = &rest[1..];
    let phase = if let Some((phase, take)) = phase.split_once('_') {
        row.take = take_number(take)?;
        phase
    } else {
        phase
    };
    row.phase = match (row.dimension, phase) {
        ("3D", "Cast") => "cast",
        ("3D", "Hit") => "hit",
        ("3D", "End") => "end",
        ("3D", "Ready") => "ready",
        ("2D", "RankOne") => "rank_one",
        ("2D", "RankTwo") => "rank_two",
        ("2D", "RankThree") => "rank_three",
        _ => return None,
    };
    Some(())
}

fn take_number(text: &str) -> Option<&str> {
    (text.len() == 2 && text != "00" && digits(text)).then_some(text)
}

fn dialogue<'a>(word: &'a str, tail: &'a str, row: &mut Structure<'a>) -> Option<()> {
    let token = word.strip_prefix("Chat3D")?;
    let (target, distance) = if let Some(target) = token.strip_suffix("Near") {
        (target, "near")
    } else {
        (token.strip_suffix("Far")?, "far")
    };
    if !identifier(target) {
        return None;
    }
    let (cue, number) = match tail.split_once('_') {
        Some((cue, suffix)) => {
            let (cue, id) = numbered(cue);
            row.cue_id = take_number(id)?;
            let chat = suffix.strip_prefix("Chat")?;
            if let Some((chat, take)) = chat.split_once('_') {
                row.take = take_number(take)?;
                (cue, chat)
            } else {
                (cue, chat)
            }
        }
        None => (tail, ""),
    };
    if !row.cue_id.is_empty() && (!digits(number) || number.starts_with('0')) {
        return None;
    }
    // cue 是对话中的动作，不能提升为本条声明的动作或检索槽位。
    if !matches!(
        cue,
        "Move2DStandard"
            | "Move2DFirst"
            | "Attack2DGeneral"
            | "Kill3DGeneral"
            | "Taunt3DGeneral"
            | "TauntResponse3DGeneral"
    ) {
        return None;
    }
    row.action = "dialogue";
    row.dimension = "3D";
    row.distance = distance;
    row.target = target;
    row.cue = cue;
    row.chat_id = number;
    Some(())
}
