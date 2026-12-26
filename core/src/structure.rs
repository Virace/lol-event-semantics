//! 可选的整名结构解析。只看显式标记，不查英雄知识，也不影响分类与检索。
use crate::parser::{digits, strip_ci};
use crate::{Scope, excluded, skill};

mod voice;

/// 标签使用静态值，主体、编号和对话片段只借用原名。空串表示该字段不存在。
#[derive(Debug, Default)]
pub struct Structure<'a> {
    pub action: &'static str,
    pub slot: &'static str,
    pub phase: &'static str,
    pub component: &'static str,
    pub segment: &'static str,
    pub side: &'static str,
    pub condition: &'static str,
    pub dimension: &'static str,
    pub distance: &'static str,
    pub subject: &'a str,
    pub variant: &'a str,
    pub spell_variant: &'a str,
    pub phase_variant: &'a str,
    pub target: &'a str,
    pub cue: &'a str,
    pub cue_id: &'a str,
    pub chat_id: &'a str,
    pub take: &'a str,
}

/// 只有完整消费了原名才能返回结构。普通未命中、控制事件和排除项均无结构。
pub fn parse_structure<'a>(
    name: &'a str,
    category: &str,
    scope: &Scope<impl AsRef<str>>,
) -> Option<Structure<'a>> {
    let Scope::Champion { alias } = scope else {
        return None;
    };
    let alias = alias.as_ref();
    if !identifier(alias) || excluded(name, category, scope) {
        return None;
    }
    let (vo, body) = if let Some(body) = name.strip_prefix("Play_vo_") {
        (true, body)
    } else {
        (false, name.strip_prefix("Play_sfx_")?)
    };
    let (subject, cue) = body.split_once('_')?;
    let owner = strip_ci(subject, alias)?;
    let mut row = Structure::default();
    if !owner.is_empty() && !owner.strip_prefix("Skin").is_some_and(digits) {
        // 短语音中没有主体段，不能将任意召唤物名称视为当前英雄。
        if !vo || !matches!(owner, "Q" | "W" | "E" | "R" | "Passive") {
            return None;
        }
        spell(owner, cue, &mut row)?;
        return Some(row);
    }
    row.subject = subject;
    let (word, tail) = cue.split_once('_').unwrap_or((cue, ""));
    if vo && (word.starts_with("Chat3D") || word.starts_with("Spell") || !cue.contains('_')) {
        voice::parse(cue, &mut row)?;
        return Some(row);
    }
    if !vo && sound(word, tail, &mut row) {
        return Some(row);
    }
    let token = strip_ci(word, alias)?;
    if !attack(token, tail, &mut row) {
        if vo && voice::effect(token, tail, &mut row) {
            return Some(row);
        }
        // 说话者皮肤可能在阶段后再写一次，编号必须逐字相同。
        if vo
            && !owner.is_empty()
            && let Some(phase @ ("cast3D" | "hit3D")) = tail.strip_suffix(owner)
        {
            spell(token, phase, &mut row)?;
            row.condition = "speaker_skin";
        } else {
            spell(token, tail, &mut row)?;
        }
    }
    Some(row)
}

fn identifier(value: &str) -> bool {
    value
        .as_bytes()
        .first()
        .is_some_and(u8::is_ascii_alphabetic)
        && value.bytes().all(|b| b.is_ascii_alphanumeric())
}

fn numbered(word: &str) -> (&str, &str) {
    let base = word.trim_end_matches(|c: char| c.is_ascii_digit());
    word.split_at(base.len())
}

