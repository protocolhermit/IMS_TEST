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

"""Protocol compilers and mock generators."""
from .sipp import compile_sipp_scenarios, generate_sipp_csv
from .py_diameter import AsyncDiameterServer, DiameterMessage, DiameterAVP, MAX_DIAMETER_MSG_SIZE
from .seagull import compile_seagull_scenario
from .http2_mock import AsyncHTTP2MockServer

__all__ = [
    "compile_sipp_scenarios",
    "generate_sipp_csv",
    "AsyncDiameterServer",
    "DiameterMessage",
    "DiameterAVP",
    "MAX_DIAMETER_MSG_SIZE",
    "compile_seagull_scenario",
    "AsyncHTTP2MockServer",
]
