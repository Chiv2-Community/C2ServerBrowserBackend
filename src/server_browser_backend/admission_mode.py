"""Internal admission modes shared by CLI and worker composition."""

from enum import Enum


class AdmissionMode(Enum):
    VERIFIED = "verified"
    SELF_CLAIMED = "self_claimed"
    DISABLED = "disabled"

    @classmethod
    def from_flags(cls, *, no_playfab_validation: bool, no_playfab_verify: bool) -> "AdmissionMode":
        if no_playfab_validation and no_playfab_verify:
            raise ValueError("Conflicting admission modes")
        if no_playfab_validation:
            return cls.DISABLED
        return cls.SELF_CLAIMED if no_playfab_verify else cls.VERIFIED
