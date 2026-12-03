#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]
pub enum PlayFabValidation {
    #[serde(rename = "disabled")]
    Disabled,
    #[serde(rename = "enabled")]
    Enabled,
}
mod response_headers;
pub use response_headers::*;

#[test]
fn status_selects_declared_fields() {
    let success = OneHeaders::from_headers(200, |_| vec!["disabled"]);
    assert_eq!(success.policy, Some(PlayFabValidation::Disabled));
    assert_eq!(success.count, None);
    let empty = OneHeaders::from_headers(204, |_| vec!["disabled"]);
    assert_eq!(empty.policy, None);
    assert_eq!(empty.retry, None);
    let error = OneHeaders::from_headers(400, |_| vec!["42"]);
    assert_eq!(error.count, Some(42));
    assert_eq!(error.retry, None);
    let fallback = OneHeaders::from_headers(503, |_| vec!["true"]);
    assert_eq!(fallback.retry, Some(true));
}

#[test]
fn inline_enum_uses_declared_default() {
    let other = TwoHeaders::from_headers(201, |_| vec![]);
    assert_eq!(other.mode, Some(TwoHeadersMode::Value1));
}

#[test]
fn fraction_rounds_to_binary64() {
    let ratio = TwoHeaders::from_headers(201, |_| vec!["12345678901234567e-17"])
        .ratio
        .unwrap();
    assert_eq!(ratio.to_bits(), 0x3fbf9add3746f65e);
}

#[test]
fn integers_preserve_precision_for_their_declared_type() {
    assert_eq!(OneHeaders::from_headers(400, |_| vec!["-0"]).count, Some(0));
    for exact in [
        9_007_199_254_740_993_i64,
        -9_007_199_254_740_993,
        i64::MAX,
        i64::MIN,
    ] {
        let raw = exact.to_string();
        assert_eq!(
            TwoHeaders::from_headers(201, |_| vec![&raw]).ratio,
            Some(exact as f64)
        );
        assert_eq!(
            OneHeaders::from_headers(400, |_| vec![&raw]).count,
            Some(exact)
        );
    }
}

#[test]
fn invalid_number_uses_declared_default() {
    for raw in [vec![], vec!["1e400"], vec!["true"], vec!["1", "2"]] {
        let parsed = TwoHeaders::from_headers(201, |_| raw.clone());
        assert_eq!(parsed.ratio, None);
        assert_eq!(parsed.scale, Some(2.0));
    }
}

#[test]
fn invalid_int64_is_absent() {
    for raw in [
        "9223372036854775808",
        "-9223372036854775809",
        "+0",
        "-00",
        "00",
        "-0.0",
        "0e0",
        "\x0b-0",
    ] {
        assert_eq!(OneHeaders::from_headers(400, |_| vec![raw]).count, None);
    }
}

#[test]
fn string_wire_domain() {
    for raw in ["", "~", "x y,z"] {
        assert_eq!(
            TwoHeaders::from_headers(201, |_| vec![raw]).etag.as_deref(),
            Some(raw)
        );
    }
    for raw in [" ", " x", "x ", "x\ty", "x\x7f", "café", "雪"] {
        assert_eq!(TwoHeaders::from_headers(201, |_| vec![raw]).etag, None);
    }
}

#[test]
fn comma_delimited_values_depend_on_scalar_type() {
    let opaque = TwoHeaders::from_headers(201, |wire| {
        vec![match wire {
            "etag" => "\"abc,def\"",
            "cache-control" => "public, max-age=60",
            _ => "1,2",
        }]
    });
    assert_eq!(opaque.etag.as_deref(), Some("\"abc,def\""));
    assert_eq!(opaque.cache_control.as_deref(), Some("public, max-age=60"));
    assert_eq!(opaque.ratio, None);
    assert_eq!(OneHeaders::from_headers(400, |_| vec!["1,2"]).count, None);
    assert_eq!(
        OneHeaders::from_headers(503, |_| vec!["true,false"]).retry,
        None
    );
}

#[test]
fn duplicate_etag_is_not_a_single_string() {
    assert_eq!(
        TwoHeaders::from_headers(201, |_| vec!["abc", "def"]).etag,
        None
    );
}

#[test]
fn ambiguous_policy_defaults_to_enabled() {
    for raw in [
        vec![],
        vec!["disabled", "disabled"],
        vec!["disabled", "enabled"],
        vec!["unknown"],
        vec!["disabled,enabled"],
        vec!["disabled "],
    ] {
        let parsed = OneHeaders::from_headers(200, |_| raw.clone());
        assert_eq!(parsed.policy, Some(PlayFabValidation::Enabled));
    }
}
