# ============================================================================
# ROBLOXAI | TRUSTED LOCAL EDITOR CONTRACT
# File: server/app/tools/local_editor_contract.py
# Purpose: Strict bounded frames and operator-selected scope for choice A.
# Security: Values describe claims/scope; JSON never creates write authority.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re
from uuid import UUID

from app.tools.studio_contract import make_request

PROTOCOL = "robloxai-trusted-local-editor-v1"
MAX_SOURCE_BYTES = 16_384
MAX_BODY_BYTES = 4096
MAX_FRAME_BYTES = 256_000
CLASSES = frozenset({"ModuleScript", "Script", "LocalScript"})
CONTEXT_FIELDS = {"host_epoch", "plugin_nonce", "read_session_id"}


class EditorError(RuntimeError):
    """Stable source/credential-free errors suitable for a local status UI."""


def identifier(value):
    try:
        if type(value) is not str or str(UUID(value)) != value or UUID(value).version != 4:
            raise ValueError()
    except (ValueError, AttributeError, TypeError):
        raise EditorError("canonical_uuid4_required") from None
    return value


def exact(value, fields):
    if type(value) is not dict or set(value) != set(fields):
        raise EditorError("exact_frame_fields_required")
    return value


def source_digest(value):
    if type(value) is not str:
        raise EditorError("source_text_required")
    try:
        raw = value.encode("utf-8")
    except UnicodeError:
        raise EditorError("source_utf8_required") from None
    if len(raw) > MAX_SOURCE_BYTES:
        raise EditorError("source_byte_limit")
    return sha256(raw).hexdigest()


def digest(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise EditorError("sha256_required")
    return value


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)
    except (ValueError, TypeError, UnicodeError):
        raise EditorError("invalid_frame") from None


def decode(raw):
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BODY_BYTES:
        raise EditorError("body_limit")

    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise EditorError("duplicate_json_key")
            result[key] = value
        return result

    def constant(_):
        raise EditorError("json_constant_rejected")

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)
        if type(value) is not dict:
            raise EditorError("object_required")
        return value
    except (UnicodeError, ValueError, RecursionError):
        raise EditorError("invalid_json") from None


def claims(value):
    exact(value, {"place_id", "universe_id", "place_name"})
    for name in ("place_id", "universe_id"):
        if type(value[name]) is not int or not 0 <= value[name] <= 2**53 - 1:
            raise EditorError("invalid_place_claim")
    name = value["place_name"]
    if type(name) is not str or not 1 <= len(name) <= 128 or any(ord(c) < 32 for c in name):
        raise EditorError("invalid_place_claim")
    return dict(value)


@dataclass(frozen=True)
class EditorScope:
    """Explicit trusted configuration, never deserialized from model output.

    An unpublished place is permitted only by an explicit scope, and is
    additionally bound to the selected peer/read-session nonce. ID zero
    is therefore not an automatic mapping to any arbitrary local place.
    """
    project_name: str
    targets: tuple[tuple[tuple[str, ...], str], ...]
    place_id: int
    universe_id: int
    place_name: str
    allow_unpublished: bool = False

    def __post_init__(self):
        if (type(self.project_name) is not str or not 1 <= len(self.project_name) <= 120
                or self.project_name != self.project_name.strip()):
            raise EditorError("explicit_project_required")
        claims(self.place_claims)
        if type(self.allow_unpublished) is not bool or (self.place_id == 0 and not self.allow_unpublished):
            raise EditorError("unpublished_scope_requires_explicit_selection")
        if type(self.targets) is not tuple or not 1 <= len(self.targets) <= 8:
            raise EditorError("one_to_eight_exact_targets_required")
        seen = set()
        for path, class_name in self.targets:
            if type(path) is not tuple or len(path) < 2 or class_name not in CLASSES:
                raise EditorError("exact_script_scope_required")
            make_request("studio.read_script", path)
            if path in seen:
                raise EditorError("duplicate_scope_target")
            seen.add(path)

    @property
    def place_claims(self):
        return {"place_id": self.place_id, "universe_id": self.universe_id, "place_name": self.place_name}

    def permits(self, project, path, class_name):
        return project == self.project_name and (tuple(path), class_name) in self.targets

    def wire(self):
        return {"project": self.project_name, "place": self.place_claims,
                "targets": [{"path": list(path), "class_name": kind} for path, kind in self.targets]}
