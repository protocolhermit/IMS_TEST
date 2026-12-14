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

"""Runtime orchestration and process supervision."""
from .supervisor import ProcessSupervisor
from .barrier import SyncBarrier
from .runner import evaluate_verifications, execute_scenario_async
from .sut_adapters.base import BaseSUTAdapter
from .sut_adapters.freeswitch import FreeSwitchAdapter
from .sut_adapters.external import ExternalAdapter
from .sut_adapters.module_sandbox import (
    ModuleSandboxAdapter,
    SANDBOXES,
    DIAMETER_AS_TRIGGER_EXTENSIONS,
    UnknownSandboxError,
)

__all__ = [
    "ProcessSupervisor",
    "SyncBarrier",
    "evaluate_verifications",
    "execute_scenario_async",
    "BaseSUTAdapter",
    "FreeSwitchAdapter",
    "ExternalAdapter",
    "ModuleSandboxAdapter",
    "SANDBOXES",
    "DIAMETER_AS_TRIGGER_EXTENSIONS",
    "UnknownSandboxError",
]
