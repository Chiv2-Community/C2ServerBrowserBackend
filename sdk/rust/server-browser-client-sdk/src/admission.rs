//! Offline game admission with bounded keys and atomic, process-local replay state.
//!
//! Use [`AdmissionVerifier::refresh_keys`] after every registration/re-registration
//! and periodically outside login. Fetching, key validation, claims and replay
//! protection belong to this SDK, not native game hooks.
//! Unknown keys never trigger network work. Create a verifier for each fresh live
//! registration; never restore registration UUIDs or clear replay state mid-lease.

use crate::models::{GameAdmissionClaims, JwksResponse};
use base64::Engine;
use jsonwebtoken::{decode, Algorithm, DecodingKey, Validation};
use std::{
    collections::HashMap,
    fmt,
    sync::{Arc, Mutex},
    time::{SystemTime, UNIX_EPOCH},
};

const MAX_TOKEN_BYTES: usize = 16384;
const MAX_KEYS: usize = 8;
// A 60s ticket lifetime can overlap two issuer rate-limit windows. Include
// requests already in flight when the first window starts (GameJoinService).
const MAX_REPLAYS: usize = 2 * 1024 + 8;
const MAX_KEY_AGE: u64 = 300;

/// Credential-safe rejection; no token or provider claims are retained in errors.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AdmissionError {
    /// Invalid pinned issuer, registration UUID, or key snapshot.
    Configuration,
    /// No fresh verification key is available.
    KeysUnavailable,
    /// Invalid header, claims, or identity.
    Rejected,
    /// JWT signature did not match the signing key.
    InvalidSignature,
    /// Authenticated token targets another registration.
    AudienceMismatch,
    /// Authenticated token has expired.
    Expired,
    /// This admission has already been consumed.
    Replay,
    /// Replay protection is full; admission fails closed.
    Capacity,
}

impl fmt::Display for AdmissionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for AdmissionError {}

pub(crate) type KeySnapshot = HashMap<String, DecodingKey>;

#[derive(Default)]
struct Snapshot {
    keys: KeySnapshot,
    refreshed: Option<std::time::Instant>,
}

/// Signing keys shared by all admission audiences for one configured issuer.
pub struct IssuerKeys {
    issuer: String,
    snapshot: Mutex<Snapshot>,
    refresh_lock: tokio::sync::Mutex<()>,
}

impl fmt::Debug for IssuerKeys {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("IssuerKeys").finish_non_exhaustive()
    }
}

impl IssuerKeys {
    /// # Errors
    /// Rejects invalid issuer URLs.
    pub fn new(issuer: &str) -> Result<Self, AdmissionError> {
        if issuer.len() > 2048
            || issuer.ends_with('/')
            || crate::playfab::trusted_backend_url(issuer).is_none()
        {
            return Err(AdmissionError::Configuration);
        }
        Ok(Self {
            issuer: issuer.into(),
            snapshot: Mutex::default(),
            refresh_lock: tokio::sync::Mutex::new(()),
        })
    }

    /// Replace the complete snapshot, serializing concurrent network refreshes.
    /// # Errors
    /// Failed fetches and invalid keys leave the previous snapshot untouched.
    pub async fn refresh(&self, client: &reqwest::Client) -> Result<JwksResponse, AdmissionError> {
        let _guard = self.refresh_lock.lock().await;
        let jwks = AdmissionVerifier::fetch_keys(&self.issuer, client).await?;
        self.install(AdmissionVerifier::decode_keys(jwks.clone())?)?;
        Ok(jwks)
    }

    fn install(&self, keys: KeySnapshot) -> Result<(), AdmissionError> {
        *self
            .snapshot
            .lock()
            .map_err(|_| AdmissionError::KeysUnavailable)? = Snapshot {
            keys,
            refreshed: Some(std::time::Instant::now()),
        };
        Ok(())
    }
}

struct State {
    consumed: HashMap<String, i64>,
}

// jsonwebtoken ignores unknown JOSE extensions. Admissions permit only these fields.
#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct AdmissionHeader {
    #[serde(rename = "alg")]
    _algorithm: Algorithm, // decode enforces the pinned algorithm after key lookup.
    kid: String,
    typ: String,
}

/// Signature validation and replay consumption happen synchronously without I/O.
///
/// Share one instance across all login paths for a registration. Key refreshes
/// replace the entire snapshot atomically without clearing consumed admissions.
pub struct AdmissionVerifier {
    keys: Arc<IssuerKeys>,
    validation: Validation,
    state: Mutex<State>,
}

impl fmt::Debug for AdmissionVerifier {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AdmissionVerifier").finish_non_exhaustive()
    }
}

fn canonical_uuid(value: &str) -> bool {
    value.len() == 36
        && value.bytes().enumerate().all(|(index, byte)| {
            if matches!(index, 8 | 13 | 18 | 23) {
                byte == b'-'
            } else {
                byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)
            }
        })
}

