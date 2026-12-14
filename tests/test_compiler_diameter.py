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

import pytest
import asyncio
import xml.etree.ElementTree as ET
from pathlib import Path
from ims_test.dsl.loader import load_yaml_scenario
from ims_test.compiler.py_diameter import AsyncDiameterServer, DiameterMessage, DiameterAVP, COMMAND_CODES
from ims_test.compiler.seagull import compile_seagull_scenario

SAMPLE_DIAMETER_YAML = """
test_case:
  id: "TC_DIAMETER_001"
  title: "Diameter Sh Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "HSS_STUB"
        type: "DIAMETER_SERVER"
        interface: "Sh"
        ip: "127.0.0.1"
        port: 13868
  scenario:
    - step: 1
      actor: "HSS_STUB"
      action: "receive request"
      protocol: "DIAMETER"
      type: "UDR"
      assertions:
        - avp: "Data-Reference"
          expected: 0
    - step: 2
      actor: "HSS_STUB"
      action: "send response"
      protocol: "DIAMETER"
      type: "UDA"
      avps:
        Result-Code: 2001
        User-Data: "<CFU>sip:charlie@ims.example.com</CFU>"
"""

SAMPLE_CX_RO_YAML = """
test_case:
  id: "TC_DIAMETER_002"
  title: "Diameter Cx and Ro Multi-Interface"
  scope: "SUBSYSTEM"
  sut:
    type: "SINGLE_COMPONENT"
    component: "S-CSCF"
    host: "127.0.0.1"
    sip_port: 5060
  topology:
    emulated_nodes:
      - name: "HSS_STUB"
        type: "DIAMETER_SERVER"
        interface: "Cx"
        ip: "127.0.0.1"
        port: 13869
      - name: "OCS_STUB"
        type: "DIAMETER_SERVER"
        interface: "Ro"
        ip: "127.0.0.1"
        port: 13870
  scenario:
    - step: 1
      actor: "HSS_STUB"
      action: "receive request"
      protocol: "DIAMETER"
      type: "MAR"
    - step: 2
      actor: "HSS_STUB"
      action: "send response"
      protocol: "DIAMETER"
      type: "MAA"
      avps:
        Result-Code: 2001
    - step: 3
      actor: "OCS_STUB"
      action: "receive request"
      protocol: "DIAMETER"
      type: "CCR"
    - step: 4
      actor: "OCS_STUB"
      action: "send response"
      protocol: "DIAMETER"
      type: "CCA"
      avps:
        Result-Code: 2001
        CC-Request-Type: 1
        CC-Request-Number: 0
"""

@pytest.mark.asyncio
async def test_py_diameter_server_startup_and_response():
    tc = load_yaml_scenario(SAMPLE_DIAMETER_YAML)
    server = AsyncDiameterServer("127.0.0.1", 0, tc)
    await server.start()
    assert server.is_running
    port = server.server.sockets[0].getsockname()[1]

    # Verify socket is open and accepting TCP connections
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    # Send dummy Diameter header (length 20 bytes, version 1, cmd 306 = 0x000132, flags 0x80 Request)
    dummy_udr = (1).to_bytes(1, 'big') + (20).to_bytes(3, 'big') + b'\x80\x00\x01\x32' + b'\x01\x00\x00\x00' + b'\x00\x00\x00\x01' + b'\x00\x00\x00\x01'
    writer.write(dummy_udr)
    await writer.drain()
    
    # Read response
    resp_hdr = await asyncio.wait_for(reader.read(20), timeout=2.0)
    assert len(resp_hdr) >= 20
    writer.close()
    await writer.wait_closed()
    await server.stop()
    assert not server.is_running


