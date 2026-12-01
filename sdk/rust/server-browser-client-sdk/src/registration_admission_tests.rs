use super::*;
use crate::{
    admission::AdmissionError, admission_lease::AdmissionLease,
    registration_admission::RegistrationAdmissions,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};
use rsa::{traits::PublicKeyParts, RsaPrivateKey};
use std::io::{Read, Write};

fn jwks_server(statuses: Vec<u16>) -> (String, std::thread::JoinHandle<()>) {
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let issuer = format!("http://{}", listener.local_addr().unwrap());
    let key = RsaPrivateKey::new(&mut rand::thread_rng(), 2048).unwrap();
    let body = serde_json::to_vec(&serde_json::json!({"keys":[{
        "kty":"RSA","alg":"RS256","use":"sig","kid":"key",
        "n":URL_SAFE_NO_PAD.encode(key.n().to_bytes_be()),"e":URL_SAFE_NO_PAD.encode(key.e().to_bytes_be())
    }]})).unwrap();
    let task = std::thread::spawn(move || {
        for status in statuses {
            let (mut stream, _) = listener.accept().unwrap();
            stream
                .set_read_timeout(Some(Duration::from_secs(5)))
                .unwrap();
            let mut request = [0; 4096];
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
    (issuer, task)
}

fn probe() -> String {
    format!(
        "{}.e30.AA",
        URL_SAFE_NO_PAD.encode(br#"{"alg":"RS256","typ":"unchained-game-join+jwt","kid":"key"}"#)
    )
}

fn attach(fixture: &mut Fixture, issuer: String) -> Arc<AdmissionLease> {
    let state = Arc::new(AdmissionLease::default());
    fixture.transport.uuid_ids.set(true);
    fixture.registration.admissions = Some(RegistrationAdmissions {
        state: Arc::clone(&state),
        issuer,
        client: reqwest::Client::builder()
            .no_proxy()
            .timeout(Duration::from_secs(5))
            .build()
            .unwrap(),
    });
    state
}

#[tokio::test]
async fn accepted_registrations_fetch_keys_and_loss_pauses_before_reregistration() {
    let (issuer, server) = jwks_server(vec![200, 200]);
    let mut fixture = fixture();
    let state = attach(&mut fixture, issuer);
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    fixture.registration.poll().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::Rejected));
    let original = state.verifier_for_refresh().unwrap();
    fixture.clock.advance(30);
    fixture.registration.poll().await.unwrap();
    assert!(Arc::ptr_eq(
        &original,
        &state.verifier_for_refresh().unwrap()
    ));
    fixture.clock.advance(30);
    fixture
        .transport
        .failures
        .lock()
        .unwrap()
        .push_back(RequestFailure::Http(404));
    assert_eq!(
        fixture.registration.poll().await.unwrap(),
        Event::RegistrationLost
    );
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    fixture.registration.poll().await.unwrap();
    assert!(!Arc::ptr_eq(
        &original,
        &state.verifier_for_refresh().unwrap()
    ));
    assert_eq!(state.verify(&probe()), Err(AdmissionError::Rejected));
    fixture.registration.stop().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    server.join().unwrap();
}

#[tokio::test]
async fn failed_jwks_and_retry_or_drop_never_leave_admission_active() {
    let (issuer, server) = jwks_server(vec![503]);
    let mut fixture = fixture();
    let state = attach(&mut fixture, issuer);
    fixture.registration.poll().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    fixture.clock.advance(30);
    fixture
        .transport
        .failures
        .lock()
        .unwrap()
        .push_back(RequestFailure::Transport);
    fixture.registration.poll().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    drop(fixture.registration);
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    server.join().unwrap();
}

#[tokio::test]
async fn dropping_an_active_manager_pauses_its_shared_admission_state() {
    let (issuer, server) = jwks_server(vec![200]);
    let mut fixture = fixture();
    let state = attach(&mut fixture, issuer);
    fixture.registration.poll().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::Rejected));
    drop(fixture.registration);
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    server.join().unwrap();
}

#[tokio::test]
async fn driver_refresh_recovers_keys_without_replacing_the_verifier() {
    let (issuer, server) = jwks_server(vec![503, 200]);
    let mut fixture = fixture();
    let state = attach(&mut fixture, issuer);
    fixture.registration.poll().await.unwrap();
    let original = state.verifier_for_refresh().unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    let control = RegistrationControl::default();
    let driver = fixture.registration.run(&control, |_| {});
    tokio::pin!(driver);
    let recovered = async {
        while state.verify(&probe()) != Err(AdmissionError::Rejected) {
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    };
    tokio::select! {
        result = &mut driver => panic!("driver stopped before refresh: {result:?}"),
        result = tokio::time::timeout(Duration::from_secs(5), recovered) => {
            result.unwrap();
            assert!(Arc::ptr_eq(&original, &state.verifier_for_refresh().unwrap()));
            control.cancel();
            driver.await.unwrap();
        }
    }
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    server.join().unwrap();
}
