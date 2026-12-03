//! Account-control proofs. Player sessions go only to the fixed `PlayFab` host.
use crate::{
    models::{GameAdmissionRequest, GameJoinChallengeRequest},
    HttpTransport,
};
use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine};
use serde_json::{json, Value};
use server_browser_client::apis::api_v1_api;
use sha2::{Digest, Sha256};
use std::{net::SocketAddr, time::Duration};

const PROOF_KEY: &str = "UnchainedJoin_v1";
const MAX_TICKET_BYTES: usize = 16 * 1024;

/// Reject ambiguous or credential-bearing issuers; HTTP is loopback-only.
#[must_use]
pub fn trusted_backend(browser: &str) -> Option<String> {
    trusted_backend_url(browser).map(|url| url.as_str().trim_end_matches('/').to_owned())
}

pub(crate) fn trusted_backend_url(browser: &str) -> Option<reqwest::Url> {
    let url = reqwest::Url::parse(browser).ok()?;
    if !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
    {
        return None;
    }
    let loopback = url
        .host_str()?
        .trim_matches(['[', ']'])
        .parse::<std::net::IpAddr>()
        .ok()
        .is_some_and(|ip| ip.is_loopback());
    (url.scheme() == "https" || (url.scheme() == "http" && loopback)).then_some(url)
}

/// Structural check only; this does not authenticate a JWT.
#[must_use]
pub fn admission_ticket(value: &str) -> bool {
    if value.len() > MAX_TICKET_BYTES || value.starts_with("ucj1.") {
        return false;
    }
    let mut parts = value.split('.');
    (0..3).all(|_| {
        parts.next().is_some_and(|part| {
            !part.is_empty()
                && part
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b"_-".contains(&b))
        })
    }) && parts.next().is_none()
}

fn proof_value(
    audience: &str,
    server: &str,
    playfab: &str,
    challenge: &str,
    commitment: &str,
) -> Option<String> {
    if trusted_backend(audience).as_deref() != Some(audience)
        || server.is_empty()
        || server.len() > 128
        || !server
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_-".contains(&b))
        || challenge.len() != 43
        || !challenge
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_-".contains(&b))
        || playfab.is_empty()
        || playfab.len() > 64
        || !playfab.bytes().all(|b| b.is_ascii_hexdigit())
        || commitment.len() != 64
        || !commitment
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return None;
    }
    let id = playfab.to_ascii_uppercase();
    let material = [
        "unchained-playfab-proof-v1",
        audience,
        server,
        &id,
        challenge,
        commitment,
    ]
    .join("\0");
    Some(format!(
        "uc-proof-v1:{:x}",
        Sha256::digest(material.as_bytes())
    ))
}

struct PlayFab<'a> {
    client: reqwest::Client,
    session: &'a str,
    endpoint: &'a str,
}

impl PlayFab<'_> {
    async fn check_account(&self, claimed: &str) -> Option<()> {
        let account = self.call("GetAccountInfo", json!({})).await?;
        let id = account.pointer("/data/AccountInfo/PlayFabId")?.as_str()?;
        if !id.eq_ignore_ascii_case(claimed) {
            return None;
        }
        let existing = self.data().await?;
        if let Some(record) = existing.get(PROOF_KEY) {
            let value = record.get("Value")?.as_str()?;
            if !value
                .strip_prefix("uc-proof-v1:")
                .is_some_and(|hash| hash.len() == 64 && hash.bytes().all(|b| b.is_ascii_hexdigit()))
            {
                return None;
            }
        }
        Some(())
    }

    async fn call(&self, operation: &str, body: Value) -> Option<Value> {
        let mut response = self
            .client
            .post(format!("{}/{operation}", self.endpoint))
            .header("X-Authorization", self.session)
            .json(&body)
            .send()
            .await
            .ok()?;
        if response.status() != reqwest::StatusCode::OK {
            return None;
        }
        let mut bytes = Vec::new();
        while let Some(chunk) = response.chunk().await.ok()? {
            if chunk.len() > 65536 - bytes.len() {
                return None;
            }
            bytes.extend_from_slice(&chunk);
        }
        let body: Value = serde_json::from_slice(&bytes).ok()?;
        (body.get("code").and_then(Value::as_u64) == Some(200)).then_some(body)
    }

    async fn data(&self) -> Option<Value> {
        self.call("GetUserData", json!({"Keys":[PROOF_KEY]}))
            .await?
            .pointer("/data/Data")
            .filter(|data| data.is_object())
            .cloned()
    }
}

