//! Admission follows accepted lifecycle state, never raw transport responses.
use crate::{admission::AdmissionVerifier, admission_lease::AdmissionLease, Event, SdkError};
use std::{
    sync::Arc,
    time::{Duration, Instant},
};

#[derive(Clone)]
pub struct RegistrationAdmissions {
    pub(crate) state: Arc<AdmissionLease>,
    pub(crate) issuer: String,
    pub(crate) client: reqwest::Client,
}

impl RegistrationAdmissions {
    pub(crate) async fn observe(
        &self,
        event: &Result<Event, SdkError>,
        lease: Option<(&str, Instant)>,
    ) {
        match event {
            Ok(Event::Registered { .. } | Event::Updated | Event::Heartbeat) => {
                let Some((id, deadline)) = lease else {
                    self.state.pause();
                    return;
                };
                let keys = if self.state.shared_keys.is_none()
                    && matches!(event, Ok(Event::Registered { .. }))
                {
                    // Every registration fetches before publishing admission trust.
                    AdmissionVerifier::fetch_keys(&self.issuer, &self.client)
                        .await
                        .and_then(AdmissionVerifier::decode_keys)
                        .ok()
                } else {
                    None
                };
                if self
                    .state
                    .publish_snapshot(&self.issuer, Some(id), Some(deadline), Ok(keys))
                    .is_err()
                {
                    self.state.pause();
                }
            }
            Err(_) | Ok(Event::RegistrationLost | Event::RetryScheduled(_)) => self.state.pause(),
            Ok(Event::Waiting(_)) => {}
        }
    }

    pub(crate) async fn refresh(&self) {
        loop {
            let mut delay = 2;
            if let Some(verifier) = self.state.verifier_for_refresh() {
                if verifier.refresh_keys(&self.client).await.is_ok() {
                    delay = 30;
                }
            }
            tokio::time::sleep(Duration::from_secs(delay)).await;
        }
    }
}

pub struct PauseAdmissions(pub(crate) Arc<AdmissionLease>);
impl Drop for PauseAdmissions {
    fn drop(&mut self) {
        self.0.pause();
    }
}
