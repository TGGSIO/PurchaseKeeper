//! Lecture commode d'une ligne de la base ou d'une réponse JSON : une valeur absente vaut « vide ».

pub use serde_json::{json, Map, Value};

pub fn s<'a>(v: &'a Value, k: &str) -> &'a str {
    v.get(k).and_then(Value::as_str).unwrap_or("")
}
pub fn n(v: &Value, k: &str) -> f64 {
    f(v, k).unwrap_or(0.0)
}
/// Nombre, ou rien s'il est vide dans la base.
pub fn f(v: &Value, k: &str) -> Option<f64> {
    v.get(k).and_then(Value::as_f64)
}
pub fn i(v: &Value, k: &str) -> i64 {
    io(v, k).unwrap_or(0)
}
pub fn io(v: &Value, k: &str) -> Option<i64> {
    v.get(k).and_then(|x| x.as_i64().or_else(|| x.as_f64().map(|y| y as i64)))
}
/// Vrai au sens de Python : ni vide, ni nul, ni zéro.
pub fn b(v: &Value, k: &str) -> bool {
    v.get(k).is_some_and(vrai)
}
pub fn vrai(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64() != Some(0.0),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}
pub fn liste<'a>(v: &'a Value, k: &str) -> &'a [Value] {
    v.get(k).and_then(Value::as_array).map(Vec::as_slice).unwrap_or(&[])
}
/// Texte non vide, sinon NULL dans la base.
pub fn ou_nul(t: &str) -> Value {
    if t.is_empty() { Value::Null } else { Value::String(t.into()) }
}
