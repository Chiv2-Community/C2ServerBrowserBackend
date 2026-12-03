use super::*;
use crate::models::Jwk;
use jsonwebtoken::{encode, EncodingKey, Header};
use rsa::{pkcs1::EncodeRsaPrivateKey, traits::PublicKeyParts, RsaPrivateKey};
use serde_json::{json, Value};
use std::sync::{Arc, Barrier, OnceLock};

const SERVER: &str = "18e532b1-6733-4b5a-9ffb-1cd7838bc7e4";
const ISSUER: &str = "https://browser.example";
fn jwks_server(responses: Vec<(u16, Vec<u8>)>) -> (String, std::thread::JoinHandle<()>) {
    use std::io::{Read, Write};
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let issuer = format!("http://{}", listener.local_addr().unwrap());
    let thread = std::thread::spawn(move || {
        for (status, body) in responses {
            let (mut stream, _) = listener.accept().unwrap();
            stream
                .set_read_timeout(Some(std::time::Duration::from_secs(5)))
                .unwrap();
            let mut request = [0u8; 4096];
            let size = stream.read(&mut request).unwrap();
            assert!(std::str::from_utf8(&request[..size])
                .unwrap()
                .starts_with("GET /api/v1/auth/jwks.json "));
            write!(
                stream,
                "HTTP/1.1 {status} Test\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            )
            .unwrap();
            stream.write_all(&body).unwrap();
        }
    });
    (issuer, thread)
}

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

fn keys() -> &'static (EncodingKey, Jwk) {
    static KEYS: OnceLock<(EncodingKey, Jwk)> = OnceLock::new();
    KEYS.get_or_init(|| {
        let key = RsaPrivateKey::new(&mut rand::thread_rng(), 2048).unwrap();
        let der = key.to_pkcs1_der().unwrap();
        let encode = |bytes: &[u8]| base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(bytes);
        (
            EncodingKey::from_rsa_der(der.as_bytes()),
            Jwk::new(
                "RSA".into(),
                "RS256".into(),
                "sig".into(),
                "key".into(),
                encode(&key.n().to_bytes_be()),
                encode(&key.e().to_bytes_be()),
            ),
        )
    })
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
        Err(AdmissionError::Rejected)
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
fn early_verification_rechecks_keys_and_claims() {
    let now = AdmissionVerifier::now().unwrap();
    let verifier = verifier();
    for (field, value) in [
        ("iss", json!("other")),
        ("sub", json!("not-a-playfab-id")),
        ("exp", json!(now)),
    ] {
        let mut bad = claims(now);
        bad[field] = value;
        assert_eq!(
            verifier.validate_at(&token(&bad), now, false),
            Err(AdmissionError::Rejected)
        );
    }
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
        bad[field] = value;
        assert_eq!(
            verifier.consume_at(&token(&bad), now),
            Err(AdmissionError::Rejected),
            "{field}"
        );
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
    verifier.state.lock().unwrap().refreshed =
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
    assert_eq!(
        verifier.replace_keys(JwksResponse::new(vec![invalid])),
        Err(AdmissionError::Configuration)
    );
    assert!(verifier.consume_at(&token(&claims(now)), now).is_ok());
}
