//! 从 CPython 字典直接借用字符串，原名对象随结果返回。
use lol_event_core::{Marker, Scope, Step, Target, parse_fields, resolve_target, skill_marker};
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySequence, PyString};

/// 只缓存协议键，原名与用户传入的长字符串不驻留。
macro_rules! field {
    ($dict:expr, $key:literal) => {
        $dict
            .get_item(pyo3::intern!($dict.py(), $key))?
            .ok_or_else(|| PyValueError::new_err(concat!("缺少字段 ", $key)))?
    };
}

macro_rules! put {
    ($dict:ident, $key:literal, $value:expr) => {
        $dict.set_item(pyo3::intern!($dict.py(), $key), $value)?
    };
}

fn marker_dict<'py>(
    py: Python<'py>,
    marker: Option<Marker<'_>>,
) -> PyResult<Option<Bound<'py, PyDict>>> {
    let Some(m) = marker else { return Ok(None) };
    let d = PyDict::new(py);
    put!(d, "action", m.action);
    put!(d, "kind", m.kind);
    put!(d, "subject", m.subject);
    put!(d, "marker", m.marker);
    put!(d, "slot", m.slot);
    Ok(Some(d))
}

/// 两种调用共用输入校验，只查技能时不构造完整字典。
fn analyze<'py>(
    input: &Bound<'py, PyAny>,
    markers_only: bool,
) -> PyResult<Option<Bound<'py, PyDict>>> {
    let row = input.cast::<PyDict>()?;
    let py = row.py();
    let name = field!(row, "raw_event_name").cast_into::<PyString>()?;
    let category = field!(row, "category").cast_into::<PyString>()?;
    let scope = field!(row, "scope").cast_into::<PyDict>()?;
    let kind = field!(scope, "kind").cast_into::<PyString>()?;
    let alias;
    let source = match kind.to_str()? {
        "champion" if scope.len() == 2 => {
            alias = field!(scope, "alias").cast_into::<PyString>()?;
            Scope::Champion {
                alias: alias.to_str()?,
            }
        }
        "map" if scope.len() == 1 => Scope::Map,
        "unknown" if scope.len() == 1 => Scope::Unknown,
        _ => return Err(PyValueError::new_err("无效的 scope")),
    };
    if row.len() != 3 {
        return Err(PyValueError::new_err("声明包含额外字段"));
    }
    if markers_only {
        return marker_dict(
            py,
            skill_marker(name.to_str()?, category.to_str()?, &source),
        );
    }
    let data = parse_fields(name.to_str()?, category.to_str()?, &source);
    let out = PyDict::new(py);
    put!(out, "raw_event_name", &name);
    put!(out, "excluded", data.excluded);
    put!(out, "tag", data.tag);
    put!(out, "group", data.group);
    put!(out, "detail", data.detail);
    put!(out, "slot", data.slot);
    put!(out, "target", data.target);
    put!(out, "target_alias", data.target_alias);
    put!(out, "target_skin", data.target_skin);
    put!(out, "marker", marker_dict(py, data.marker)?);
    Ok(Some(out))
}

fn check_sequence(value: &Bound<'_, PyAny>) -> PyResult<()> {
    if !value.is_instance_of::<PySequence>()
        || value.is_instance_of::<PyString>()
        || value.is_instance_of::<pyo3::types::PyBytes>()
    {
        return Err(PyTypeError::new_err("需要序列"));
    }
    Ok(())
}

fn batch<'py>(events: &Bound<'py, PyAny>, markers_only: bool) -> PyResult<Bound<'py, PyList>> {
    check_sequence(events)?;
    let output = PyList::empty(events.py());
    for row in events.try_iter()? {
        output.append(analyze(&row?, markers_only)?)?;
    }
    Ok(output)
}

fn candidates<'py>(
    py: Python<'py>,
    result: Target<'_>,
    names: &[&str],
) -> PyResult<Bound<'py, PyList>> {
    let row = PyList::empty(py);
    match result {
        Target::Subject { kind, key } => {
            let item = PyDict::new(py);
            put!(item, "kind", kind);
            put!(item, "key", key);
            row.append(item)?;
        }
        Target::Skin { index, skin } => {
            let item = PyDict::new(py);
            put!(item, "kind", "specific_skin");
            put!(item, "alias", names[index]);
            put!(item, "skin", skin);
            row.append(item)?;
        }
        Target::Champions(steps) => {
            for step in steps {
                let item = PyDict::new(py);
                put!(item, "kind", "champion");
                put!(item, "alias", names[step.index]);
                row.append(item)?;
            }
        }
    }
    Ok(row)
}

#[pymodule]
mod _native {
    use super::*;

    #[pymodule_init]
    fn init(module: &Bound<'_, PyModule>) -> PyResult<()> {
        module.add("__version__", env!("CARGO_PKG_VERSION"))?;
        module.add("CORE_VERSION", lol_event_core::VERSION)?;
        module.add("PROTOCOL", lol_event_core::PROTOCOL)
    }

    /// 用宿主按名单校正后的稳定标签重新分组。
    #[pyfunction]
    fn group_id(tag: &str, champion: bool) -> &'static str {
        lol_event_core::group_id(tag, champion)
    }

    /// 解析一条声明，保留原始名称与独立检索标记。
    #[pyfunction]
    fn parse<'py>(event: &Bound<'py, PyAny>) -> PyResult<Option<Bound<'py, PyDict>>> {
        analyze(event, false)
    }

    /// 按输入顺序处理声明。协议错误中止该批，未知名称仍占一行。
    #[pyfunction]
    fn parse_many<'py>(events: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyList>> {
        batch(events, false)
    }

    /// 只返回逐行技能检索证据，未命中保留 None。
    #[pyfunction]
    fn skill_markers<'py>(events: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyList>> {
        batch(events, true)
    }

    /// 按当前名单解析完整对象段，保留候选顺序和皮肤编号原串。
    #[pyfunction]
    fn resolve_targets<'py>(
        tokens: &Bound<'py, PyAny>,
        champion_aliases: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyList>> {
        check_sequence(tokens)?;
        check_sequence(champion_aliases)?;
        let aliases = champion_aliases.extract::<Vec<Bound<'py, PyString>>>()?;
        let names = aliases
            .iter()
            .map(|s| s.to_str())
            .collect::<PyResult<Vec<_>>>()?;
        if names.iter().any(|s| s.contains('\0')) {
            return Err(PyTypeError::new_err("英雄内部名不能包含 NUL"));
        }
        let py = tokens.py();
        let output = PyList::empty(py);
        let mut steps = Vec::new();
        for token in tokens.try_iter()? {
            let token = token?.cast_into::<PyString>()?;
            let token = token.to_str()?;
            if steps.len() < token.len() {
                steps.resize(token.len(), Step::default());
            }
            let result = resolve_target(token, names.iter().copied(), &mut steps);
            output.append(candidates(py, result, &names)?)?;
        }
        Ok(output)
    }
}
