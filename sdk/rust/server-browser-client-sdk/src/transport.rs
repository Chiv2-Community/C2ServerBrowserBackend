//! Bounded default transport and a typed injection boundary for lifecycle tests.
use server_browser_client::apis::{api_v1_api as api, configuration::Configuration, Error};
use server_browser_models::{
    RegistrationResponse, ServerRegistrationRequest, UpdateRegisteredServer, UpdateResponse,
};
use std::{future::Future, net::IpAddr, time::Duration};

/// Credential-safe failure reported by a registration transport.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RequestFailure {
    /// HTTP rejection with its status code only.
    Http(u16),
    /// HTTP 429 with a valid server retry delay.
    RateLimited {
        /// Minimum wait before retrying.
        retry_after: Duration,
    },
    /// Connection, timeout, or I/O failure.
    Transport,
    /// A response could not be decoded.
    InvalidResponse,
}

/// Injected protocol operations; implementations must keep credentials out of errors.
pub trait RegistrationTransport: Sync {
    /// Submit one non-idempotent registration attempt.
    ///
    /// # Errors
    /// Returns a transport, HTTP, or decoding failure without credential details.
    fn register(
        &self,
        request: ServerRegistrationRequest,
    ) -> impl Future<Output = Result<RegistrationResponse, RequestFailure>> + Send;
    /// Publish metadata for a known identity.
    ///
    /// # Errors
    /// Returns a transport, HTTP, or decoding failure without credential details.
    fn update(
        &self,
        id: &str,
        key: &str,
        update: UpdateRegisteredServer,
    ) -> impl Future<Output = Result<UpdateResponse, RequestFailure>> + Send;
    /// Renew the lease of a known identity.
    ///
    /// # Errors
    /// Returns a transport, HTTP, or decoding failure without credential details.
    fn heartbeat(
        &self,
        id: &str,
        key: &str,
    ) -> impl Future<Output = Result<UpdateResponse, RequestFailure>> + Send;
    /// Delete a known identity once.
    ///
    /// # Errors
    /// Returns a transport, HTTP, or decoding failure without credential details.
    fn delete(
        &self,
        id: &str,
        key: &str,
    ) -> impl Future<Output = Result<(), RequestFailure>> + Send;
}

/// Bounded async HTTP transport with redacted diagnostic output.
#[derive(Clone)]
pub struct HttpTransport {
    configuration: Configuration,
    unlisted: bool,
}

impl std::fmt::Debug for HttpTransport {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("HttpTransport([REDACTED])")
    }
}

impl HttpTransport {
    /// Build a bounded client with redirects disabled.
    ///
    /// # Errors
    /// Returns the HTTP client initialization error.
    pub fn new(base_url: &str, source_ip: Option<IpAddr>) -> Result<Self, reqwest::Error> {
        let mut builder = reqwest::Client::builder()
            .timeout(Duration::from_secs(10))
            .connect_timeout(Duration::from_secs(5))
            .redirect(reqwest::redirect::Policy::none());
        if let Some(ip) = source_ip {
            builder = builder.local_address(ip);
        }
        Ok(Self::from_configuration(Configuration {
            base_path: base_url.trim_end_matches('/').into(),
            ..Configuration::with_client(builder.build()?)
        }))
    }

    /// Callers supplying a transport own its timeout, redirect and proxy policy.
    #[must_use]
    pub const fn from_configuration(configuration: Configuration) -> Self {
        Self {
            configuration,
            unlisted: false,
        }
    }

    /// Register an admission audience without publishing a browser listing.
    #[must_use]
    pub const fn unlisted(mut self) -> Self {
        self.unlisted = true;
        self
    }

    /// Borrow the generated client's configuration for other protocol operations.
    #[must_use]
    pub const fn configuration(&self) -> &Configuration {
        &self.configuration
    }
}

fn safe_failure<E, H>(error: Error<E, H>) -> RequestFailure {
    failure_with_retry_after(error, |_| None)
}

fn failure_with_retry_after<E, H>(
    error: Error<E, H>,
    retry_after: impl FnOnce(&H) -> Option<i64>,
) -> RequestFailure {
    match error {
        Error::ResponseError(response) if response.status.as_u16() == 429 => {
            retry_after(&response.headers)
                .and_then(|seconds| u64::try_from(seconds).ok())
                .map_or(RequestFailure::Http(429), |seconds| {
                    RequestFailure::RateLimited {
                        retry_after: Duration::from_secs(seconds),
                    }
                })
        }
        Error::ResponseError(response) => RequestFailure::Http(response.status.as_u16()),
        Error::Serde(_) => RequestFailure::InvalidResponse,
        Error::Reqwest(_) => RequestFailure::Transport,
    }
}

impl RegistrationTransport for HttpTransport {
    async fn register(
        &self,
        request: ServerRegistrationRequest,
    ) -> Result<RegistrationResponse, RequestFailure> {
        if self.unlisted {
            return api::register_unlisted(&self.configuration, request)
                .await
                .map(|response| response.body)
                .map_err(|error| failure_with_retry_after(error, |headers| headers.retry_after));
        }
        api::register(&self.configuration, request)
            .await
            .map(|response| response.body)
            .map_err(|error| failure_with_retry_after(error, |headers| headers.retry_after))
    }

    async fn update(
        &self,
        id: &str,
        key: &str,
        update: UpdateRegisteredServer,
    ) -> Result<UpdateResponse, RequestFailure> {
        api::update(&self.configuration, key, id, update)
            .await
            .map(|response| response.body)
            .map_err(safe_failure)
    }

    async fn heartbeat(&self, id: &str, key: &str) -> Result<UpdateResponse, RequestFailure> {
        api::heartbeat(&self.configuration, key, id)
            .await
            .map(|response| response.body)
            .map_err(|error| failure_with_retry_after(error, |headers| headers.retry_after))
    }

    async fn delete(&self, id: &str, key: &str) -> Result<(), RequestFailure> {
        api::delete_server(&self.configuration, key, id)
            .await
            .map(|_| ())
            .map_err(safe_failure)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use server_browser_client::apis::ResponseContent;
    use server_browser_models::response_headers::RegisterHeaders;

    #[test]
    fn only_valid_retry_after_on_429_becomes_a_retry_delay() {
        for (status, values, delay) in [
            (429, vec!["15"], Some(15)),
            (429, vec!["0"], Some(0)),
            (429, vec![], None),
            (429, vec!["-1"], None),
            (429, vec!["invalid"], None),
            (429, vec!["1", "2"], None),
            (503, vec!["15"], None),
        ] {
            let error = Error::ResponseError(Box::new(ResponseContent {
                status: reqwest::StatusCode::from_u16(status).unwrap(),
                content: String::new(),
                entity: None::<()>,
                headers: RegisterHeaders::from_headers(status, |name| {
                    if name == "retry-after" {
                        values.clone()
                    } else {
                        vec![]
                    }
                }),
                raw_headers: reqwest::header::HeaderMap::new(),
            }));
            assert_eq!(
                failure_with_retry_after(error, |headers| headers.retry_after),
                delay.map_or(RequestFailure::Http(status), |seconds| {
                    RequestFailure::RateLimited {
                        retry_after: Duration::from_secs(seconds),
                    }
                }),
            );
        }
    }
}
