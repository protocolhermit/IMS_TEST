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

"""Process synchronization barrier."""
import asyncio


class SyncBarrier:
    def __init__(self, expected_count: int):
        self.expected_count = expected_count
        self._event = asyncio.Event()
        self._current_count = 0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            self._current_count += 1
            if self._current_count >= self.expected_count:
                self._event.set()
        await self._event.wait()
