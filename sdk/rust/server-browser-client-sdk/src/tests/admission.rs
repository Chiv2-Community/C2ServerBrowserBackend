use super::*;
use crate::tests::admission_support::{jwks_server, keys};
use jsonwebtoken::{encode, Header};
use serde_json::{json, Value};
use std::sync::{Arc, Barrier};

const SERVER: &str = "18e532b1-6733-4b5a-9ffb-1cd7838bc7e4";
const ISSUER: &str = "https://browser.example";

#[tokio::test]
async fn http_key_refresh_replaces_keys_without_clearing_replays() {
    let now = AdmissionVerifier::now().unwrap();
    let first = JwksResponse::new(vec![keys().1.clone()]);
    let mut rotated = keys().1.clone();
    rotated.kid = "rotated".into();
    let second = JwksResponse::new(vec![rotated]);
    let (issuer, server) = jwks_server(vec![
        (200, serde_json::to_vec(&first).unwrap()),
        (200, serde_json::to_vec(&second).unwrap()),
    ]);
    let verifier = AdmissionVerifier::new(&issuer, SERVER).unwrap();
    let client = reqwest::Client::builder().no_proxy().build().unwrap();
    verifier.refresh_keys(&client).await.unwrap();
    let mut claims = claims(now);
    claims["iss"] = json!(issuer);
    let ticket = token(&claims);
    assert!(verifier.consume_at(&ticket, now).is_ok());
    verifier.refresh_keys(&client).await.unwrap();
    assert_eq!(verifier.state.lock().unwrap().consumed.len(), 1);
    assert_eq!(
        verifier.validate_at(&ticket, now, false),
        Err(AdmissionError::KeysUnavailable)
    );
    server.join().unwrap();
}

#[tokio::test]
async fn failed_refresh_retains_trust_but_an_empty_snapshot_revokes_it() {
    let (issuer, server) = jwks_server(vec![(503, vec![]), (200, br#"{"keys":[]}"#.to_vec())]);
    let verifier = AdmissionVerifier::new(&issuer, SERVER).unwrap();
    verifier
        .replace_keys(JwksResponse::new(vec![keys().1.clone()]))
        .unwrap();
    let client = reqwest::Client::builder().no_proxy().build().unwrap();
    let now = AdmissionVerifier::now().unwrap();
    let mut claims = claims(now);
    claims["iss"] = json!(issuer);
    let ticket = token(&claims);

    assert!(verifier.refresh_keys(&client).await.is_err());
    assert!(verifier.validate_at(&ticket, now, false).is_ok());
    verifier.refresh_keys(&client).await.unwrap();
    assert_eq!(
        verifier.validate_at(&ticket, now, false),
        Err(AdmissionError::KeysUnavailable)
    );
    server.join().unwrap();
}

#[tokio::test]
async fn http_key_refresh_rejects_failed_malformed_and_oversized_responses() {
    for (status, body, expected) in [
        (
            503,
            b"unavailable".to_vec(),
            AdmissionError::KeysUnavailable,
        ),
        (302, Vec::new(), AdmissionError::KeysUnavailable),
        (200, b"{invalid".to_vec(), AdmissionError::Configuration),
        (200, vec![b' '; 32_769], AdmissionError::Configuration),
        (
            200,
            br#"{"keys":[{"kty":"bad"}]}"#.to_vec(),
            AdmissionError::Configuration,
        ),
    ] {
        let (issuer, server) = jwks_server(vec![(status, body)]);
        let verifier = AdmissionVerifier::new(&issuer, SERVER).unwrap();
        let client = reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .build()
            .unwrap();
        assert_eq!(verifier.refresh_keys(&client).await, Err(expected));
        server.join().unwrap();
    }
}

fn claims(issued: i64) -> Value {
    json!({"iss": ISSUER, "aud": format!("urn:unchained:server:{SERVER}"),
        "sub": "ABC123", "purpose": "unchained.game-join", "version": 2,
        "iat": issued, "nbf": issued, "exp": issued + 60,
        "jti": "18e532b1-6733-4b5a-9ffb-1cd7838bc7e5"})
}

fn token(claims: &Value) -> String {
    let mut header = Header::new(Algorithm::RS256);
    header.kid = Some("key".into());
    header.typ = Some("unchained-game-join+jwt".into());
    encode(&header, claims, &keys().0).unwrap()
}

fn verifier() -> AdmissionVerifier {
    let verifier = AdmissionVerifier::new(ISSUER, SERVER).unwrap();
    verifier
        .replace_keys(JwksResponse::new(vec![keys().1.clone()]))
        .unwrap();
    verifier
}

#[test]
fn only_rs256_signatures_are_accepted() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    for (algorithm, accepted) in [(Algorithm::RS256, true), (Algorithm::PS256, false)] {
        let mut header = Header::new(algorithm);
        header.kid = Some("key".into());
        header.typ = Some("unchained-game-join+jwt".into());
        let ticket = encode(&header, &claims(now), &keys().0).unwrap();
        assert_eq!(verifier.verify(&ticket).is_ok(), accepted, "{algorithm:?}");
    }
}

#[test]
fn malformed_headers_are_rejected_before_key_lookup() {
    let verifier = AdmissionVerifier::new(ISSUER, SERVER).unwrap();
    for header in [
        r#"{"alg":"RS256","kid":"key","typ":"JWT"}"#,
        r#"{"alg":"RS256","kid":"key","typ":"unchained-game-join+jwt","crit":[]}"#,
        r#"{"alg":"RS256","kid":"key","kid":"key","typ":"unchained-game-join+jwt"}"#,
        r#"["RS256","key","unchained-game-join+jwt"]"#,
    ] {
        let encoded = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(header);
        assert_eq!(
            verifier.verify(&format!("{encoded}.e30.AA")),
            Err(AdmissionError::Rejected),
            "{header}"
        );
    }
}

#[test]
fn early_verification_does_not_consume_or_bypass_final_validation() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    let ticket = token(&claims(now));
    for _ in 0..2 {
        assert_eq!(
            verifier.validate_at(&ticket, now, false).unwrap().sub,
            "ABC123"
        );
        assert!(verifier.state.lock().unwrap().consumed.is_empty());
    }
    assert_eq!(
        verifier.validate_at(&ticket, now + 60, false),
        Err(AdmissionError::Expired)
    );
    assert!(verifier.consume_at(&ticket, now).is_ok());
    assert_eq!(
        verifier.validate_at(&ticket, now, false),
        Err(AdmissionError::Replay)
    );
    assert_eq!(
        verifier.consume_at(&ticket, now),
        Err(AdmissionError::Replay)
    );
}

#[test]
fn consumption_rechecks_keys_after_preview() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    let ticket = token(&claims(now));
    assert!(verifier.validate_at(&ticket, now, false).is_ok());
    verifier.replace_keys(JwksResponse::new(vec![])).unwrap();
    assert_eq!(
        verifier.consume_at(&ticket, now),
        Err(AdmissionError::KeysUnavailable)
    );
}

