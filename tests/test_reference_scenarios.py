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

from pathlib import Path
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.dsl.validator import validate_testcase


def test_validate_all_packaged_reference_scenarios():
    scenarios_dir = Path(__file__).parent.parent / "scenarios"
    yaml_files = list(scenarios_dir.glob("**/*.yaml"))
    assert len(yaml_files) >= 2

    for yf in yaml_files:
        tc = load_yaml_scenario(yf)
        errors = validate_testcase(tc)
        assert len(errors) == 0, f"Errors in {yf}: {errors}"