fn attack<'a>(word: &'a str, tail: &str, row: &mut Structure<'a>) -> bool {
    let (form, variant) = numbered(word);
    if variant.starts_with('0') {
        return false;
    }
    let (action, condition) = match form {
        "BasicAttack" => ("basic_attack", ""),
        "CritAttack" => ("crit_attack", ""),
        "BasicAttackTower" | "BasicAttackTurret" => ("basic_attack", "tower"),
        "BasicAttackRanged" => ("basic_attack", "ranged"),
        "BasicAttackPassive" => ("basic_attack", "passive"),
        "BasicAttackPassiveMelee" => ("basic_attack", "passive_melee"),
        "BasicAttackPassiveMinion" => ("basic_attack", "passive_minion"),
        "BasicAttackPassiveMeleeMinion" => ("basic_attack", "passive_melee_minion"),
        "RangedAttack" => ("attack", "ranged"),
        "RangedCritAttack" => ("crit_attack", "ranged"),
        _ => return false,
    };
    row.phase = match tail {
        "OnCast" | "cast" | "cast3D" => "attack_cast",
        "OnHit" | "hit" => "hit",
        "OnMissileLaunch" | "missilelaunch" => "missile_launch",
        "OnMissileCast" | "missilecast" => "missile_cast",
        _ => return false,
    };
    if tail == "cast3D" {
        row.dimension = "3D";
    }
    row.action = action;
    row.condition = condition;
    row.variant = variant;
    true
}

fn spell<'a>(token: &'a str, tail: &'a str, row: &mut Structure<'a>) -> Option<()> {
    let (slot, rest) = if let Some(rest) = token.strip_prefix("Passive") {
        ("P", rest)
    } else {
        let slot = skill::slot(*token.as_bytes().first()?)?;
        if slot == "P" || !skill::boundary(&token[1..]) {
            return None;
        }
        (slot, &token[1..])
    };
    let (component, number) = numbered(rest);
    let phase = spell_phase(tail, row)?;
    row.action = "spell";
    row.slot = slot;
    row.phase = phase;
    if component.is_empty() {
        if !matches!(number, "" | "1" | "2" | "3") {
            return None;
        }
        row.spell_variant = number;
        return Some(());
    }
    // 不递归剥后缀。一个组件的拼写、编号与阶段必须一起成立。
    let attack_phase = matches!(phase, "cast" | "hit" | "missile_launch");
    let buff_phase = matches!(phase, "buff_activate" | "buff_deactivate");
    row.component = match component {
        "Attack" if attack_phase || matches!(phase, "hit_location" | "missile_cast") => "attack",
        "BasicAttack" if attack_phase => "basic_attack",
        "CritAttack" | "AttackCrit" if attack_phase || phase == "missile_cast" => "crit_attack",
        "PassiveAttack" if attack_phase => "passive_attack",
        "Missile"
            if matches!(
                phase,
                "hit" | "hit_location" | "missile_cast" | "missile_launch" | "return"
            ) =>
        {
            "missile"
        }
        "ReturnMissile" if matches!(phase, "hit" | "missile_launch") => "return_missile",
        "InnerMissile" if phase == "hit" && row.dimension == "3D" => "inner_missile",
        "OuterMissile" if phase == "miss" && row.dimension == "3D" => "outer_missile",
        "DamageMissile" if phase == "hit" && row.dimension == "3D" => "damage_missile",
        "Shield" if buff_phase || matches!(phase, "cast" | "buff_cast") => "shield",
        "Mark" if buff_phase || phase == "buff_cast" => "mark",
        "Dash" if buff_phase || matches!(phase, "cast" | "hit" | "land") => "dash",
        "Heal" if matches!(phase, "cast" | "buff_activate" | "missile_launch") => "heal",
        "Recast" if matches!(phase, "cast" | "hit" | "missile_launch") => "recast",
        _ => return None,
    };
    match row.component {
        "attack" | "basic_attack" | "crit_attack" | "passive_attack" => {
            if number.starts_with('0') {
                return None;
            }
            if phase == "cast" {
                row.phase = "attack_cast";
            }
        }
        "missile" if matches!(number, "1" | "2" | "3" | "4" | "5") => {}
        _ if !number.is_empty() => return None,
        _ => {}
    }
    row.variant = number;
    Some(())
}