#[test]
fn consumes_once_and_keeps_replay_state_across_key_refresh() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    let token = token(&claims(now));
    assert_eq!(verifier.consume_at(&token, now).unwrap().sub, "ABC123");
    verifier
        .replace_keys(JwksResponse::new(vec![keys().1.clone()]))
        .unwrap();
    assert_eq!(
        verifier.consume_at(&token, now),
        Err(AdmissionError::Replay)
    );
}

#[test]
fn rejects_invalid_claims_without_consuming_valid_token() {
    let now = AdmissionVerifier::now().unwrap();
    for (field, value) in [
        ("iss", json!("https://other.example")),
        ("aud", json!("other")),
        ("purpose", json!("invalid")),
        ("version", json!(1)),
        ("version", json!("1")),
        ("sub", json!("not-a-playfab-id")),
        ("exp", json!(now)),
        ("exp", json!(now + 61)),
        ("iat", json!(now + 1)),
        ("nbf", json!(now + 1)),
        ("iat", json!(-1)),
        ("jti", json!("bad")),
        ("aud", json!([format!("urn:unchained:server:{SERVER}")])),
    ] {
        let verifier = verifier();
        let mut bad = claims(now);
        let expected = match (field, &value) {
            ("aud", v) if v.is_string() => AdmissionError::AudienceMismatch,
            ("exp", v) if v.as_i64() == Some(now) => AdmissionError::Expired,
            _ => AdmissionError::Rejected,
        };
        bad[field] = value;
        for consume in [false, true] {
            assert_eq!(
                verifier.validate_at(&token(&bad), now, consume),
                Err(expected),
                "{field}"
            );
        }
        assert!(verifier.consume_at(&token(&claims(now)), now).is_ok());
    }
}

