# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Protocol Hermit <protocolhermit@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Pydantic v2 data models defining the IMS Test Automation DSL."""
from enum import Enum
import re
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _validate_safe_identifier(value: str, label: str) -> str:
    if not _SAFE_ID_RE.match(value):
        raise ValueError(
            f"{label} {value!r} must match {_SAFE_ID_RE.pattern!r} (no path separators or traversal)"
        )
    return value


class TestScope(str, Enum):
    __test__ = False
    UNIT = "UNIT"
    SUBSYSTEM = "SUBSYSTEM"
    E2E_CORE = "E2E_CORE"


class SUTType(str, Enum):
    SINGLE_COMPONENT = "SINGLE_COMPONENT"
    COMPOSITE_NODES = "COMPOSITE_NODES"


class ActorType(str, Enum):
    SIP_CLIENT = "SIP_CLIENT"
    SIP_PROXY = "SIP_PROXY"
    DIAMETER_SERVER = "DIAMETER_SERVER"
    HTTP2_SBA_SERVER = "HTTP2_SBA_SERVER"


class ProtocolType(str, Enum):
    SIP = "SIP"
    DIAMETER = "DIAMETER"
    HTTP2 = "HTTP2"
    RTP = "RTP"


class ActionType(str, Enum):
    SEND_REQUEST = "send request"
    RECEIVE_REQUEST = "receive request"
    SEND_RESPONSE = "send response"
    RECEIVE_RESPONSE = "receive response"
    STREAM_AUDIO = "stream audio"
    WAIT_CONDITION = "wait condition"


class HeaderAssertion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    header: str = Field(..., min_length=1)
    matches: Optional[str] = None
    not_matches: Optional[str] = None  # fails if the regex matches
    equals: Optional[str] = None
    exists: Optional[bool] = None

    @model_validator(mode="after")
    def _require_matcher(self) -> "HeaderAssertion":
        if (
            self.matches is None
            and self.not_matches is None
            and self.equals is None
            and self.exists is None
        ):
            raise ValueError("HeaderAssertion must specify at least one of matches, not_matches, equals, or exists")
        return self


class AVPAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    avp: str = Field(..., min_length=1)
    expected: Optional[Union[str, int]] = None
    matches: Optional[str] = None


class ScenarioStep(BaseModel):
    step: int
    actor: str
    action: ActionType
    protocol: ProtocolType
    type: str
    destination: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    avps: Optional[Dict[str, Any]] = None
    body: Optional[Dict[str, Any]] = None
    assertions: Optional[List[Union[HeaderAssertion, AVPAssignment]]] = None
    timeout_ms: Optional[int] = 5000


class SUTComponent(BaseModel):
    name: str
    role: Optional[str] = None
    ip: str
    port: int
    diameter_port: Optional[int] = None
    http_port: Optional[int] = None


class SUTConfig(BaseModel):
    type: SUTType
    component: Optional[str] = None
    host: Optional[str] = None
    sip_port: Optional[int] = None
    diameter_port: Optional[int] = None
    components: Optional[List[SUTComponent]] = None
    # Extra environment for the module sandbox's start_fs.sh (e.g. mod_mmtel's
    # MM_CFG_OVERRIDE_SQL), applied on top of the caller's environment.
    env: Dict[str, str] = Field(default_factory=dict)
    # Throwaway redis-server on this port for the run, started before the
    # sandbox (e.g. mod_mmtel's registration/reachability store, 6390).
    redis_port: Optional[int] = None
    # FreeSWITCH API commands (fs_cli -x) run once the sandbox is up, before
    # any scenario step; a "-ERR" reply fails the run.
    setup_api: List[str] = Field(default_factory=list)


class EmulatedNode(BaseModel):
    name: str
    type: ActorType
    interface: Optional[str] = None
    ip: str
    port: int
    identity: Optional[str] = None

    @field_validator("name")
    @classmethod
    def _validate_name(cls, v: str) -> str:
        return _validate_safe_identifier(v, "EmulatedNode.name")


class TopologyConfig(BaseModel):
    emulated_nodes: List[EmulatedNode]


class VerificationCheck(BaseModel):
    check: str
    expected_status: Optional[str] = None
    threshold_percent: Optional[float] = None
    threshold_ms: Optional[float] = None
    min_score: Optional[float] = None
    pattern: Optional[str] = None  # log_contains: regex searched in this run's SUT log


class TestCase(BaseModel):
    __test__ = False
    id: str
    title: str
    scope: TestScope
    standard_ref: Optional[str] = None
    timeout_seconds: int = 30
    sut: SUTConfig
    topology: TopologyConfig
    scenario: List[ScenarioStep]
    verifications: List[VerificationCheck] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, v: str) -> str:
        return _validate_safe_identifier(v, "TestCase.id")