def test_diameter_avp_and_message_serialization():
    # Test AVP creation and serialization
    avp_rc = DiameterAVP.create("Result-Code", 2001)
    serialized_rc = avp_rc.serialize()
    assert len(serialized_rc) == 12  # 8 bytes header + 4 bytes value
    assert avp_rc.get_value() == 2001

    # Test String AVP with padding
    avp_sess = DiameterAVP.create("Session-Id", "sess-12345")
    serialized_sess = avp_sess.serialize()
    # "sess-12345" is 10 bytes -> 8 header + 10 data = 18 bytes length. Padding to 4-byte boundary makes it 20 bytes.
    assert len(serialized_sess) == 20

    # Test Vendor Specific AVP (User-Data has vendor 10415)
    avp_ud = DiameterAVP.create("User-Data", "<data>test</data>")
    serialized_ud = avp_ud.serialize()
    assert bool(avp_ud.flags & 0x80)  # Vendor flag is set
    assert avp_ud.vendor_id == 10415
    # 12 bytes header (with vendor) + 17 bytes string = 29 bytes. Padded to 32 bytes.
    assert len(serialized_ud) == 32

    # Build full Diameter Message
    msg = DiameterMessage(version=1, flags=0x80, cmd_code=306, app_id=16777217, hbh=42, ete=99)
    msg.add_avp("Session-Id", "test-session-sh")
    msg.add_avp("Data-Reference", 0)
    msg.add_avp("User-Data", "<data>test</data>")
    raw = msg.serialize()

    # Parse back
    parsed = DiameterMessage.parse(raw)
    assert parsed.version == 1
    assert parsed.flags == 0x80
    assert parsed.cmd_code == 306
    assert parsed.app_id == 16777217
    assert parsed.hbh == 42
    assert parsed.ete == 99
    assert parsed.is_request is True
    assert parsed.command_name == "UDR"
    assert parsed.get_avp_value("Session-Id") == "test-session-sh"
    assert parsed.get_avp_value("Data-Reference") == 0
    assert parsed.get_avp_value("User-Data") == "<data>test</data>"


def test_diameter_message_parse_validation():
    # Test invalid short message
    with pytest.raises(ValueError, match="too short"):
        DiameterMessage.parse(b"\x01\x00\x00\x10")


@pytest.mark.asyncio
async def test_diameter_server_capabilities_exchange_and_udr():
    tc = load_yaml_scenario(SAMPLE_DIAMETER_YAML)
    server = AsyncDiameterServer("127.0.0.1", 0, tc)
    await server.start()
    port = server.server.sockets[0].getsockname()[1]

    reader, writer = await asyncio.open_connection("127.0.0.1", port)

    # 1. Send CER (cmd_code 257)
    cer = DiameterMessage(version=1, flags=0x80, cmd_code=257, app_id=0, hbh=10, ete=20)
    cer.add_avp("Origin-Host", "client.ims.example.com")
    cer.add_avp("Origin-Realm", "ims.example.com")
    writer.write(cer.serialize())
    await writer.drain()

    raw_cea = await asyncio.wait_for(reader.read(4096), timeout=2.0)
    cea = DiameterMessage.parse(raw_cea)
    assert cea.is_request is False
    assert cea.cmd_code == 257
    assert cea.command_name == "CEA"
    assert cea.hbh == 10
    assert cea.ete == 20
    assert cea.get_avp_value("Result-Code") == 2001

    # 2. Send DWR (Device-Watchdog cmd_code 280)
    dwr = DiameterMessage(version=1, flags=0x80, cmd_code=280, app_id=0, hbh=15, ete=25)
    writer.write(dwr.serialize())
    await writer.drain()

    raw_dwa = await asyncio.wait_for(reader.read(4096), timeout=2.0)
    dwa = DiameterMessage.parse(raw_dwa)
    assert dwa.cmd_code == 280
    assert dwa.command_name == "DWA"
    assert dwa.get_avp_value("Result-Code") == 2001

    # 3. Send UDR with Session-Id and Data-Reference
    udr = DiameterMessage(version=1, flags=0x80, cmd_code=306, app_id=16777217, hbh=11, ete=21)
    udr.add_avp("Session-Id", "session-udr-999")
    udr.add_avp("Data-Reference", 0)
    writer.write(udr.serialize())
    await writer.drain()

    raw_uda = await asyncio.wait_for(reader.read(4096), timeout=2.0)
    uda = DiameterMessage.parse(raw_uda)
    assert uda.is_request is False
    assert uda.cmd_code == 306
    assert uda.command_name == "UDA"
    assert uda.hbh == 11
    assert uda.ete == 21
    assert uda.get_avp_value("Session-Id") == "session-udr-999"
    assert uda.get_avp_value("Result-Code") == 2001
    assert uda.get_avp_value("User-Data") == "<CFU>sip:charlie@ims.example.com</CFU>"

    assert len(server.assertion_errors) == 0
    assert len(server.received_messages) == 3

    writer.close()
    await writer.wait_closed()
    await server.stop()


