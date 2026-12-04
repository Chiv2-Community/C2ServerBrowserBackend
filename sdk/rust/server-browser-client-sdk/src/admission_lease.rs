//! Registration-bound offline admission state. No network work runs during login.
use crate::{
    admission::{AdmissionError, AdmissionVerifier, IssuerKeys, KeySnapshot},
    models::{GameAdmissionClaims, JwksResponse},
};
use std::{
    sync::{Arc, Mutex},
    time::Instant,
};

#[derive(Debug)]
struct Lease {
    server_id: String,
    issuer: String,
    verifier: Arc<AdmissionVerifier>,
    deadline: Option<Instant>,
}

/// Lease gating and replay state shared by registration and native login hooks.
#[derive(Debug, Default)]
pub struct AdmissionLease {
    lease: Mutex<Option<Lease>>,
    pub(crate) shared_keys: Option<Arc<IssuerKeys>>,
}

impl AdmissionLease {
    /// Use externally refreshed issuer keys across registration lifetimes.
    /// A live registration is still required before checking any ticket.
    #[must_use]
    pub fn with_issuer_keys(keys: Arc<IssuerKeys>) -> Self {
        Self {
            shared_keys: Some(keys),
            lease: Mutex::default(),
        }
    }

    /// Publish confirmed registration state; preserve replays for the same identity.
    ///
    /// # Errors
    /// Rejects poisoned state, invalid registration identities, and malformed keys.
    pub fn publish(
        &self,
        issuer: &str,
        server_id: Option<&str>,
        deadline: Option<Instant>,
        keys: Option<JwksResponse>,
    ) -> Result<(), AdmissionError> {
        self.publish_snapshot(
            issuer,
            server_id,
            deadline,
            keys.map(AdmissionVerifier::decode_keys).transpose(),
        )
    }

    pub(crate) fn publish_snapshot(
        &self,
        issuer: &str,
        server_id: Option<&str>,
        deadline: Option<Instant>,
        keys: Result<Option<KeySnapshot>, AdmissionError>,
    ) -> Result<(), AdmissionError> {
        let mut lease = self
            .lease
            .lock()
            .map_err(|_| AdmissionError::KeysUnavailable)?;
        let Some(server_id) = server_id else {
            *lease = None;
            return Ok(());
        };
        if let Some(current) = lease
            .as_mut()
            .filter(|current| current.server_id == server_id && current.issuer == issuer)
        {
            current.deadline = deadline;
        } else {
            *lease = None;
            *lease = Some(Lease {
                issuer: issuer.to_owned(),
                server_id: server_id.to_owned(),
                verifier: Arc::new(match &self.shared_keys {
                    Some(keys) => {
                        AdmissionVerifier::with_keys(issuer, server_id, Arc::clone(keys))?
                    }
                    None => AdmissionVerifier::new(issuer, server_id)?,
                }),
                deadline,
            });
        }
        if let Some(current) = lease.as_mut() {
            if let Err(error) = keys
                .and_then(|keys| keys.map_or(Ok(()), |keys| current.verifier.install_keys(keys)))
            {
                current.deadline = None;
                return Err(error);
            }
        }
        drop(lease);
        Ok(())
    }

    /// Stop admitting without forgetting consumed tokens.
    pub fn pause(&self) {
        if let Ok(mut lease) = self.lease.lock() {
            if let Some(lease) = lease.as_mut() {
                lease.deadline = None;
            }
        }
    }

    /// Refreshing an obsolete snapshot cannot replace a newer registration.
    #[must_use]
    pub fn verifier_for_refresh(&self) -> Option<Arc<AdmissionVerifier>> {
        self.lease
            .lock()
            .ok()?
            .as_ref()
            .map(|lease| Arc::clone(&lease.verifier))
    }

    /// Authenticate without consuming; completion must still consume atomically.
    ///
    /// # Errors
    /// Rejects inactive leases and invalid admissions.
    pub fn verify(&self, token: &str) -> Result<GameAdmissionClaims, AdmissionError> {
        self.check(token, false)
    }

    /// Verify and consume within the last confirmed registration lease.
    ///
    /// # Errors
    /// Rejects inactive leases, invalid admissions, and replayed admissions.
    pub fn consume(&self, token: &str) -> Result<GameAdmissionClaims, AdmissionError> {
        self.check(token, true)
    }

    fn check(&self, token: &str, consume: bool) -> Result<GameAdmissionClaims, AdmissionError> {
        let guard = self
            .lease
            .lock()
            .map_err(|_| AdmissionError::KeysUnavailable)?;
        let lease = guard
            .as_ref()
            .filter(|lease| {
                lease
                    .deadline
                    .is_some_and(|deadline| deadline > Instant::now())
            })
            .ok_or(AdmissionError::KeysUnavailable)?;
        let result = if consume {
            lease.verifier.consume(token)
        } else {
            lease.verifier.verify(token)
        };
        drop(guard);
        result
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    const ISSUER: &str = "https://browser.example";
    const SERVER: &str = "18e532b1-6733-4b5a-9ffb-1cd7838bc7e4";

    #[test]
    fn pause_expiry_and_renewal_preserve_the_verifier() {
        let state = AdmissionLease::default();
        assert_eq!(state.verify("bad"), Err(AdmissionError::KeysUnavailable));
        state
            .publish(
                ISSUER,
                Some(SERVER),
                Some(Instant::now() + Duration::from_secs(60)),
                None,
            )
            .unwrap();
        let original = state.verifier_for_refresh().unwrap();
        assert_eq!(state.verify("bad"), Err(AdmissionError::Rejected));
        state.pause();
        assert_eq!(state.consume("bad"), Err(AdmissionError::KeysUnavailable));
        for deadline in [
            None,
            Some(Instant::now()),
            Some(Instant::now() + Duration::from_secs(60)),
        ] {
            state.publish(ISSUER, Some(SERVER), deadline, None).unwrap();
            assert!(Arc::ptr_eq(
                &original,
                &state.verifier_for_refresh().unwrap()
            ));
        }
        assert_eq!(state.consume("bad"), Err(AdmissionError::Rejected));
    }

    #[test]
    fn new_registration_isolated_from_old_refreshes_and_invalid_publications() {
        let state = AdmissionLease::default();
        state.publish(ISSUER, Some(SERVER), None, None).unwrap();
        let old = state.verifier_for_refresh().unwrap();
        state
            .publish(
                ISSUER,
                Some("18e532b1-6733-4b5a-9ffb-1cd7838bc7e5"),
                None,
                None,
            )
            .unwrap();
        let new = state.verifier_for_refresh().unwrap();
        assert!(!Arc::ptr_eq(&old, &new));
        old.replace_keys(JwksResponse::new(vec![])).unwrap();
        assert!(Arc::ptr_eq(&new, &state.verifier_for_refresh().unwrap()));
        assert!(state.publish(ISSUER, Some("invalid"), None, None).is_err());
        assert!(state.verifier_for_refresh().is_none());
        state.publish(ISSUER, None, None, None).unwrap();
        assert_eq!(state.verify("bad"), Err(AdmissionError::KeysUnavailable));
    }
}
