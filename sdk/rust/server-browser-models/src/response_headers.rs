//! Generated HTTP metadata; not JSON body models.
fn decode<T: serde::de::DeserializeOwned>(
    raw: &[&str],
    kind: &str,
    default: Option<&str>,
) -> Option<T> {
    let parsed = if let &[text] = raw {
        match kind {
            "string"
                if text.starts_with(' ')
                    || text.ends_with(' ')
                    || !text.bytes().all(|b| (0x20..=0x7e).contains(&b)) =>
            {
                None
            }
            "string" => T::deserialize(
                serde::de::value::StrDeserializer::<serde::de::value::Error>::new(text),
            )
            .ok(),
            // serde_json classifies -0 as floating point. Normalize only the
            // integer token, allowing the same surrounding whitespace as JSON.
            "integer" if text.trim_matches([' ', '\t', '\r', '\n']) == "-0" => {
                serde_json::from_str("0").ok()
            }
            _ => serde_json::from_str(text).ok(),
        }
    } else {
        None
    };
    parsed.or_else(|| default.and_then(|value| serde_json::from_str(value).ok()))
}

#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]
pub enum JwksHeadersCacheControl {
    #[serde(rename = "no-store")]
    Value0,
}

#[derive(Debug, Clone)]
pub struct JwksHeaders {
    pub cache_control: Option<JwksHeadersCacheControl>,
}
impl JwksHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            cache_control: if status == 200 {
                decode(&values("cache-control"), "string", None)
            } else {
                None
            },
        }
    }
}

#[derive(Debug, Clone)]
pub struct LoginHeaders {}
impl LoginHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct SendSwaggerHeaders {}
impl SendSwaggerHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct GetServersHeaders {}
impl GetServersHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct RegisterHeaders {}
impl RegisterHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct UpdateHeaders {}
impl UpdateHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct DeleteServerHeaders {}
impl DeleteServerHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct HeartbeatHeaders {}
impl HeartbeatHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct CheckBannedHeaders {}
impl CheckBannedHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct GetBanListHeaders {}
impl GetBanListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct AddToBanListHeaders {}
impl AddToBanListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct RemoveFromBanListHeaders {}
impl RemoveFromBanListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct GetVerifiedListHeaders {}
impl GetVerifiedListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct AddToVerifiedListHeaders {}
impl AddToVerifiedListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct RemoveFromVerifiedListHeaders {}
impl RemoveFromVerifiedListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct TbioGetServersHeaders {}
impl TbioGetServersHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct GetMotdHeaders {}
impl GetMotdHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct PlayfabClientMatchmakeHeaders {}
impl PlayfabClientMatchmakeHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}

#[derive(Debug, Clone)]
pub struct FrameworkResponseHeaders {}
impl FrameworkResponseHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {}
    }
}