#[test]
fn requires_canonical_playfab_subject_only() {
    let now = AdmissionVerifier::now().unwrap();
    for value in [
        json!("abc123"),
        json!(""),
        json!("G"),
        json!("A".repeat(65)),
    ] {
        let mut bad = claims(now);
        bad["sub"] = value;
        assert_eq!(
            verifier().consume_at(&token(&bad), now),
            Err(AdmissionError::Rejected)
        );
    }
    assert!(verifier().consume_at(&token(&claims(now)), now).is_ok());
}

#[test]
fn unknown_revoked_stale_and_missing_keys_fail_closed() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = AdmissionVerifier::new(ISSUER, SERVER).unwrap();
    let token = token(&claims(now));
    assert_eq!(
        verifier.consume_at(&token, now),
        Err(AdmissionError::KeysUnavailable)
    );
    let mut unknown = keys().1.clone();
    unknown.kid = "other".into();
    verifier
        .replace_keys(JwksResponse::new(vec![unknown]))
        .unwrap();
    assert_eq!(
        verifier.consume_at(&token, now),
        Err(AdmissionError::KeysUnavailable)
    );
    verifier
        .replace_keys(JwksResponse::new(vec![keys().1.clone()]))
        .unwrap();
    verifier.keys.snapshot.lock().unwrap().refreshed =
        std::time::Instant::now().checked_sub(std::time::Duration::from_secs(MAX_KEY_AGE));
    assert_eq!(
        verifier.consume_at(&token, now),
        Err(AdmissionError::KeysUnavailable)
    );
    verifier.replace_keys(JwksResponse::new(vec![])).unwrap();
    assert_eq!(
        verifier.consume_at(&token, now),
        Err(AdmissionError::KeysUnavailable)
    );
}

#[test]
fn concurrent_replay_has_exactly_one_winner() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = Arc::new(verifier());
    let token = token(&claims(now));
    let barrier = Arc::new(Barrier::new(8));
    let mut threads = Vec::new();
    for _ in 0..8 {
        let verifier = Arc::clone(&verifier);
        let token = token.clone();
        let barrier = Arc::clone(&barrier);
        threads.push(std::thread::spawn(move || {
            barrier.wait();
            verifier.consume_at(&token, now)
        }));
    }
    let results: Vec<_> = threads
        .into_iter()
        .map(|thread| thread.join().unwrap())
        .collect();
    assert_eq!(results.iter().filter(|result| result.is_ok()).count(), 1);
    assert_eq!(
        results
            .iter()
            .filter(|result| **result == Err(AdmissionError::Replay))
            .count(),
        7
    );
}

#[test]
fn burst_keeps_oldest_ticket_until_its_own_expiry() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    let mut first = claims(now);
    first["exp"] = json!(now + 30);
    let first_ticket = token(&first);
    verifier.consume_at(&first_ticket, now).unwrap();
    let mut last = String::new();
    for i in 0..64 {
        let mut next = claims(now);
        next["jti"] = json!(format!("18e532b1-6733-4b5a-9ffb-{i:012x}"));
        last = token(&next);
        verifier.consume_at(&last, now).unwrap();
    }
    assert_eq!(
        verifier.consume_at(&first_ticket, now),
        Err(AdmissionError::Replay)
    );
    assert_eq!(
        verifier.consume_at(&last, now + 30),
        Err(AdmissionError::Replay)
    );
    assert_eq!(verifier.state.lock().unwrap().consumed.len(), 64);
    assert_eq!(
        verifier.consume_at(&first_ticket, now + 30),
        Err(AdmissionError::Expired)
    );
}

#[test]
fn full_cache_rejects_without_evicting_unexpired_entries() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    {
        let mut state = verifier.state.lock().unwrap();
        state.consumed = (0..MAX_REPLAYS)
            .map(|i| (i.to_string(), now + 30))
            .collect();
    }
    let token = token(&claims(now));
    assert_eq!(
        verifier.consume_at(&token, now),
        Err(AdmissionError::Capacity)
    );
    assert!(verifier.consume_at(&token, now + 30).is_ok());
}

#[test]
fn malformed_snapshots_do_not_replace_working_keys() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    assert_eq!(
        verifier.replace_keys(JwksResponse::new(vec![keys().1.clone(); 2])),
        Err(AdmissionError::Configuration)
    );
    let mut invalid = keys().1.clone();
    invalid.alg = "HS256".into();
    let mut even_modulus = keys().1.clone();
    even_modulus.n = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode([0xfe; 256]);
    for key in [invalid, even_modulus] {
        assert_eq!(
            verifier.replace_keys(JwksResponse::new(vec![key])),
            Err(AdmissionError::Configuration)
        );
    }
    assert!(verifier.consume_at(&token(&claims(now)), now).is_ok());
}
