use super::*;
use std::{
    io::{Read, Write},
    net::{TcpListener, TcpStream},
    thread,
};

fn read_request(stream: &mut TcpStream) -> (String, Value) {
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut bytes = Vec::new();
    let end = loop {
        let mut byte = [0];
        stream.read_exact(&mut byte).unwrap();
        bytes.push(byte[0]);
        if bytes.ends_with(b"\r\n\r\n") {
            break bytes.len();
        }
    };
    let headers = String::from_utf8(bytes).unwrap();
    let length: usize = headers
        .lines()
        .find_map(|line| {
            let (key, value) = line.split_once(':')?;
            key.eq_ignore_ascii_case("content-length")
                .then(|| value.trim().parse().unwrap())
        })
        .unwrap();
    let mut body = vec![0; length];
    stream.read_exact(&mut body).unwrap();
    assert!(end < 8192);
    (headers, serde_json::from_slice(&body).unwrap())
}

fn respond(stream: &mut TcpStream, status: u16, body: &Value) {
    let body = serde_json::to_vec(body).unwrap();
    write!(stream, "HTTP/1.1 {status} Test\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", body.len()).unwrap();
    stream.write_all(&body).unwrap();
}

#[tokio::test]
async fn offline_admission_never_requests_a_session() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let issuer = format!("http://{}", listener.local_addr().unwrap());
    let worker = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let (_, challenge) = read_request(&mut stream);
        let body =
            json!({"challenge_id":"c".repeat(43),"server_id":"server","expires_at":2_000_000_000})
                .to_string();
        write!(stream,"HTTP/1.1 200 OK\r\nX-PlayFab-Validation: disabled\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{body}",body.len()).unwrap();
        let (mut stream, _) = listener.accept().unwrap();
        let (_, issue) = read_request(&mut stream);
        assert_eq!(
            challenge["commitment"],
            format!(
                "{:x}",
                Sha256::digest(issue["secret"].as_str().unwrap().as_bytes())
            )
        );
        respond(
            &mut stream,
            200,
            &json!({"ticket":"h.p.s","server_id":"server","expires_at":2_000_000_000}),
        );
    });
    let result = issue_with_session(
        &issuer,
        "127.0.0.1:7777".parse().unwrap(),
        "abc",
        || async { panic!("offline mode requested a credential") },
    )
    .await
    .unwrap();
    assert_eq!(result.ticket.as_deref(), Some("h.p.s"));
    worker.join().unwrap();
}

#[tokio::test]
async fn ambiguous_challenge_policy_requests_a_session() {
    for headers in [
        "",
        "X-PlayFab-Validation: enabled\r\n",
        "X-PlayFab-Validation: unknown\r\n",
        "X-PlayFab-Validation: disabled, enabled\r\n",
        "X-PlayFab-Validation: disabled\r\nX-PlayFab-Validation: disabled\r\n",
    ] {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let issuer = format!("http://{}", listener.local_addr().unwrap());
        let worker = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            read_request(&mut stream);
            let body = json!({"challenge_id":"c".repeat(43),"server_id":"server","expires_at":2_000_000_000}).to_string();
            write!(stream,"HTTP/1.1 200 OK\r\n{headers}Content-Type: application/json\r\nContent-Length: {}\r\n\r\n{body}",body.len()).unwrap();
        });
        let mut requested = false;
        let result = issue_with_session(&issuer, "127.0.0.1:7777".parse().unwrap(), "abc", || {
            requested = true;
            std::future::ready(None)
        })
        .await;
        assert!(requested && result.is_none());
        worker.join().unwrap();
    }
}

fn fixture(
    publish_status: u16,
    issue_status: u16,
    foreign_proof: bool,
) -> (
    String,
    String,
    thread::JoinHandle<()>,
    thread::JoinHandle<()>,
) {
    let backend = TcpListener::bind("127.0.0.1:0").unwrap();
    let provider = TcpListener::bind("127.0.0.1:0").unwrap();
    let issuer = format!("http://{}", backend.local_addr().unwrap());
    let endpoint = format!("http://{}", provider.local_addr().unwrap());
    let backend_thread = thread::spawn(move || {
        for index in 0..if publish_status == 200 { 2 } else { 1 } {
            let (mut stream, _) = backend.accept().unwrap();
            let (headers, body) = read_request(&mut stream);
            assert!(!headers.to_ascii_lowercase().contains("x-authorization"));
            assert!(!headers.contains("private-player-session"));
            assert!(!body.to_string().contains("private-player-session"));
            if index == 0 {
                assert!(headers.starts_with("POST /api/v1/auth/challenge "));
                assert_eq!(body["playfab_id"], "ABC");
                respond(
                    &mut stream,
                    200,
                    &json!({"challenge_id":"c".repeat(43), "server_id":"server", "expires_at":2_000_000_000}),
                );
            } else {
                assert!(headers.starts_with("POST /api/v1/auth/token "));
                respond(
                    &mut stream,
                    issue_status,
                    &if issue_status == 200 {
                        json!({"ticket":"h.p.s","server_id":"server","expires_at":2_000_000_000})
                    } else {
                        json!({"status":"unavailable","message":"test"})
                    },
                );
            }
        }
    });
    let provider_thread = thread::spawn(move || {
        let mut proof = None;
        let count = if foreign_proof { 5 } else { 6 };
        for index in 0..count {
            let (mut stream, _) = provider.accept().unwrap();
            let (headers, body) = read_request(&mut stream);
            assert!(headers
                .to_ascii_lowercase()
                .contains("x-authorization: private-player-session"));
            let response = match index {
                0 => {
                    assert!(headers.starts_with("POST /GetAccountInfo "));
                    json!({"AccountInfo":{"PlayFabId":"ABC"}})
                }
                2 => {
                    assert_eq!(body["Permission"], "Public");
                    proof = Some(body["Data"][PROOF_KEY].as_str().unwrap().to_owned());
                    json!({})
                }
                4 if !foreign_proof => {
                    assert_eq!(body["KeysToRemove"], json!([PROOF_KEY]));
                    proof = None;
                    json!({})
                }
                _ => {
                    assert!(headers.starts_with("POST /GetUserData "));
                    json!({"Data":proof.as_ref().map_or_else(|| json!({}), |proof|
                        json!({(PROOF_KEY):{"Value":if foreign_proof { "other-proof" } else { proof }}}))})
                }
            };
            respond(
                &mut stream,
                if index == 2 { publish_status } else { 200 },
                &json!({"code":200,"data":response}),
            );
        }
    });
    (issuer, endpoint, backend_thread, provider_thread)
}

#[tokio::test]
async fn exchange_preserves_credential_boundary_and_cleans_after_failures() {
    for (publish, issue, foreign) in [
        (200, 200, false),
        (503, 200, false),
        (200, 503, false),
        (200, 200, true),
    ] {
        let (issuer, endpoint, backend, provider) = fixture(publish, issue, foreign);
        let result = issue_with(
            &issuer,
            "127.0.0.1:7777".parse().unwrap(),
            "abc",
            || async { Some("private-player-session".to_owned()) },
            &endpoint,
        )
        .await
        .unwrap();
        assert_eq!(result.ticket.is_some(), publish == 200 && issue == 200);
        assert_eq!(result.cleanup_verified, !foreign);
        backend.join().unwrap();
        provider.join().unwrap();
    }
}
