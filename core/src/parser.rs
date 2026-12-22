/// 仅忽略内部名的 ASCII 大小写，按原串切片，避免改动名称和编号。
pub fn strip_ci<'a>(text: &'a str, prefix: &str) -> Option<&'a str> {
    let (head, tail) = text.split_at_checked(prefix.len())?;
    head.eq_ignore_ascii_case(prefix).then_some(tail)
}

pub fn contains_ci(text: &str, token: &str) -> bool {
    text.as_bytes()
        .windows(token.len())
        .any(|part| part.eq_ignore_ascii_case(token.as_bytes()))
}

pub fn digits(text: &str) -> bool {
    !text.is_empty() && text.bytes().all(|c| c.is_ascii_digit())
}

/// 允许人物后直接跟 Skin，也允许独立的 Skin 或 Base 段。
pub fn body<'a>(name: &'a str, alias: &str) -> Option<&'a str> {
    let mut parts = name.splitn(3, '_');
    let action = parts.next()?;
    let kind = parts.next()?;
    if !(action.eq_ignore_ascii_case("play") || action.eq_ignore_ascii_case("stop"))
        || !(kind.eq_ignore_ascii_case("vo") || kind.eq_ignore_ascii_case("sfx"))
    {
        return None;
    }
    let rest = strip_ci(parts.next()?, alias)?;
    let (skin, mut body) = rest.split_once('_')?;
    if skin.is_empty() {
        if let Some((segment, tail)) = body.split_once('_')
            && !tail.is_empty()
            && (segment.eq_ignore_ascii_case("base")
                || strip_ci(segment, "skin").is_some_and(digits))
        {
            body = tail;
        }
    } else if !strip_ci(skin, "skin").is_some_and(digits) {
        return None;
    }
    Some(body.strip_prefix("Base_").unwrap_or(body))
}

/// 只拆完整目标段。未核实名单时不要拆分多个英雄或补全译名。
pub fn target_parts(token: &str) -> (&str, Option<&str>) {
    if token.is_empty() || !token.bytes().all(|c| c.is_ascii_alphanumeric()) {
        return ("", None);
    }
    let stem = token.trim_end_matches(|c: char| c.is_ascii_digit());
    if stem.len() > 4 && stem.len() < token.len() {
        let (alias, suffix) = stem.split_at(stem.len() - 4);
        if suffix.eq_ignore_ascii_case("skin") {
            return (alias, Some(&token[stem.len()..]));
        }
    }
    (token, None)
}
