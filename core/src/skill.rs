use crate::model::Marker;
use crate::parser::{digits, strip_ci};

pub fn slot(initial: u8) -> Option<&'static str> {
    match initial {
        b'P' => Some("P"),
        b'Q' => Some("Q"),
        b'W' => Some("W"),
        b'E' => Some("E"),
        b'R' => Some("R"),
        _ => None,
    }
}

pub fn boundary(rest: &str) -> bool {
    matches!(rest.as_bytes().first(), None | Some(b'A'..=b'Z' | b'0'..=b'9' | b'_'))
}

/// 检索语法比动作分类更窄。主体可以省略，技能段内的别名必须保留。
pub fn marker<'a>(name: &'a str, alias: &str) -> Option<Marker<'a>> {
    let mut fields = name.splitn(3, '_');
    let (action, kind, rest) = (fields.next()?, fields.next()?, fields.next()?);
    if !matches!(action, "Play" | "Stop") || !matches!(kind, "vo" | "sfx") {
        return None;
    }
    let (subject, stem) = match rest.split_once('_') {
        Some((head, tail))
            if strip_ci(head, alias).is_some_and(|skin| {
                skin.is_empty() || skin.strip_prefix("Skin").is_some_and(digits)
            }) =>
        {
            (Some(head), tail)
        }
        _ => (None, rest),
    };
    let token = strip_ci(stem, alias)?;
    let len = if token.starts_with("Passive") {
        7
    } else {
        slot(*token.as_bytes().first()?)?;
        1
    };
    boundary(&token[len..]).then(|| Marker {
        action,
        kind,
        subject,
        marker: &stem[..alias.len() + len],
        slot: &token[..len],
    })
}