impl AdmissionVerifier {
    /// Fetch and install this issuer's bounded JWKS without clearing replay state.
    /// Call after every registration/re-registration and periodically off-thread.
    ///
    /// # Errors
    /// Rejects failed/redirected HTTP responses, oversized bodies and invalid keys.
    pub async fn refresh_keys(
        &self,
        client: &reqwest::Client,
    ) -> Result<JwksResponse, AdmissionError> {
        self.keys.refresh(client).await
    }

    pub(crate) async fn fetch_keys(
        issuer: &str,
        client: &reqwest::Client,
    ) -> Result<JwksResponse, AdmissionError> {
        if crate::playfab::trusted_backend(issuer).as_deref() != Some(issuer) {
            return Err(AdmissionError::Configuration);
        }
        let url = format!("{issuer}/api/v1/auth/jwks.json");
        tokio::time::timeout(std::time::Duration::from_secs(5), async {
            let mut response = client
                .get(&url)
                .send()
                .await
                .map_err(|_| AdmissionError::KeysUnavailable)?;
            if !response.status().is_success() || response.url().as_str() != url {
                return Err(AdmissionError::KeysUnavailable);
            }
            let mut bytes = Vec::new();
            while let Some(chunk) = response
                .chunk()
                .await
                .map_err(|_| AdmissionError::KeysUnavailable)?
            {
                if chunk.len() > 32_768 - bytes.len() {
                    return Err(AdmissionError::Configuration);
                }
                bytes.extend_from_slice(&chunk);
            }
            serde_json::from_slice(&bytes).map_err(|_| AdmissionError::Configuration)
        })
        .await
        .map_err(|_| AdmissionError::KeysUnavailable)?
    }

    /// Pin the configured backend issuer and this process's fresh registration.
    ///
    /// # Errors
    /// Rejects non-HTTPS issuers (except loopback HTTP) or malformed UUIDs.
    pub fn new(issuer: &str, server_id: &str) -> Result<Self, AdmissionError> {
        Self::with_keys(issuer, server_id, Arc::new(IssuerKeys::new(issuer)?))
    }

    pub(crate) fn with_keys(
        issuer: &str,
        server_id: &str,
        keys: Arc<IssuerKeys>,
    ) -> Result<Self, AdmissionError> {
        if keys.issuer != issuer || !canonical_uuid(server_id) {
            return Err(AdmissionError::Configuration);
        }
        let mut validation = Validation::new(Algorithm::RS256);
        validation.leeway = 0;
        validation.validate_nbf = true;
        validation.set_issuer(&[issuer]);
        validation.set_audience(&[format!("urn:unchained:server:{server_id}")]);
        validation.set_required_spec_claims(&["iss", "aud", "sub", "exp", "nbf"]);
        Ok(Self {
            keys,
            validation,
            state: Mutex::new(State {
                consumed: HashMap::new(),
            }),
        })
    }

    /// Install a successfully fetched JWKS snapshot, retaining replay state.
    ///
    /// Empty snapshots revoke all keys. Retained rotation keys must be included
    /// by the backend; removed keys cannot verify even unexpired admissions.
    ///
    /// # Errors
    /// Rejects duplicate IDs, unsupported keys, oversized snapshots, or bad RSA.
    pub fn replace_keys(&self, jwks: JwksResponse) -> Result<(), AdmissionError> {
        self.install_keys(Self::decode_keys(jwks)?)
    }

    pub(crate) fn decode_keys(jwks: JwksResponse) -> Result<KeySnapshot, AdmissionError> {
        if jwks.keys.len() > MAX_KEYS {
            return Err(AdmissionError::Configuration);
        }
        let mut keys = HashMap::new();
        for jwk in jwks.keys {
            if jwk.kty != "RSA"
                || jwk.alg != "RS256"
                || jwk.r#use != "sig"
                || jwk.kid.is_empty()
                || jwk.kid.len() > 128
                || keys.contains_key(&jwk.kid)
                || !(342..=1366).contains(&jwk.n.len())
                || jwk.e != "AQAB"
            {
                return Err(AdmissionError::Configuration);
            }
            let modulus = base64::engine::general_purpose::URL_SAFE_NO_PAD
                .decode(jwk.n)
                .map_err(|_| AdmissionError::Configuration)?;
            let n = rsa::BigUint::from_bytes_be(&modulus);
            if modulus.first() == Some(&0) || n.bits() < 2048 {
                return Err(AdmissionError::Configuration);
            }
            rsa::RsaPublicKey::new_with_max_size(n, 65_537u32.into(), 8192)
                .map_err(|_| AdmissionError::Configuration)?;
            let key = DecodingKey::from_rsa_raw_components(&modulus, &[1, 0, 1]);
            keys.insert(jwk.kid, key);
        }
        Ok(keys)
    }

