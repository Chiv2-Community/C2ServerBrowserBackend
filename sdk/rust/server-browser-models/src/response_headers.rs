//! Generated HTTP metadata; not JSON body models.
fn decode<T: serde::de::DeserializeOwned>(
    raw: &[String],
    string: bool,
    default: Option<&str>,
) -> Option<T> {
    let parsed = if raw.len() == 1 {
        if string {
            serde_json::from_value(serde_json::Value::String(raw[0].clone())).ok()
        } else {
            serde_json::from_str(&raw[0]).ok()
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
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub cache_control: Option<JwksHeadersCacheControl>,
}
impl JwksHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            cache_control: if status == 200 {
                decode(&values("cache-control"), true, None)
            } else {
                None
            },
        }
    }
}
#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]
pub enum IssueGameAdmissionHeadersCacheControl {
    #[serde(rename = "no-store")]
    Value0,
}
#[derive(Debug, Clone)]
pub struct IssueGameAdmissionHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub cache_control: Option<IssueGameAdmissionHeadersCacheControl>,
}
impl IssueGameAdmissionHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            cache_control: if status == 200 {
                decode(&values("cache-control"), true, None)
            } else {
                None
            },
        }
    }
}
#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]
pub enum BeginGameJoinChallengeHeadersCacheControl {
    #[serde(rename = "no-store")]
    Value0,
}
#[derive(Debug, Clone)]
pub struct BeginGameJoinChallengeHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub cache_control: Option<BeginGameJoinChallengeHeadersCacheControl>,
}
impl BeginGameJoinChallengeHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            cache_control: if status == 200 {
                decode(&values("cache-control"), true, None)
            } else {
                None
            },
        }
    }
}
#[derive(Debug, Clone)]
pub struct SendSwaggerHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl SendSwaggerHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct GetServersHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl GetServersHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct RegisterHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl RegisterHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct UpdateHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl UpdateHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct DeleteServerHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl DeleteServerHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct HeartbeatHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl HeartbeatHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct CheckBannedHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl CheckBannedHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct GetBanListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl GetBanListHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct AddToBanListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl AddToBanListHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct RemoveFromBanListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl RemoveFromBanListHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct GetVerifiedListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl GetVerifiedListHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct AddToVerifiedListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl AddToVerifiedListHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct RemoveFromVerifiedListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl RemoveFromVerifiedListHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct TbioGetServersHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl TbioGetServersHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct GetMotdHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl GetMotdHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
#[derive(Debug, Clone)]
pub struct PlayfabClientMatchmakeHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
}
impl PlayfabClientMatchmakeHeaders {
    pub fn from_headers<F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<String>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
        }
    }
}
