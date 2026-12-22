use lol_event_core::parse_batch_json;
use serde_json::Value;

/// 对照 LAU 的基础字段，独立核实原名和同名不同范围的声明顺序。
#[test]
fn raw_declarations() {
    let cases: Vec<Value> = serde_json::from_str(include_str!("fixtures/baseline.json")).unwrap();
    let inputs: Vec<_> = cases.iter().map(|case| &case["input"]).collect();
    let output = parse_batch_json(&serde_json::to_vec(&inputs).unwrap()).unwrap();
    let actual: Vec<Value> = serde_json::from_slice(&output).unwrap();
    assert_eq!(actual.len(), cases.len());
    for (case, mut result) in cases.iter().zip(actual) {
        let name = &case["input"]["raw_event_name"];
        assert_eq!(result["raw_event_name"], *name);
        result.as_object_mut().unwrap().remove("raw_event_name");
        assert_eq!(result, case["expected"], "{name}");
    }
}