    pub(crate) fn install_keys(&self, keys: KeySnapshot) -> Result<(), AdmissionError> {
        self.keys.install(keys)
    }

    /// Authenticate an unspent admission without reserving or consuming it.
    ///
    /// Suitable for early ban checks. This does not authorize native completion:
    /// callers must still call `consume`, which rechecks all claims and replay
    /// state atomically. Concurrent previews may succeed for the same token.
    ///
    /// # Errors
    /// Rejects invalid, expired, replayed tokens, stale keys, and exhausted bounds.
    pub fn verify(&self, token: &str) -> Result<GameAdmissionClaims, AdmissionError> {
        self.validate_at(token, Self::now()?, false)
    }

    /// Authenticate and atomically consume one admission JWT.
    ///
    /// Only the returned claims may supply native identity fields. Call this
    /// before native completion, including restored-player reconnect paths.
    ///
    /// # Errors
    /// Rejects invalid, expired, replayed tokens, stale keys, and exhausted bounds.
    pub fn consume(&self, token: &str) -> Result<GameAdmissionClaims, AdmissionError> {
        self.consume_at(token, Self::now()?)
    }

    fn now() -> Result<i64, AdmissionError> {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| AdmissionError::Rejected)?
            .as_secs();
        i64::try_from(now).map_err(|_| AdmissionError::Rejected)
    }

    fn consume_at(&self, token: &str, now: i64) -> Result<GameAdmissionClaims, AdmissionError> {
        self.validate_at(token, now, true)
    }

    fn validate_at(
        &self,
        token: &str,
        now: i64,
        consume: bool,
    ) -> Result<GameAdmissionClaims, AdmissionError> {
        if token.len() > MAX_TOKEN_BYTES {
            return Err(AdmissionError::Rejected);
        }
        let (message, _) = token.rsplit_once('.').ok_or(AdmissionError::Rejected)?;
        let (encoded, _) = message.rsplit_once('.').ok_or(AdmissionError::Rejected)?;
        let bytes = base64::engine::general_purpose::URL_SAFE_NO_PAD
            .decode(encoded)
            .map_err(|_| AdmissionError::Rejected)?;
        // A serde struct alone would also accept a positional array.
        if !bytes.trim_ascii_start().starts_with(b"{") {
            return Err(AdmissionError::Rejected);
        }
        let header: AdmissionHeader =
            serde_json::from_slice(&bytes).map_err(|_| AdmissionError::Rejected)?;
        if header.typ != "unchained-game-join+jwt"
            || header.kid.is_empty()
            || header.kid.len() > 128
        {
            return Err(AdmissionError::Rejected);
        }
        let snapshot = self
            .keys
            .snapshot
            .lock()
            .map_err(|_| AdmissionError::KeysUnavailable)?;
        if snapshot
            .refreshed
            .is_none_or(|at| at.elapsed().as_secs() >= MAX_KEY_AGE)
        {
            return Err(AdmissionError::KeysUnavailable);
        }
        let key = snapshot
            .keys
            .get(&header.kid)
            .ok_or(AdmissionError::KeysUnavailable)?;
        let claims = decode::<GameAdmissionClaims>(token, key, &self.validation)
            .map_err(|err| {
                use jsonwebtoken::errors::ErrorKind;
                match err.kind() {
                    ErrorKind::InvalidSignature => AdmissionError::InvalidSignature,
                    ErrorKind::InvalidAudience => AdmissionError::AudienceMismatch,
                    ErrorKind::ExpiredSignature => AdmissionError::Expired,
                    _ => AdmissionError::Rejected,
                }
            })?
            .claims;
        // jsonwebtoken accepts exp == now; admissions expire at that second.
        if claims.exp <= now {
            return Err(AdmissionError::Expired);
        }
        let playfab = !claims.sub.is_empty()
            && claims.sub.len() <= 64
            && claims
                .sub
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'A'..=b'F').contains(&b));
        if claims.version != 2
            || !playfab
            || claims.nbf != claims.iat
            || !(1..=60).contains(&claims.exp.saturating_sub(claims.iat))
            || !canonical_uuid(&claims.jti)
        {
            return Err(AdmissionError::Rejected);
        }
        let mut state = self
            .state
            .lock()
            .map_err(|_| AdmissionError::KeysUnavailable)?;
        state.consumed.retain(|_, expires| *expires > now);
        if state.consumed.contains_key(&claims.jti) {
            return Err(AdmissionError::Replay);
        }
        if state.consumed.len() >= MAX_REPLAYS {
            return Err(AdmissionError::Capacity);
        }
        if consume {
            state.consumed.insert(claims.jti.clone(), claims.exp);
        }
        drop(state);
        drop(snapshot);
        Ok(claims)
    }
}

#[cfg(test)]
#[path = "tests/admission.rs"]
mod tests;
