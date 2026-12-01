use super::*;
mod exchange;

#[test]
fn trust_is_explicit_and_never_forwards_to_insecure_remote_endpoints() {
    assert_eq!(
        trusted_backend("https://browser.example/").as_deref(),
        Some("https://browser.example")
    );
    assert!(trusted_backend("http://127.0.0.1:1234").is_some());
    assert!(trusted_backend("http://[::1]:1234").is_some());
    for url in [
        "http://browser.example",
        "http://localhost",
        "https://user:pass@browser.example",
        "https://browser.example/?token=x",
        "https://browser.example/#x",
    ] {
        assert!(trusted_backend(url).is_none());
    }
}

#[test]
fn proof_commitment_binds_origin_server_account_and_challenge() {
    assert_eq!(PROOF_KEY, "UnchainedJoin_v1");
    assert_eq!(
        proof_value(
            "https://browser.example",
            "server-1",
            "abc123",
            &"c".repeat(43),
            &"d".repeat(64)
        )
        .unwrap(),
        "uc-proof-v1:6205faeb8b646982ebe2fbc7aaa3c6e34d7ed72f03222965824407f5342557d8"
    );
    let proof = |origin: &str, server: &str, id: &str, challenge: &str| {
        proof_value(origin, server, id, challenge, &"b".repeat(64))
    };
    let first = proof("https://browser.example", "server", "ABC", &"c".repeat(43)).unwrap();
    assert_eq!(
        first,
        proof("https://browser.example", "server", "abc", &"c".repeat(43)).unwrap()
    );
    for other in [
        proof("https://other.example", "server", "ABC", &"c".repeat(43)),
        proof("https://browser.example", "other", "ABC", &"c".repeat(43)),
        proof("https://browser.example", "server", "DEF", &"c".repeat(43)),
        proof("https://browser.example", "server", "ABC", &"d".repeat(43)),
    ] {
        assert_ne!(first, other.unwrap());
    }
}

#[test]
fn malformed_proof_inputs_are_rejected() {
    let challenge = "c".repeat(43);
    let commitment = "d".repeat(64);
    for (origin, server, id, challenge, commitment) in [
        (
            "http://remote.example",
            "server",
            "ABC",
            challenge.as_str(),
            commitment.as_str(),
        ),
        (
            "https://browser.example",
            "",
            "ABC",
            &challenge,
            &commitment,
        ),
        (
            "https://browser.example",
            "server",
            "nothex",
            &challenge,
            &commitment,
        ),
        (
            "https://browser.example",
            "server",
            "ABC",
            "short",
            &commitment,
        ),
        (
            "https://browser.example",
            "server",
            "ABC",
            &challenge,
            "UPPERCASE",
        ),
    ] {
        assert!(proof_value(origin, server, id, challenge, commitment).is_none());
    }
}

#[test]
fn tickets_are_bounded_and_not_opaque_grants() {
    assert!(admission_ticket("h.p.s"));
    for ticket in ["", "ucj1.server.ticket", "a..b", "a.b", "a.b.c.d", "a.b.c="] {
        assert!(!admission_ticket(ticket));
    }
    assert!(!admission_ticket(&format!(
        "h.{}.s",
        "a".repeat(MAX_TICKET_BYTES)
    )));
}

#[tokio::test]
async fn invalid_destinations_fail_before_touching_player_credentials() {
    for backend in [
        "http://remote.example",
        "https://user:pass@browser.example",
        "not a URL",
    ] {
        assert!(
            issue_admission(backend, "127.0.0.1:7777".parse().unwrap(), "ABC", "private")
                .await
                .is_none()
        );
    }
    assert!(issue_admission(
        "https://browser.example",
        "127.0.0.1:0".parse().unwrap(),
        "ABC",
        "private"
    )
    .await
    .is_none());
}

#[test]
fn diagnostics_never_include_admission_credentials() {
    let attempt = AdmissionAttempt {
        ticket: Some("private-ticket".into()),
        cleanup_verified: false,
    };
    assert!(!format!("{attempt:?}").contains("private-ticket"));
}
