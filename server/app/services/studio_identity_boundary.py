# ============================================================================
# ROBLOXAI | STEP 18.5E1 STUDIO IDENTITY TRUST BOUNDARY
# File: server/app/services/studio_identity_boundary.py
# Version: 0.1.0
# Purpose: Explicitly classify plugin-reported Roblox identities as claims,
#          not an independent authorization to modify a production place.
# Security: NON-EXECUTING; no production writer, model tool or token minted.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from typing import Final


class StudioIdentityBoundaryError(ValueError):
    """Invalid identity claim; claims never grant production permissions."""


@dataclass(frozen=True)
class StudioIdentityClaim:
    """An untrusted self-report from a locally paired Studio plugin.

    Two plugins using localhost sessions may corroborate a response, but do
    not provide independent platform attestation. Place IDs can also be zero
    for unpublished places: do not reinterpret zero as the intended project.
    """
    universe_id: int
    place_id: int
    session_label: str
    origin: str = "plugin_reported"

    def __post_init__(self) -> None:
        if (type(self.universe_id) is not int or not 0 <= self.universe_id < 2**63
                or type(self.place_id) is not int or not 0 <= self.place_id < 2**63):
            raise StudioIdentityBoundaryError("invalid_place_or_universe_id")
        if type(self.session_label) is not str or not 1 <= len(self.session_label) <= 128:
            raise StudioIdentityBoundaryError("invalid_session_label")
        if self.origin != "plugin_reported" or type(self.origin) is not str:
            raise StudioIdentityBoundaryError("claim_cannot_override_untrusted_provenance")

    @property
    def independently_attested(self) -> bool:
        return False

    @property
    def grants_write_access(self) -> bool:
        return False


@dataclass(frozen=True)
class ProductionBoundaryDecision:
    """Inert, fail-closed decision record; NEVER a studio execution capability."""
    status: str
    reason: str
    claimed_place_id: int | None
    claims_match: bool
    independently_attested: bool = False
    production_writes_enabled: bool = False

    @property
    def grants_execution(self) -> bool:
        return False


def assess_production_identity(*, expected_universe_id: int,
                               expected_place_id: int,
                               claims: tuple[StudioIdentityClaim, ...]) -> ProductionBoundaryDecision:
    """Make missing platform attestation visible; NEVER enable general writes.

    This method is intentionally fail-closed even if all supplied plugin
    claims agree. A future independently verifiable, Studio-owned binding
    protocol requires a separately reviewed implementation and tests.
    """
    if (type(expected_universe_id) is not int or not 1 <= expected_universe_id < 2**63
            or type(expected_place_id) is not int or not 1 <= expected_place_id < 2**63):
        raise StudioIdentityBoundaryError("concrete_published_place_required")
    if type(claims) is not tuple or len(claims) > 2 or any(
        type(c) is not StudioIdentityClaim for c in claims
    ):
        raise StudioIdentityBoundaryError("up_to_two_exact_plugin_claims_required")
    matching = bool(claims) and all(c.universe_id == expected_universe_id
                                    and c.place_id == expected_place_id for c in claims)
    if not claims:
        reason = "no_studio_identity_observation"
    elif not matching:
        reason = "studio_identity_claim_mismatch"
    else:
        reason = "no_independent_studio_platform_attestation"
    return ProductionBoundaryDecision(
        status="blocked", reason=reason,
        claimed_place_id=claims[0].place_id if claims else None,
        claims_match=matching,
    )
