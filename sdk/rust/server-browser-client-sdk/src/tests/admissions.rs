use super::*;
use crate::{
    admission::AdmissionError, admission_lease::AdmissionLease,
    registration_admission::RegistrationAdmissions,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};

fn jwks_server(statuses: Vec<u16>) -> (String, std::thread::JoinHandle<()>) {
    let body = serde_json::to_vec(&models::JwksResponse::new(vec![admission_support::keys()
        .1
        .clone()]))
    .unwrap();
    admission_support::jwks_server(
        statuses
            .into_iter()
            .map(|status| (status, body.clone()))
            .collect(),
    )
}

fn probe() -> String {
    format!(
        "{}.e30.AA",
        URL_SAFE_NO_PAD.encode(br#"{"alg":"RS256","typ":"unchained-game-join+jwt","kid":"key"}"#)
    )
}

#[tokio::test]
async fn issuer_refresh_before_registration_is_used_by_later_leases() {
    use crate::admission::IssuerKeys;
    let (issuer, server) = jwks_server(vec![200]);
    let keys = Arc::new(IssuerKeys::new(&issuer).unwrap());
    keys.refresh(&reqwest::Client::new()).await.unwrap();
    let lease = AdmissionLease::with_issuer_keys(keys);
    assert_eq!(lease.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    lease
        .publish(
            &issuer,
            Some("18e532b1-6733-4b5a-9ffb-1cd7838bc7e4"),
            Some(Instant::now() + Duration::from_secs(10)),
            None,
        )
        .unwrap();
    assert_eq!(
        lease.verify(&probe()),
        Err(AdmissionError::InvalidSignature)
    );
    server.join().unwrap();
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
    assert_eq!(
        state.verify(&probe()),
        Err(AdmissionError::InvalidSignature)
    );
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
    assert_eq!(
        state.verify(&probe()),
        Err(AdmissionError::InvalidSignature)
    );
    fixture.registration.stop().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    server.join().unwrap();
}

#[tokio::test]
async fn retry_pauses_previously_active_admissions() {
    let (issuer, server) = jwks_server(vec![200]);
    let mut fixture = fixture();
    let state = attach(&mut fixture, issuer);
    fixture.registration.poll().await.unwrap();
    assert_eq!(
        state.verify(&probe()),
        Err(AdmissionError::InvalidSignature)
    );
    fixture.clock.advance(30);
    fixture
        .transport
        .failures
        .lock()
        .unwrap()
        .push_back(RequestFailure::Transport);
    fixture.registration.poll().await.unwrap();
    assert_eq!(state.verify(&probe()), Err(AdmissionError::KeysUnavailable));
    server.join().unwrap();
}

#[tokio::test]
async fn dropping_an_active_manager_pauses_its_shared_admission_state() {
    let (issuer, server) = jwks_server(vec![200]);
    let mut fixture = fixture();
    let state = attach(&mut fixture, issuer);
    fixture.registration.poll().await.unwrap();
    assert_eq!(
        state.verify(&probe()),
        Err(AdmissionError::InvalidSignature)
    );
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
        while state.verify(&probe()) != Err(AdmissionError::InvalidSignature) {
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
