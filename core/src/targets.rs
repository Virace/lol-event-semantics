//! 只解释完整对象段。名单顺序来自调用方，皮肤存在性仍由宿主核实。
use crate::parser::target_parts;

/// 每个后缀只记唯一首段及下一位置。绑定按最长输入复用这块空间。
#[derive(Clone, Copy, Default)]
#[repr(C)]
pub struct Step {
    pub index: usize,
    next: usize,
}

pub enum Target<'a> {
    Subject {
        kind: &'static str,
        key: &'static str,
    },
    Skin {
        index: usize,
        skin: &'a str,
    },
    Champions(&'a [Step]),
}

fn subject(token: &str) -> Option<Target<'static>> {
    // 与 LAU 的完整对象词对齐。只识别完整 token，绝不在英雄名中搜索子串。
    const KEYS: &[(&str, &[&str])] = &[
        (
            "skin_line",
            &[
                "subject_animasquad",
                "subject_primordian",
                "subject_starguardian",
                "subject_project",
                "subject_kda",
                "subject_truedamage",
                "subject_heartsteel",
                "subject_highnoon",
                "subject_coven",
                "subject_darkstar",
                "subject_spiritblossom",
            ],
        ),
        (
            "region",
            &[
                "subject_void",
                "subject_targon",
                "subject_noxus",
                "subject_demacia",
                "subject_ionia",
                "subject_shurima",
                "subject_shadowisles",
                "subject_bilgewater",
                "subject_zaun",
                "subject_piltover",
                "subject_freljord",
                "subject_ixtal",
                "subject_yordle",
                "subject_darkin",
                "subject_ascended",
                "subject_vastaya",
            ],
        ),
        (
            "monster",
            &[
                "subject_baron",
                "subject_dragon",
                "subject_elderdragon",
                "subject_riftherald",
                "subject_turret",
                "subject_gromp",
                "subject_riftscuttler",
            ],
        ),
    ];
    let token = if token.eq_ignore_ascii_case("Herald") {
        "RiftHerald"
    } else {
        token
    };
    for &(kind, keys) in KEYS {
        for &key in keys {
            if token.eq_ignore_ascii_case(&key["subject_".len()..]) {
                return Some(Target::Subject { kind, key });
            }
        }
    }
    None
}

/// 返回名单下标，避免复制或改写用户核实的内部名。工作区至少为 token 字节数。
pub fn resolve_target<'a, 'n>(
    token: &'a str,
    aliases: impl Iterator<Item = &'n str> + Clone,
    steps: &'a mut [Step],
) -> Target<'a> {
    use Target::Champions;
    if token.is_empty() {
        return Champions(&[]);
    }
    if let Some(group) = subject(token) {
        return group;
    }
    let (name, skin) = target_parts(token);
    if name.is_empty() {
        return Champions(&[]);
    }
    let lookup = |key: &str| aliases.clone().position(|s| s.eq_ignore_ascii_case(key));
    let canonical = if name.eq_ignore_ascii_case("Mundo") {
        "DrMundo"
    } else if name.eq_ignore_ascii_case("Wukong") {
        "MonkeyKing"
    } else {
        name
    };
    if let Some(index) = lookup(canonical) {
        if let Some(skin) = skin {
            return Target::Skin { index, skin };
        }
        steps[0].index = index;
        return Champions(&steps[..1]);
    }
    if skin.is_some() || canonical != name || !token.bytes().all(|c| c.is_ascii_alphabetic()) {
        return Champions(&[]);
    }

    // 显式分隔符允许只认出一边，不能从 With/Near/Far 推断触发条件。
    if let Some(pair) = token
        .strip_suffix("Near")
        .or_else(|| token.strip_suffix("Far"))
        && let Some((left, right)) = pair.rsplit_once("With")
        && !left.is_empty()
        && !right.is_empty()
    {
        let mut count = 0;
        for index in [lookup(left), lookup(right)].into_iter().flatten() {
            if count == 0 || steps[0].index != index {
                steps[count].index = index;
                count += 1;
            }
        }
        return Champions(&steps[..count]);
    }

    // 只从已能完整拆分的后缀向前延伸。next 为 0 表示无解，MAX 表示至少两解。
    const MANY: usize = usize::MAX;
    let steps = &mut steps[..token.len()];
    steps.fill(Step::default());
    for next in (1..=token.len()).rev() {
        if next < token.len() && steps[next].next == 0 {
            continue;
        }
        let ambiguous = next < token.len() && steps[next].next == MANY;
        let or =
            (next < token.len() && next > 2 && token[next - 2..next].eq_ignore_ascii_case("or"))
                .then(|| next - 2);
        for end in [Some(next), or].into_iter().flatten() {
            for (index, alias) in aliases.clone().enumerate() {
                if alias.is_empty() || alias.len() > end {
                    continue;
                }
                let start = end - alias.len();
                if !token[start..end].eq_ignore_ascii_case(alias) {
                    continue;
                }
                let choice = &mut steps[start];
                if choice.next == 0 && !ambiguous {
                    *choice = Step { index, next };
                } else if choice.next != next
                    || aliases
                        .clone()
                        .nth(choice.index)
                        .is_none_or(|s| s.len() != alias.len())
                {
                    // 同一位置同一长度的匹配仅是名单重复，不能把它当成歧义。
                    choice.next = MANY;
                }
            }
        }
    }
    if matches!(steps[0].next, 0 | MANY) {
        return Champions(&[]);
    }
    // 用已走过的前缀存去重后的名单下标，不会覆盖后继。
    let (mut pos, mut count) = (0, 0);
    while pos < token.len() {
        let Step { index, next } = steps[pos];
        if !steps[..count].iter().any(|s| s.index == index) {
            steps[count].index = index;
            count += 1;
        }
        pos = next;
    }
    Champions(&steps[..count])
}