/// Proof outcome with credential-redacted diagnostics.
pub struct AdmissionAttempt {
    /// Short-lived bearer admission, when issuance succeeded.
    pub ticket: Option<String>,
    /// Whether the reserved public commitment was confirmed absent afterwards.
    pub cleanup_verified: bool,
}

impl std::fmt::Debug for AdmissionAttempt {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("AdmissionAttempt")
            .field("issued", &self.ticket.is_some())
            .field("cleanup_verified", &self.cleanup_verified)
            .finish()
    }
}

/// Obtain admission using this player's own session without sending it to a backend.
///
/// Returns `None` on setup, account, or challenge failure. Once publication starts,
/// cleanup is attempted even on ambiguous publication or failed issuance. Do not
/// cancel this future after publication; let its bounded requests finish.
pub async fn issue_admission(
    backend: &str,
    target: SocketAddr,
    claimed: &str,
    session: &str,
) -> Option<AdmissionAttempt> {
    issue_with_session(backend, target, claimed, || async {
        Some(session.to_owned())
    })
    .await
}

/// Negotiate proof policy per challenge. Request the local credential only for verified admissions.
pub async fn issue_with_session<F, Fut>(
    backend: &str,
    target: SocketAddr,
    claimed: &str,
    session: F,
) -> Option<AdmissionAttempt>
where
    F: FnOnce() -> Fut,
    Fut: std::future::Future<Output = Option<String>>,
{
    issue_with(
        backend,
        target,
        claimed,
        session,
        "https://EBF8D.playfabapi.com/Client",
    )
    .await
}

async fn issue_with<F, Fut>(
    backend: &str,
    target: SocketAddr,
    claimed: &str,
    session: F,
    endpoint: &str,
) -> Option<AdmissionAttempt>
where
    F: FnOnce() -> Fut,
    Fut: std::future::Future<Output = Option<String>>,
{
    if trusted_backend(backend).as_deref() != Some(backend)
        || target.port() == 0
        || claimed.is_empty()
        || claimed.len() > 64
        || !claimed.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return None;
    }
    let id = claimed.to_ascii_uppercase();
    let secret = URL_SAFE_NO_PAD.encode(rand::random::<[u8; 32]>());
    let commitment = format!("{:x}", Sha256::digest(secret.as_bytes()));
    let transport = HttpTransport::new(backend, None).ok()?;
    let response = api_v1_api::begin_game_join_challenge(
        transport.configuration(),
        GameJoinChallengeRequest::new(
            id.clone(),
            commitment.clone(),
            backend.to_owned(),
            target.ip().to_string(),
            i32::from(target.port()),
        ),
    )
    .await
    .ok()?;
    let challenge = response.body;
    let proof = proof_value(
        backend,
        &challenge.server_id,
        &id,
        &challenge.challenge_id,
        &commitment,
    )?;
    let issue = async {
        tokio::time::timeout(
            Duration::from_secs(7),
            api_v1_api::issue_game_admission(
                transport.configuration(),
                GameAdmissionRequest::new(challenge.challenge_id, secret),
            ),
        )
        .await
        .ok()?
        .ok()
        .map(|response| response.body)
        .filter(|ticket| {
            ticket.server_id == challenge.server_id && admission_ticket(&ticket.ticket)
        })
        .map(|ticket| ticket.ticket)
    };
    if response.headers.play_fab_validation
        == Some(server_browser_models::PlayFabValidation::Disabled)
    {
        return Some(AdmissionAttempt {
            ticket: issue.await,
            cleanup_verified: true,
        });
    }
    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(5))
        .connect_timeout(Duration::from_secs(3))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .build()
        .ok()?;
    let credential = session().await?;
    let playfab = PlayFab {
        client,
        session: &credential,
        endpoint,
    };
    playfab.check_account(claimed).await?;
    let published = playfab
        .call(
            "UpdateUserData",
            json!({"Data":{(PROOF_KEY):proof},"Permission":"Public"}),
        )
        .await
        .is_some();
    let ticket = if published { issue.await } else { None };
    let own_value = playfab.data().await.and_then(|data| {
        data.get(PROOF_KEY)?
            .get("Value")?
            .as_str()
            .map(str::to_owned)
    });
    if own_value.as_deref() == Some(proof.as_str()) {
        playfab
            .call("UpdateUserData", json!({"KeysToRemove":[PROOF_KEY]}))
            .await;
    }
    let cleanup_verified = playfab
        .data()
        .await
        .is_some_and(|data| data.get(PROOF_KEY).is_none());
    Some(AdmissionAttempt {
        ticket,
        cleanup_verified,
    })
}

#[cfg(test)]
mod tests;
