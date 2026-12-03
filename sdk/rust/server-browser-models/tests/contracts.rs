use serde_json::json;
use server_browser_models::{
    BanStatusResponse, PlayFabValidation, ServerListResponse, ServerListingItem, ServerResponse,
};

#[test]
fn header_policy_roundtrips_without_client() {
    assert_eq!(PlayFabValidation::default(), PlayFabValidation::Enabled);
    for (wire, policy) in [
        ("enabled", PlayFabValidation::Enabled),
        ("disabled", PlayFabValidation::Disabled),
    ] {
        assert_eq!(
            serde_json::from_value::<PlayFabValidation>(json!(wire)).unwrap(),
            policy
        );
        assert_eq!(serde_json::to_value(policy).unwrap(), json!(wire));
    }
    assert!(serde_json::from_value::<PlayFabValidation>(json!("unknown")).is_err());
}

#[test]
fn exposure_and_framework_metadata_use_shared_typed_headers() {
    use server_browser_models::{FrameworkResponseHeaders, GetServersHeaders, PolicyExposure};
    for status in [200, 400, 404, 405, 500] {
        let values = |name: &str| match name {
            "x-playfab-validation" => vec!["disabled".into()],
            "access-control-expose-headers" => vec!["X-PlayFab-Validation".into()],
            _ => vec![],
        };
        let route = GetServersHeaders::from_headers(status, values);
        let framework = FrameworkResponseHeaders::from_headers(status, values);
        assert_eq!(route.play_fab_validation, Some(PlayFabValidation::Disabled));
        assert_eq!(route.play_fab_validation, framework.play_fab_validation);
        assert_eq!(
            route.access_control_expose_headers,
            Some(PolicyExposure::XPlayFabValidation)
        );
        assert_eq!(
            route.access_control_expose_headers,
            framework.access_control_expose_headers
        );
    }
    let repeated = GetServersHeaders::from_headers(200, |_| {
        vec!["X-PlayFab-Validation".into(), "X-PlayFab-Validation".into()]
    });
    assert_eq!(repeated.access_control_expose_headers, None);
    assert_eq!(
        repeated.play_fab_validation,
        Some(PlayFabValidation::Enabled)
    );
}

#[test]
fn ban_status_decodes_boolean_not_text() {
    let result: BanStatusResponse = serde_json::from_value(json!({"banned": false})).unwrap();
    assert!(!result.banned);
    assert!(serde_json::from_value::<BanStatusResponse>(json!({"banned": "true"})).is_err());
}

#[test]
fn admission_claims_accept_timestamps_after_2038() {
    let mut value =
        serde_json::to_value(server_browser_models::GameAdmissionClaims::default()).unwrap();
    for field in ["iat", "nbf", "exp"] {
        value[field] = json!(2_200_000_000_i64);
    }
    let claims: server_browser_models::GameAdmissionClaims = serde_json::from_value(value).unwrap();
    assert_eq!(claims.iat, 2_200_000_000);
    assert_eq!(claims.nbf, 2_200_000_000);
    assert_eq!(claims.exp, 2_200_000_000);
}

#[test]
fn listings_preserve_plain_and_diagnostic_variants() {
    let plain = serde_json::to_value(ServerResponse::default()).unwrap();
    let mut diagnostic = plain.clone();
    diagnostic["ip_address"] = json!("2001:db8::1");
    diagnostic["public_ip_address"] = json!("2001:db8::1");
    diagnostic["local_ip_address"] = json!("fd00::1");
    let listing: ServerListResponse =
        serde_json::from_value(json!({"servers":[plain, diagnostic]})).unwrap();
    assert!(matches!(
        listing.servers[0],
        ServerListingItem::ServerResponse(_)
    ));
    match &listing.servers[1] {
        ServerListingItem::ServerResponseWithIp(server) => {
            assert_eq!(server.ip_address, "2001:db8::1");
        }
        ServerListingItem::ServerResponse(_) => panic!("diagnostic IP fields lost"),
    }
}