@pytest.mark.asyncio
async def test_diameter_server_ro_credit_control():
    tc = load_yaml_scenario(SAMPLE_CX_RO_YAML)
    server = AsyncDiameterServer("127.0.0.1", 0, tc)
    await server.start()
    port = server.server.sockets[0].getsockname()[1]

    reader, writer = await asyncio.open_connection("127.0.0.1", port)

    # Send CCR (Credit-Control-Request 272)
    ccr = DiameterMessage(version=1, flags=0x80, cmd_code=272, app_id=4, hbh=101, ete=202)
    ccr.add_avp("Session-Id", "ro-session-777")
    ccr.add_avp("CC-Request-Type", 1)
    ccr.add_avp("CC-Request-Number", 0)
    writer.write(ccr.serialize())
    await writer.drain()

    raw_cca = await asyncio.wait_for(reader.read(4096), timeout=2.0)
    cca = DiameterMessage.parse(raw_cca)
    assert cca.cmd_code == 272
    assert cca.command_name == "CCA"
    assert cca.hbh == 101
    assert cca.ete == 202
    assert cca.get_avp_value("Session-Id") == "ro-session-777"
    assert cca.get_avp_value("Result-Code") == 2001
    assert cca.get_avp_value("CC-Request-Type") == 1
    assert cca.get_avp_value("CC-Request-Number") == 0

    writer.close()
    await writer.wait_closed()
    await server.stop()


def test_compile_seagull_scenario(tmp_path: Path):
    tc = load_yaml_scenario(SAMPLE_CX_RO_YAML)
    out_dir = tmp_path / "seagull_out"
    files = compile_seagull_scenario(tc, out_dir)

    assert "scenario" in files
    scenario_path = files["scenario"]
    assert scenario_path.exists()

    content = scenario_path.read_text(encoding="utf-8")
    assert "<scenario>" in content
    assert '<command name="MAR">' in content
    assert '<command name="MAA">' in content
    assert '<command name="CCR">' in content
    assert '<command name="CCA">' in content
    assert '<avp name="Result-Code" value="2001">' in content

    # Verify per-actor scenarios generated
    assert "HSS_STUB" in files
    assert "OCS_STUB" in files
    hss_content = files["HSS_STUB"].read_text(encoding="utf-8")
    assert '<command name="MAR">' in hss_content
    assert '<command name="MAA">' in hss_content

    ocs_content = files["OCS_STUB"].read_text(encoding="utf-8")
    assert '<command name="CCR">' in ocs_content
    assert '<command name="CCA">' in ocs_content

    # Validate XML syntax is valid
    root = ET.fromstring(content)
    assert root.tag == "scenario"


@pytest.mark.asyncio
async def test_diameter_server_fragmented_stream_handling():
    tc = load_yaml_scenario(SAMPLE_DIAMETER_YAML)
    server = AsyncDiameterServer("127.0.0.1", 0, tc)
    await server.start()
    port = server.server.sockets[0].getsockname()[1]

    # 1. Test fragmented delivery across TCP stream
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    udr = DiameterMessage(version=1, flags=0x80, cmd_code=306, app_id=16777217, hbh=55, ete=66)
    udr.add_avp("Session-Id", "session-fragmented-123")
    udr.add_avp("Data-Reference", 0)
    raw_udr = udr.serialize()

    # Send in tiny 4-byte chunks with brief delays to simulate TCP fragmentation
    chunk_size = 4
    for i in range(0, len(raw_udr), chunk_size):
        writer.write(raw_udr[i:i + chunk_size])
        await writer.drain()
        await asyncio.sleep(0.005)

    raw_uda = await asyncio.wait_for(reader.read(4096), timeout=2.0)
    uda = DiameterMessage.parse(raw_uda)
    assert uda.is_request is False
    assert uda.cmd_code == 306
    assert uda.get_avp_value("Session-Id") == "session-fragmented-123"
    assert uda.get_avp_value("Result-Code") == 2001

    writer.close()
    await writer.wait_closed()

    # 2. Test incomplete read / abrupt disconnect handling
    reader2, writer2 = await asyncio.open_connection("127.0.0.1", port)
    # Send partial header (10 bytes < 20 bytes) and close connection abruptly
    writer2.write(raw_udr[:10])
    await writer2.drain()
    writer2.close()
    await writer2.wait_closed()
    await asyncio.sleep(0.05)

    # Server should still be healthy and running
    assert server.is_running

    await server.stop()


