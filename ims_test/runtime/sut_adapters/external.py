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

"""External SUT Adapter."""
from .base import BaseSUTAdapter
from ims_test.network.probe import probe_socket


class ExternalAdapter(BaseSUTAdapter):
    def __init__(self, host: str, sip_port: int):
        self.host = host
        self.sip_port = sip_port

    async def start(self):
        pass

    async def stop(self):
        pass

    async def is_healthy(self) -> bool:
        return await probe_socket(self.host, self.sip_port)
