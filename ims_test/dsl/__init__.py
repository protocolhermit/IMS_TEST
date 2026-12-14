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

"""DSL models, validation and serialization."""
from .models import (
    TestCase,
    SUTConfig,
    SUTComponent,
    SUTType,
    TopologyConfig,
    EmulatedNode,
    ActorType,
    ScenarioStep,
    ActionType,
    ProtocolType,
    HeaderAssertion,
    AVPAssignment,
    VerificationCheck,
    TestScope,
)

from .validator import validate_testcase, DSLValidationError
from .loader import load_yaml_scenario, dump_yaml_scenario

__all__ = [
    "TestCase",
    "SUTConfig",
    "SUTComponent",
    "SUTType",
    "TopologyConfig",
    "EmulatedNode",
    "ActorType",
    "ScenarioStep",
    "ActionType",
    "ProtocolType",
    "HeaderAssertion",
    "AVPAssignment",
    "VerificationCheck",
    "TestScope",
    "validate_testcase",
    "DSLValidationError",
    "load_yaml_scenario",
    "dump_yaml_scenario",
]