def test_diameter_message_max_length_parse_validation():
    # Length > MAX_DIAMETER_MSG_SIZE (65535)
    oversized_hdr = (1).to_bytes(1, "big") + (70000).to_bytes(3, "big") + b"\x80\x00\x01\x32" + b"\x00" * 12
    with pytest.raises(ValueError, match="out of bounds"):
        DiameterMessage.parse(oversized_hdr)

    # Length < 20
    undersized_hdr = (1).to_bytes(1, "big") + (15).to_bytes(3, "big") + b"\x80\x00\x01\x32" + b"\x00" * 12
    with pytest.raises(ValueError, match="out of bounds"):
        DiameterMessage.parse(undersized_hdr)


@pytest.mark.asyncio
async def test_diameter_server_out_of_bounds_length_handling():
    tc = load_yaml_scenario(SAMPLE_DIAMETER_YAML)
    server = AsyncDiameterServer("127.0.0.1", 0, tc)
    await server.start()
    port = server.server.sockets[0].getsockname()[1]

    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    # Send header with invalid length (e.g. 70000 > MAX_DIAMETER_MSG_SIZE)
    invalid_hdr = (1).to_bytes(1, "big") + (70000).to_bytes(3, "big") + b"\x80\x00\x01\x32" + b"\x00" * 12
    writer.write(invalid_hdr)
    await writer.drain()

    # Server should drop connection safely without raising uncaught exceptions
    data = await reader.read(100)
    assert data == b""  # Connection closed / EOF received

    writer.close()
    await writer.wait_closed()
    assert server.is_running
    await server.stop()




@pytest.mark.asyncio
async def test_send_request_pnr_is_conformant():
    from ims_test.compiler.py_diameter import DiameterAVP
    server = AsyncDiameterServer("127.0.0.1", 0, origin_host="hss.mmtel.test", origin_realm="mmtel.test")
    await server.start()
    port = server.server.sockets[0].getsockname()[1]
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    cer = DiameterMessage(flags=0x80, cmd_code=257, app_id=0)
    cer.add_avp("Origin-Host", "as.ims.test").add_avp("Origin-Realm", "ims.test")
    writer.write(cer.serialize())
    await writer.drain()
    DiameterMessage.parse(await asyncio.wait_for(reader.read(4096), timeout=2.0))  # CEA

    assert await server.send_request("PNR", {"Public-Identity": "sip:alice@ims.test", "User-Data": "<x/>"})
    pnr = DiameterMessage.parse(await asyncio.wait_for(reader.read(4096), timeout=2.0))
    assert pnr.is_request and pnr.cmd_code == 309 and pnr.app_id == 16777217
    assert pnr.avps[0].code == 263  # Session-Id first (RFC 6733 8.8)
    assert pnr.get_avp_value("Auth-Session-State") == 1
    assert pnr.get_avp("Vendor-Specific-Application-Id") is not None
    assert pnr.get_avp_value("Destination-Realm") == "ims.test"  # learned from the CER
    assert pnr.get_avp("Public-Identity") is None  # wrapped, not top-level
    inner = DiameterAVP.parse_multiple(pnr.get_avp("User-Identity").data)
    assert inner[0].get_value() == "sip:alice@ims.test"

    # the PNA we get back is recorded as an answer (not auto-answered)
    pna = DiameterMessage(flags=0, cmd_code=309, app_id=16777217, hbh=pnr.hbh, ete=pnr.ete)
    pna.add_avp("Result-Code", 5001)
    writer.write(pna.serialize())
    await writer.drain()
    await asyncio.sleep(0.2)
    assert [m.command_name for m in server.received_messages] == ["CER", "PNA"]
    writer.close()
    await server.stop()


