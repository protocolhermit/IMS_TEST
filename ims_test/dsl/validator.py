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

"""Semantic and 3GPP boundary validation for TestCase DSL."""
from typing import List
from .models import TestCase, SUTType


class DSLValidationError(Exception):
    """Exception raised when a TestCase fails semantic validation."""

    def __init__(self, errors: List[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def validate_testcase(tc: TestCase, raise_on_error: bool = False) -> List[str]:
    """Validates semantic consistency of a TestCase scenario against its topology and SUT declaration.

    Args:
        tc: The TestCase instance to validate.
        raise_on_error: Whether to raise a DSLValidationError if errors are found.

    Returns:
        A list of validation error message strings.

    Raises:
        DSLValidationError: If raise_on_error is True and validation errors exist.
    """
    errors: List[str] = []

    # 1. Collect declared actor names
    declared_actors = {node.name for node in tc.topology.emulated_nodes}
    declared_actors.add("sut")
    if tc.sut.type == SUTType.SINGLE_COMPONENT and tc.sut.component:
        declared_actors.add(tc.sut.component)
        declared_actors.add(f"sut.{tc.sut.component}")
    elif tc.sut.type == SUTType.COMPOSITE_NODES and tc.sut.components:
        for c in tc.sut.components:
            declared_actors.add(c.name)
            declared_actors.add(f"sut.{c.name}")

    # 2. Check each step's actor and destination
    for step in tc.scenario:
        if step.actor not in declared_actors:
            errors.append(f"Step {step.step}: Actor '{step.actor}' is not declared in topology or SUT.")

        if step.destination:
            dest = step.destination
            if dest not in declared_actors:
                errors.append(f"Step {step.step}: Destination '{dest}' is not declared in topology or SUT.")

    # 3. Check step order
    step_nums = [s.step for s in tc.scenario]
    if step_nums != list(range(1, len(step_nums) + 1)):
        errors.append(f"Scenario steps must be sequential starting from 1. Got: {step_nums}")

    if raise_on_error and errors:
        raise DSLValidationError(errors)

    return errors
