//! Generated HTTP metadata; not JSON body models.
fn decode<T: serde::de::DeserializeOwned>(
    raw: &[&str],
    string: bool,
    default: Option<&str>,
) -> Option<T> {
    let parsed = if raw.len() == 1 {
        if string {
            T::deserialize(
                serde::de::value::StrDeserializer::<serde::de::value::Error>::new(raw[0]),
            )
            .ok()
        } else {
            serde_json::from_str(raw[0]).ok()
        }
    } else {
        None
    };
    parsed.or_else(|| default.and_then(|value| serde_json::from_str(value).ok()))
}

#[derive(Debug, Clone)]
pub struct JwksHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
    pub cache_control: Option<crate::NoStore>,
}
impl JwksHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
            cache_control: if status == 200 {
                decode(&values("cache-control"), true, None)
            } else {
                None
            },
        }
    }
}

#[derive(Debug, Clone)]
pub struct IssueGameAdmissionHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
    pub cache_control: Option<crate::NoStore>,
}
impl IssueGameAdmissionHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
            cache_control: if status == 200 {
                decode(&values("cache-control"), true, None)
            } else {
                None
            },
        }
    }
}

#[derive(Debug, Clone)]
pub struct BeginGameJoinChallengeHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
    pub cache_control: Option<crate::NoStore>,
}
impl BeginGameJoinChallengeHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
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
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl SendSwaggerHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct GetServersHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl GetServersHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct RegisterHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl RegisterHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct UpdateHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl UpdateHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct DeleteServerHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl DeleteServerHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct HeartbeatHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl HeartbeatHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct CheckBannedHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl CheckBannedHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct GetBanListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl GetBanListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct AddToBanListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl AddToBanListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct RemoveFromBanListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl RemoveFromBanListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct GetVerifiedListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl GetVerifiedListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct AddToVerifiedListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl AddToVerifiedListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct RemoveFromVerifiedListHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl RemoveFromVerifiedListHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct TbioGetServersHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl TbioGetServersHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct GetMotdHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl GetMotdHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct PlayfabClientMatchmakeHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl PlayfabClientMatchmakeHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}

#[derive(Debug, Clone)]
pub struct FrameworkResponseHeaders {
    pub play_fab_validation: Option<crate::PlayFabValidation>,
    pub access_control_expose_headers: Option<crate::PolicyExposure>,
}
impl FrameworkResponseHeaders {
    pub fn from_headers<'a, F>(status: u16, mut values: F) -> Self
    where
        F: FnMut(&str) -> Vec<&'a str>,
    {
        let _ = (&status, &mut values);
        Self {
            play_fab_validation: decode(&values("x-playfab-validation"), true, Some("\"enabled\"")),
            access_control_expose_headers: decode(
                &values("access-control-expose-headers"),
                true,
                None,
            ),
        }
    }
}