def test_check_avp_assertions_expected_matches_missing():
    from ims_test.compiler.py_diameter import check_avp_assertions
    from ims_test.dsl.models import AVPAssignment
    msg = DiameterMessage(flags=0, cmd_code=309).add_avp("Result-Code", 5001).add_avp("Session-Id", "s;1")
    errs = check_avp_assertions(msg, [
        AVPAssignment(avp="Result-Code", expected=2001),
        AVPAssignment(avp="Session-Id", matches=r"^s;\d+$"),
        AVPAssignment(avp="Origin-Host", matches=".*"),
    ])
    assert len(errs) == 2 and "expected 2001" in errs[0] and "Origin-Host missing" in errs[1]


def test_typed_decode_and_unknown_avp():
    assert DiameterAVP.create("User-Name", "test").get_value() == "test"  # 4-byte string stays a string
    assert DiameterAVP.create("Result-Code", 2001).get_value() == 2001
    with pytest.raises(ValueError, match="unknown Diameter AVP"):
        DiameterAVP.create("No-Such-AVP", 1)


def test_repeated_requests_consume_steps_in_order_and_session_id_first():
    tc = load_yaml_scenario("""
test_case:
  id: T
  title: t
  scope: UNIT
  sut: {type: SINGLE_COMPONENT, component: MMTEL_AS}
  topology:
    emulated_nodes:
      - {name: OCS, type: DIAMETER_SERVER, ip: 127.0.0.1, port: 1}
      - {name: HSS, type: DIAMETER_SERVER, ip: 127.0.0.1, port: 2}
  scenario:
    - {step: 1, actor: OCS, action: receive request, protocol: DIAMETER, type: CCR,
       assertions: [{avp: CC-Request-Type, expected: 1}]}
    - {step: 2, actor: OCS, action: send response, protocol: DIAMETER, type: CCA, avps: {Result-Code: 2001}}
    - {step: 3, actor: OCS, action: receive request, protocol: DIAMETER, type: CCR,
       assertions: [{avp: CC-Request-Type, expected: 3}]}
    - {step: 4, actor: OCS, action: send response, protocol: DIAMETER, type: CCA, avps: {Result-Code: 4012}}
    - {step: 5, actor: HSS, action: receive request, protocol: DIAMETER, type: CCR,
       assertions: [{avp: CC-Request-Type, expected: 99}]}
""")
    srv = AsyncDiameterServer("127.0.0.1", 1, tc, actor="OCS")

    def ccr(kind):
        return DiameterMessage(flags=0x80, cmd_code=272, app_id=4).add_avp("Session-Id", "s;1") \
            .add_avp("CC-Request-Type", kind).add_avp("CC-Request-Number", 0)

    first = srv._create_response(ccr(1))
    second = srv._create_response(ccr(3))
    assert first.get_avp_value("Result-Code") == 2001
    assert second.get_avp_value("Result-Code") == 4012
    assert first.avps[0].code == 263  # Session-Id leads the answer
    assert srv.assertion_errors == []  # HSS's step 5 is not this stub's
    srv._create_response(ccr(3))  # extra request reuses the last step, no re-assert
    assert srv.assertion_errors == []


def test_diameter_message_parse_rejects_truncated_payload():
    msg = DiameterMessage(version=1, flags=0x80, cmd_code=306, app_id=16777217, hbh=1, ete=2)
    msg.add_avp("Session-Id", "sess-truncated-test")
    raw = msg.serialize()
    with pytest.raises(ValueError, match="truncated"):
        DiameterMessage.parse(raw[:-4])