fn spell_phase<'a>(tail: &'a str, row: &mut Structure<'a>) -> Option<&'static str> {
    let (stem, number) = numbered(tail);
    if !number.is_empty() {
        row.phase_variant = number;
        return Some(match (stem, number) {
            ("hit", "1" | "2" | "3") => "hit",
            ("cast", "1" | "2") | ("OnCast", "2") => "cast",
            ("missilecast", "1" | "2") => "missile_cast",
            ("detonate", "1" | "2" | "3") => "detonate",
            _ => return None,
        });
    }
    let (phase, condition) = match tail {
        "cast_self" | "OnCastSelf" => ("cast", "self"),
        "cast_others" | "OnCastOther" => ("cast", "other"),
        "hit_self" => ("hit", "self"),
        "hit_others" => ("hit", "other"),
        "hit_champ" | "OnHit_champ" => ("hit", "champion"),
        "hit_minion" => ("hit", "minion"),
        "buffactivate_self" => ("buffactivate", "self"),
        "buffactivate_other" => ("buffactivate", "other"),
        "buffdeactivate_self" => ("buffdeactivate", "self"),
        _ => (tail, ""),
    };
    row.condition = condition;
    Some(match phase {
        "cast" | "OnCast" => "cast",
        "hit" | "OnHit" => "hit",
        "cast2D" => {
            row.dimension = "2D";
            "cast"
        }
        "miss3D" => {
            row.dimension = "3D";
            "miss"
        }
        "cast3D" | "cast3DAlly" | "cast3DEnemy" | "hit3D" | "hit3DAlly" | "hit3DEnemy"
        | "hit3DSelf" => {
            row.dimension = "3D";
            if phase.ends_with("Ally") {
                row.side = "ally";
            } else if phase.ends_with("Enemy") {
                row.side = "enemy";
            } else if phase.ends_with("Self") {
                row.condition = "self";
            }
            if phase.starts_with("cast") {
                "cast"
            } else {
                "hit"
            }
        }
        "OnHitLocation" | "hitlocation" => "hit_location",
        "OnMissileLaunch" | "missilelaunch" => "missile_launch",
        "OnMissileCast" | "missilecast" => "missile_cast",
        "OnBuffActivate" | "buffactivate" => "buff_activate",
        "OnBuffDeactivate" | "buffdeactivate" => "buff_deactivate",
        "OnBuffCast" | "buffcast" => "buff_cast",
        "loop" => "loop",
        "land" => "land",
        "detonate" => "detonate",
        "charge" => "charge",
        "fullcharge" => "fullcharge",
        "miss" => "miss",
        "return" => "return",
        "reset" => "reset",
        _ => return None,
    })
}

fn sound<'a>(word: &'a str, tail: &str, row: &mut Structure<'a>) -> bool {
    let (base, dimension) = word
        .strip_suffix("3D")
        .map_or((word, ""), |base| (base, "3D"));
    let (base, variant) = numbered(base);
    if !variant.is_empty() && (base != "Idle" || !dimension.is_empty()) {
        return false;
    }
    let action = match base {
        "Recall" => "recall",
        "Dance" => "dance",
        "Joke" => "joke",
        "Taunt" => "taunt",
        "Laugh" => "laugh",
        "Death" => "death",
        "Respawn" => "respawn",
        "Homeguard" => "homeguard",
        "Idle" => "idle",
        "Winddown" if dimension == "3D" => "winddown_action",
        _ => return false,
    };
    // 动作的 buffactivate 是音效开始，不能解释成技能效果激活。
    let (phase, segment) = match tail {
        "cast" | "buffactivate" => ("audio_start", ""),
        "buffdeactivate" => ("audio_end", ""),
        "leadin" => ("leadin", ""),
        "leadout" => ("leadout", ""),
        "windup" => ("windup", ""),
        "winddown" => ("winddown", ""),
        "loop" => ("loop", ""),
        "in" => ("in", ""),
        "out" => ("out", ""),
        "buffactivate_loop" | "loop_buffactivate" => ("audio_start", "loop"),
        "buffactivate_in" | "in_buffactivate" => ("audio_start", "in"),
        "buffactivate_out" => ("audio_start", "out"),
        "winddown_buffactivate" => ("audio_start", "winddown"),
        _ => return false,
    };
    row.action = action;
    row.dimension = dimension;
    row.variant = variant;
    row.segment = segment;
    row.phase = phase;
    true
}