def test_diameter_avp_serialize_clears_v_flag_without_vendor_id():
    avp = DiameterAVP(code=268, data=b"\x00\x00\x07\xd1", flags=0xC0, vendor_id=None)
    raw = avp.serialize()
    assert len(raw) == 12  # 8-byte header + 4-byte payload (no vendor_id)
    parsed = DiameterAVP.parse_multiple(raw)
    assert len(parsed) == 1
    assert not (parsed[0].flags & 0x80)
    assert parsed[0].vendor_id is None
    assert parsed[0].get_value() == 2001


def test_ro_cca_does_not_duplicate_single_occurrence_avps():
    tc = load_yaml_scenario(SAMPLE_CX_RO_YAML)
    srv = AsyncDiameterServer("127.0.0.1", 0, tc, actor="OCS_STUB")
    ccr = DiameterMessage(version=1, flags=0x80, cmd_code=272, app_id=4, hbh=1, ete=2)
    ccr.add_avp("Session-Id", "ro-dedup-1")
    ccr.add_avp("CC-Request-Type", 1)
    ccr.add_avp("CC-Request-Number", 0)

    cca = srv._create_response(ccr)
    avp_names = [a.name for a in cca.avps]
    assert avp_names.count("CC-Request-Type") == 1
    assert avp_names.count("CC-Request-Number") == 1
    assert avp_names.count("Auth-Application-Id") == 1
    assert avp_names.count("Origin-Host") == 1
    assert avp_names.count("Origin-Realm") == 1
    assert cca.get_avp_value("CC-Request-Type") == 1
    assert cca.get_avp_value("CC-Request-Number") == 0


def test_diameter_match_does_not_steal_other_actors_or_commands_response():
    tc = load_yaml_scenario("""
test_case:
  id: "TC_DIAM_ACTOR_ISOLATION"
  title: "Interleaved actors must not steal responses"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS"}
  topology:
    emulated_nodes:
      - {name: "HSS", type: "DIAMETER_SERVER", ip: "127.0.0.1", port: 3868}
      - {name: "OCS", type: "DIAMETER_SERVER", ip: "127.0.0.1", port: 3869}
  scenario:
    - {step: 1, actor: "HSS", action: "receive request", protocol: "DIAMETER", type: "UDR"}
    - {step: 2, actor: "OCS", action: "send response", protocol: "DIAMETER", type: "CCA", avps: {Result-Code: 4012}}
""")
    hss = AsyncDiameterServer("127.0.0.1", 0, tc, actor="HSS")
    ocs = AsyncDiameterServer("127.0.0.1", 0, tc, actor="OCS")

    udr = DiameterMessage(flags=0x80, cmd_code=306, app_id=16777217).add_avp("Session-Id", "s;udr")
    uda = hss._create_response(udr)
    # HSS must NOT steal OCS's CCA (Result-Code 4012); should fall back to default 2001
    assert uda.get_avp_value("Result-Code") == 2001

    ccr = DiameterMessage(flags=0x80, cmd_code=272, app_id=4).add_avp("Session-Id", "s;ccr")
    cca = ocs._create_response(ccr)
    # OCS's standalone CCA step must still be matched despite HSS's UDR immediately before it
    assert cca.get_avp_value("Result-Code") == 4012


def test_diameter_avp_create_honors_dictionary_types_and_bounds():
    # Numeric YAML value for UTF8String AVP must encode as UTF-8, not 4-byte uint32
    uname = DiameterAVP.create("User-Name", 15550001)
    assert uname.data == b"15550001"
    assert uname.get_value() == "15550001"

    # String value for Unsigned32 AVP must encode as 4-byte big-endian uint32
    rc = DiameterAVP.create("Result-Code", "2001")
    assert rc.data == b"\x00\x00\x07\xd1"
    assert rc.get_value() == 2001

    # Out-of-range uint32 must raise ValueError (not raw struct.error)
    with pytest.raises(ValueError, match="out of range"):
        DiameterAVP.create("Result-Code", -1)
    with pytest.raises(ValueError, match="out of range"):
        DiameterAVP.create("Result-Code", 2**32)


def test_diameter_cea_host_ip_address_handles_hostname_and_ipv6():
    cer = DiameterMessage(flags=0x80, cmd_code=257, app_id=0)
    srv_host = AsyncDiameterServer("hss.ims.example.com", 3868)
    cea = srv_host._create_response(cer)
    assert cea.get_avp("Host-IP-Address").data == b"\x00\x01\x7f\x00\x00\x01"

    srv_v6 = AsyncDiameterServer("::1", 3868)
    cea_v6 = srv_v6._create_response(cer)
    assert cea_v6.get_avp("Host-IP-Address").data == b"\x00\x02" + b"\x00" * 15 + b"\x01"


@pytest.mark.asyncio
async def test_diameter_server_clears_writer_on_disconnect_and_closes_clients_on_stop():
    server = AsyncDiameterServer("127.0.0.1", 0)
    await server.start()
    port = server.server.sockets[0].getsockname()[1]

    # Connect, disconnect, verify send_request returns False cleanly instead of raising
    r1, w1 = await asyncio.open_connection("127.0.0.1", port)
    await asyncio.sleep(0.05)
    assert server._writer is not None
    w1.close()
    await w1.wait_closed()
    await asyncio.sleep(0.05)
    assert await server.send_request("PNR", {"Public-Identity": "sip:a@b"}) is False

    # Connect a second client that stays open; stop() must close it so peer sees EOF promptly
    r2, w2 = await asyncio.open_connection("127.0.0.1", port)
    await asyncio.sleep(0.05)
    await asyncio.wait_for(server.stop(), timeout=1.0)
    eof = await asyncio.wait_for(r2.read(16), timeout=1.0)
    assert eof == b""
    w2.close()
    await w2.wait_closed()


def test_compile_seagull_sanitizes_double_dash_in_actor_comment_and_uses_utf8(tmp_path: Path):
    tc = load_yaml_scenario("""
test_case:
  id: "TC_SEAGULL_COMMENT"
  title: "Seagull -- comment test"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "DIAMETER_AS"}
  topology:
    emulated_nodes:
      - {name: "HSS--STUB", type: "DIAMETER_SERVER", interface: "Sh", ip: "127.0.0.1", port: 3868}
  scenario:
    - {step: 1, actor: "HSS--STUB", action: "receive request", protocol: "DIAMETER", type: "UDR"}
""")
    files = compile_seagull_scenario(tc, tmp_path)
    actor_xml = files["HSS--STUB"].read_text(encoding="utf-8")
    assert 'encoding="UTF-8"' in actor_xml
    root = ET.fromstring(actor_xml)
    assert root.tag == "scenario"


def test_compile_seagull_skips_sip_only_and_omits_restore_on_send_request(tmp_path: Path):
    sip_only = load_yaml_scenario("""
test_case:
  id: "TC_SIP_ONLY"
  title: "SIP only"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS"}
  topology:
    emulated_nodes:
      - {name: "UE_A", type: "SIP_CLIENT", ip: "127.0.0.1", port: 5060}
  scenario:
    - {step: 1, actor: "UE_A", action: "send request", protocol: "SIP", type: "INVITE", destination: "sut"}
""")
    assert compile_seagull_scenario(sip_only, tmp_path / "empty_seagull") == {}
    assert not (tmp_path / "empty_seagull" / "seagull_TC_SIP_ONLY.xml").exists()

    pnr_tc = load_yaml_scenario("""
test_case:
  id: "TC_SEAGULL_PNR"
  title: "Seagull outbound PNR"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "DIAMETER_AS"}
  topology:
    emulated_nodes:
      - {name: "HSS_STUB", type: "DIAMETER_SERVER", interface: "Sh", ip: "127.0.0.1", port: 3868}
  scenario:
    - step: 1
      actor: "HSS_STUB"
      action: "send request"
      protocol: "DIAMETER"
      type: "PNR"
      avps:
        Session-Id: "hss;1;1"
        Destination-Realm: "mmtel.test"
""")
    files = compile_seagull_scenario(pnr_tc, tmp_path / "pnr_seagull")
    xml = files["HSS_STUB"].read_text(encoding="utf-8")
    assert '<restore name="HbH-id"' not in xml
    assert '$(Session-Id)' not in xml
    assert '<avp name="Session-Id" value="hss;1;1">' in xml
    assert ET.fromstring(xml).tag == "scenario"
