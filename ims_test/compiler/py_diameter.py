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

"""Pure-Python Async Diameter Server for Cx, Sh, Rx, Ro testing (RFC 6733 & 3GPP)."""
import asyncio
import ipaddress
import logging
import re
import struct
import time
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from ims_test.dsl.models import ActionType, AVPAssignment, ProtocolType, ScenarioStep, TestCase

logger = logging.getLogger(__name__)

# Max Diameter message size (64 KiB buffer boundary)
MAX_DIAMETER_MSG_SIZE = 65535

# Standard & 3GPP Command Codes
COMMAND_CODES = {
    # RFC 6733 Base
    "CER": 257, "CEA": 257,
    "DWR": 280, "DWA": 280,
    "DPR": 282, "DPA": 282,
    # 3GPP Cx/Dx (TS 29.228 / TS 29.229)
    "UAR": 300, "UAA": 300,
    "SAR": 301, "SAA": 301,
    "LIR": 302, "LIA": 302,
    "MAR": 303, "MAA": 303,
    "RTR": 304, "RTA": 304,
    "PPR": 305, "PPA": 305,
    # 3GPP Sh (TS 29.328 / TS 29.329)
    "UDR": 306, "UDA": 306,
    "PUR": 307, "PUA": 307,
    "SNR": 308, "SNA": 308,
    "PNR": 309, "PNA": 309,
    # 3GPP Rx (TS 29.214)
    "AAR": 265, "AAA": 265,
    "STR": 275, "STA": 275,
    "ASR": 274, "ASA": 274,
    "RAR": 258, "RAA": 258,
    # 3GPP Ro / RFC 4006 Credit Control
    "CCR": 272, "CCA": 272,
    "ACR": 271, "ACA": 271,
}

COMMAND_CODE_NAMES = {
    257: ("CER", "CEA"),
    280: ("DWR", "DWA"),
    282: ("DPR", "DPA"),
    300: ("UAR", "UAA"),
    301: ("SAR", "SAA"),
    302: ("LIR", "LIA"),
    303: ("MAR", "MAA"),
    304: ("RTR", "RTA"),
    305: ("PPR", "PPA"),
    306: ("UDR", "UDA"),
    307: ("PUR", "PUA"),
    308: ("SNR", "SNA"),
    309: ("PNR", "PNA"),
    265: ("AAR", "AAA"),
    275: ("STR", "STA"),
    274: ("ASR", "ASA"),
    258: ("RAR", "RAA"),
    272: ("CCR", "CCA"),
    271: ("ACR", "ACA"),
}

# Standard Application IDs
APPLICATION_IDS = {
    "BASE": 0,
    "RO": 4,
    "RF": 3,
    "CX": 16777216,
    "SH": 16777217,
    "RX": 16777236,
}

# Command code -> application a stub-originated request belongs to.
# ponytail: RAR/ASR/STR/AAR assumed Rx; add Gx/Gy if a scenario ever needs them.
COMMAND_APPLICATION = {
    **{c: APPLICATION_IDS["CX"] for c in (300, 301, 302, 303, 304, 305)},
    **{c: APPLICATION_IDS["SH"] for c in (306, 307, 308, 309)},
    **{c: APPLICATION_IDS["RX"] for c in (265, 275, 274, 258)},
    272: APPLICATION_IDS["RO"],
    271: APPLICATION_IDS["RF"],
}
VENDOR_3GPP = 10415

# Well-known AVPs: code -> (name, type, vendor_id, flags)
AVP_DEFINITIONS = {
    "User-Name": {"code": 1, "type": "UTF8String", "vendor": 0, "flags": 0x40},
    "Result-Code": {"code": 268, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Session-Id": {"code": 263, "type": "UTF8String", "vendor": 0, "flags": 0x40},
    "Origin-Host": {"code": 264, "type": "DiameterIdentity", "vendor": 0, "flags": 0x40},
    "Origin-Realm": {"code": 296, "type": "DiameterIdentity", "vendor": 0, "flags": 0x40},
    "Destination-Host": {"code": 293, "type": "DiameterIdentity", "vendor": 0, "flags": 0x40},
    "Destination-Realm": {"code": 283, "type": "DiameterIdentity", "vendor": 0, "flags": 0x40},
    "Auth-Session-State": {"code": 277, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Vendor-Id": {"code": 266, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Supported-Vendor-Id": {"code": 265, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Auth-Application-Id": {"code": 258, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Acct-Application-Id": {"code": 259, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "CC-Request-Type": {"code": 416, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "CC-Request-Number": {"code": 415, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "User-Data": {"code": 702, "type": "OctetString", "vendor": 10415, "flags": 0xC0},
    "Data-Reference": {"code": 703, "type": "Unsigned32", "vendor": 10415, "flags": 0xC0},
    "Server-Assignment-Type": {"code": 614, "type": "Unsigned32", "vendor": 10415, "flags": 0xC0},
    "Public-Identity": {"code": 601, "type": "UTF8String", "vendor": 10415, "flags": 0xC0},
    "User-Identity": {"code": 700, "type": "Grouped", "vendor": 10415, "flags": 0xC0},
    "Experimental-Result-Code": {"code": 298, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Vendor-Specific-Application-Id": {"code": 260, "type": "Grouped", "vendor": 0, "flags": 0x40},
    "Host-IP-Address": {"code": 257, "type": "Address", "vendor": 0, "flags": 0x40},
    "Product-Name": {"code": 269, "type": "UTF8String", "vendor": 0, "flags": 0x40},
    "CC-Time": {"code": 420, "type": "Unsigned32", "vendor": 0, "flags": 0x40},
    "Granted-Service-Unit": {"code": 431, "type": "Grouped", "vendor": 0, "flags": 0x40},
    "Multiple-Services-Credit-Control": {"code": 456, "type": "Grouped", "vendor": 0, "flags": 0x40},
}

# Reverse lookup for AVP Code -> Name
AVP_CODE_TO_NAME: Dict[Tuple[int, int], str] = {
    (v["code"], v.get("vendor", 0)): k for k, v in AVP_DEFINITIONS.items()
}


class DiameterAVP:
    """Represents a Diameter Attribute-Value Pair (AVP)."""

    def __init__(
        self,
        code: int,
        data: bytes,
        flags: int = 0x40,  # Mandatory by default
        vendor_id: Optional[int] = None,
        name: Optional[str] = None,
    ):
        self.code = code
        self.data = data
        self.flags = flags
        self.vendor_id = vendor_id
        if vendor_id and vendor_id > 0:
            self.flags |= 0x80  # Set Vendor bit
        self.name = name or AVP_CODE_TO_NAME.get((code, vendor_id or 0), f"AVP_{code}")

    @classmethod
    def create(cls, name_or_code: Union[str, int], value: Any, vendor_id: Optional[int] = None) -> "DiameterAVP":
        """Factory method to create a Diameter AVP with type conversion."""
        code: int
        flags: int = 0x40
        vid: Optional[int] = vendor_id
        avp_name: Optional[str] = None
        avp_type: Optional[str] = None

        if isinstance(name_or_code, str):
            avp_name = name_or_code
            if name_or_code in AVP_DEFINITIONS:
                defn = AVP_DEFINITIONS[name_or_code]
                code = defn["code"]
                flags = defn["flags"]
                vid = defn.get("vendor") or vendor_id
                avp_type = defn.get("type")
            else:
                if not name_or_code.isdigit():
                    raise ValueError(
                        f"unknown Diameter AVP {name_or_code!r}: add it to AVP_DEFINITIONS or use its numeric code"
                    )
                code = int(name_or_code)
        else:
            code = name_or_code
            known_name = AVP_CODE_TO_NAME.get((code, vid or 0))
            if known_name:
                avp_type = AVP_DEFINITIONS[known_name].get("type")

        # Encode value to bytes using the AVP's dictionary type when known
        raw_data: bytes
        if isinstance(value, bytes):
            raw_data = value
        elif avp_type == "Unsigned32":
            if isinstance(value, bool):
                raise ValueError(f"Diameter AVP {name_or_code!r} expects Unsigned32, got bool")
            int_val = int(value)
            if not (0 <= int_val <= 0xFFFFFFFF):
                raise ValueError(f"Diameter AVP {name_or_code!r} value {int_val} out of range for Unsigned32")
            raw_data = struct.pack("!I", int_val)
        elif avp_type == "Integer32":
            if isinstance(value, bool):
                raise ValueError(f"Diameter AVP {name_or_code!r} expects Integer32, got bool")
            int_val = int(value)
            if not (-0x80000000 <= int_val <= 0x7FFFFFFF):
                raise ValueError(f"Diameter AVP {name_or_code!r} value {int_val} out of range for Integer32")
            raw_data = struct.pack("!i", int_val)
        elif avp_type in ("UTF8String", "DiameterIdentity", "OctetString"):
            raw_data = str(value).encode("utf-8")
        elif isinstance(value, int) and not isinstance(value, bool):
            if not (0 <= value <= 0xFFFFFFFF):
                raise ValueError(f"Diameter AVP {name_or_code!r} value {value} out of range for Unsigned32")
            raw_data = struct.pack("!I", value)
        elif isinstance(value, str):
            raw_data = value.encode("utf-8")
        else:
            raw_data = str(value).encode("utf-8")

        return cls(code=code, data=raw_data, flags=flags, vendor_id=vid, name=avp_name)

    def get_value(self) -> Union[int, str, bytes]:
        """Decode by the AVP's dictionary type; guess only for unknown AVPs."""
        defn = AVP_DEFINITIONS.get(self.name or "")
        avp_type = defn["type"] if defn and defn["code"] == self.code else None
        if avp_type in ("Unsigned32", "Integer32") and len(self.data) == 4:
            return struct.unpack("!i" if avp_type == "Integer32" else "!I", self.data)[0]
        if avp_type in ("Grouped", "Address"):
            return self.data
        if avp_type is not None:  # UTF8String / DiameterIdentity / OctetString
            try:
                return self.data.decode("utf-8")
            except UnicodeDecodeError:
                return self.data
        if len(self.data) == 4:
            try:
                return struct.unpack("!I", self.data)[0]
            except Exception:
                pass
        try:
            return self.data.decode("utf-8")
        except UnicodeDecodeError:
            return self.data

    def serialize(self) -> bytes:
        """Serializes AVP according to RFC 6733 section 4.1 with 4-byte padding."""
        has_vendor = bool(self.flags & 0x80) and (self.vendor_id is not None and self.vendor_id > 0)
        wire_flags = (self.flags | 0x80) if has_vendor else (self.flags & ~0x80)
        hdr_len = 12 if has_vendor else 8
        total_len = hdr_len + len(self.data)

        buf = bytearray()
        buf.extend(struct.pack("!I", self.code))
        length_bytes = total_len.to_bytes(3, "big")
        buf.append(wire_flags)
        buf.extend(length_bytes)

        if has_vendor:
            buf.extend(struct.pack("!I", self.vendor_id or 0))

        buf.extend(self.data)

        # Pad to 4-byte boundary (padding not counted in AVP Length)
        pad_len = (4 - (len(self.data) % 4)) % 4
        if pad_len > 0:
            buf.extend(b"\x00" * pad_len)

        return bytes(buf)

    @classmethod
    def parse_multiple(cls, data: bytes) -> List["DiameterAVP"]:
        """Parse raw bytes containing sequential AVPs."""
        avps: List["DiameterAVP"] = []
        offset = 0
        while offset + 8 <= len(data):
            code = struct.unpack("!I", data[offset:offset + 4])[0]
            flags = data[offset + 4]
            avp_len = int.from_bytes(data[offset + 5:offset + 8], "big")
            if avp_len < 8 or offset + avp_len > len(data):
                break

            has_vendor = bool(flags & 0x80)
            hdr_len = 12 if has_vendor else 8
            if avp_len < hdr_len:
                break
            vendor_id = struct.unpack("!I", data[offset + 8:offset + 12])[0] if has_vendor else None

            data_start = offset + hdr_len
            data_end = offset + avp_len
            avp_payload = data[data_start:data_end]

            avps.append(cls(code=code, data=avp_payload, flags=flags, vendor_id=vendor_id))

            # Move past AVP data plus padding
            pad_len = (4 - (len(avp_payload) % 4)) % 4
            offset = data_end + pad_len

        return avps


class DiameterMessage:
    """Represents a Diameter Header and AVP payload (RFC 6733)."""

    def __init__(
        self,
        version: int = 1,
        flags: int = 0,
        cmd_code: int = 306,
        app_id: int = 16777217,
        hbh: int = 1,
        ete: int = 1,
        avps: Optional[List[DiameterAVP]] = None,
    ):
        self.version = version
        self.flags = flags
        self.cmd_code = cmd_code
        self.app_id = app_id
        self.hbh = hbh
        self.ete = ete
        self.avps: List[DiameterAVP] = avps or []

    @property
    def is_request(self) -> bool:
        return bool(self.flags & 0x80)

    @property
    def command_name(self) -> str:
        names = COMMAND_CODE_NAMES.get(self.cmd_code)
        if names:
            return names[0] if self.is_request else names[1]
        return f"CMD_{self.cmd_code}"

    def add_avp(self, name_or_code: Union[str, int], value: Any, vendor_id: Optional[int] = None) -> "DiameterMessage":
        avp = DiameterAVP.create(name_or_code, value, vendor_id=vendor_id)
        self.avps.append(avp)
        return self

    def get_avp(self, name_or_code: Union[str, int]) -> Optional[DiameterAVP]:
        for avp in self.avps:
            if isinstance(name_or_code, str):
                if avp.name and avp.name.lower() == name_or_code.lower():
                    return avp
                if name_or_code in AVP_DEFINITIONS and avp.code == AVP_DEFINITIONS[name_or_code]["code"]:
                    return avp
            elif avp.code == name_or_code:
                return avp
        return None

    def get_avp_value(self, name_or_code: Union[str, int]) -> Optional[Any]:
        avp = self.get_avp(name_or_code)
        return avp.get_value() if avp else None

    def serialize(self, avp_payload: bytes = b"") -> bytes:
        """Serializes Diameter Header + AVPs."""
        if not avp_payload and self.avps:
            avp_payload = b"".join(avp.serialize() for avp in self.avps)

        length = 20 + len(avp_payload)
        hdr = bytearray()
        hdr.append(self.version)
        hdr.extend(length.to_bytes(3, "big"))
        hdr.append(self.flags)
        hdr.extend(self.cmd_code.to_bytes(3, "big"))
        hdr.extend(self.app_id.to_bytes(4, "big"))
        hdr.extend(self.hbh.to_bytes(4, "big"))
        hdr.extend(self.ete.to_bytes(4, "big"))
        return bytes(hdr) + avp_payload

    @classmethod
    def parse(cls, raw: bytes) -> "DiameterMessage":
        """Parses a raw Diameter message."""
        if len(raw) < 20:
            raise ValueError(f"Diameter message too short: {len(raw)} bytes")

        version = raw[0]
        length = int.from_bytes(raw[1:4], "big")
        if length < 20 or length > MAX_DIAMETER_MSG_SIZE:
            raise ValueError(f"Diameter message length {length} out of bounds (20-{MAX_DIAMETER_MSG_SIZE})")
        if len(raw) < length:
            raise ValueError(f"Diameter message truncated: expected {length} bytes, got {len(raw)}")
        flags = raw[4]
        cmd_code = int.from_bytes(raw[5:8], "big")
        app_id = int.from_bytes(raw[8:12], "big")
        hbh = int.from_bytes(raw[12:16], "big")
        ete = int.from_bytes(raw[16:20], "big")

        avp_bytes = raw[20:length]
        avps = DiameterAVP.parse_multiple(avp_bytes) if avp_bytes else []

        return cls(
            version=version,
            flags=flags,
            cmd_code=cmd_code,
            app_id=app_id,
            hbh=hbh,
            ete=ete,
            avps=avps,
        )


def check_avp_assertions(msg: "DiameterMessage", assertions: Optional[List[Any]]) -> List[str]:
    """Evaluates a step's AVPAssignment assertions against a received message."""
    errors: List[str] = []
    for a in assertions or []:
        if not isinstance(a, AVPAssignment):
            continue
        val = msg.get_avp_value(a.avp)
        if val is None:
            if a.expected is not None or a.matches is not None:
                errors.append(f"{msg.command_name}: AVP {a.avp} missing")
            continue
        if a.expected is not None and str(val) != str(a.expected):
            errors.append(f"{msg.command_name}: AVP {a.avp} expected {a.expected}, got {val}")
        if a.matches is not None and not re.search(a.matches, str(val)):
            errors.append(f"{msg.command_name}: AVP {a.avp} = {val!r} does not match /{a.matches}/")
    return errors


class AsyncDiameterServer:
    """Pure-Python Async Diameter Server for Cx, Sh, Rx, Ro testing."""

    def __init__(
        self,
        host: str,
        port: int,
        test_case: Optional[TestCase] = None,
        origin_host: str = "stub.ims.example.com",
        origin_realm: str = "ims.example.com",
        actor: Optional[str] = None,
    ):
        self.host = host
        self.port = port
        self.test_case = test_case
        self.origin_host = origin_host
        self.origin_realm = origin_realm
        self.server: Optional[asyncio.Server] = None
        self.is_running = False
        self.actor = actor  # scenario node name; only that actor's steps are matched
        self._consumed_steps: set = set()
        self.received_messages: List[DiameterMessage] = []
        self.assertion_errors: List[str] = []
        # Tracks the current peer connection so send_request() can push an
        # unsolicited message (e.g. an Sh PNR) the way a real HSS would --
        # this server otherwise only ever responds to what it's sent. Only
        # the most recent connection is kept: every mod_IMS sandbox this
        # adapter talks to has exactly one ConnectPeer, so there's only ever
        # one real peer to track.
        self._writer: Optional[asyncio.StreamWriter] = None
        self._writers: Set[asyncio.StreamWriter] = set()
        self._next_hbh = 1

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self._writers.add(writer)
        self._writer = writer
        try:
            while self.is_running:
                try:
                    header = await reader.readexactly(20)
                    length = int.from_bytes(header[1:4], "big")

                    if length < 20 or length > MAX_DIAMETER_MSG_SIZE:
                        logger.warning(
                            "Diameter message length %d out of bounds (20-%d), dropping connection",
                            length,
                            MAX_DIAMETER_MSG_SIZE,
                        )
                        break

                    body_len = max(0, length - 20)
                    body = b""
                    if body_len > 0:
                        body = await reader.readexactly(body_len)

                    req_msg = DiameterMessage.parse(header + body)
                    self.received_messages.append(req_msg)

                    # Only requests get an auto-generated reply. An answer (e.g.
                    # the PNA that comes back after send_request() pushes a PNR)
                    # is a reply to something *we* sent -- responding to it too
                    # would send the peer a bogus, unsolicited extra message.
                    if req_msg.is_request:
                        resp = self._create_response(req_msg)
                        writer.write(resp.serialize())
                        await writer.drain()

                except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError):
                    break
                except Exception as e:
                    logger.debug("Error in Diameter handler: %s", e)
                    break
        finally:
            self._writers.discard(writer)
            if self._writer is writer:
                self._writer = next(iter(self._writers), None)
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    def _create_response(self, req: DiameterMessage) -> DiameterMessage:
        """Generates response based on test_case scenario or RFC defaults."""
        resp = DiameterMessage(
            version=req.version,
            flags=req.flags & ~0x80,  # Clear Request bit (Answer)
            cmd_code=req.cmd_code,
            app_id=req.app_id,
            hbh=req.hbh,
            ete=req.ete,
        )
        # RFC 6733 5.3 makes Origin-Host/Origin-Realm mandatory on *every*
        # Diameter message, not just CER/CEA -- a strict charging client
        # (mod_mmtel's mm_charging.c validating a Ro CCA in particular) can
        # treat an answer missing them as unusable and report its own
        # request as TIMED OUT even though a reply genuinely arrived.
        # RFC 6733 8.8: Session-Id, when present, MUST immediately follow
        # the header -- freeDiameter's dictionaries enforce it as a fixed
        # first-position AVP.
        session_id = req.get_avp_value("Session-Id")
        if session_id:
            resp.add_avp("Session-Id", session_id)
        resp.add_avp("Origin-Host", self.origin_host)
        resp.add_avp("Origin-Realm", self.origin_realm)

        # Base Handshake CER -> CEA
        if req.cmd_code == 257:  # Capabilities-Exchange
            resp.add_avp("Result-Code", 2001)  # DIAMETER_SUCCESS
            # RFC 6733 section 5.3.2 makes Host-IP-Address, (top-level)
            # Vendor-Id, and Product-Name mandatory in every CEA. A strict
            # implementation like freeDiameter parses a CEA missing them,
            # finds it non-conformant, and silently closes the connection a
            # moment later -- which looks exactly like a working handshake
            # followed by inexplicable routing failures (local 3002) on the
            # next request, because the peer is already gone by then.
            # Host-IP-Address uses the Diameter "Address" format: a 2-byte
            # AddressType (1 = IPv4, 2 = IPv6) followed by the raw address octets.
            try:
                ip = ipaddress.ip_address(self.host)
                addr_family = struct.pack("!H", 2 if ip.version == 6 else 1)
                addr_octets = ip.packed
            except ValueError:
                addr_family = struct.pack("!H", 1)
                addr_octets = b"\x7f\x00\x00\x01"
            resp.add_avp("Host-IP-Address", addr_family + addr_octets)
            resp.add_avp("Vendor-Id", 10415)
            resp.add_avp("Product-Name", "ims_test-diameter-stub")
            # CER/CEA's own header app_id is always 0 (base protocol); the
            # applications a peer actually supports are declared via
            # Auth-Application-Id / Vendor-Specific-Application-Id AVPs.
            # Without these, freeDiameter completes the base handshake but
            # then refuses to route any application request to this peer at
            # all ("no suitable candidate", local Result-Code 3002) --
            # advertise Ro (4, no vendor) and 3GPP Sh (16777217, vendor
            # 10415), the two applications every mod_IMS scenario needs.
            resp.add_avp("Auth-Application-Id", 4)
            vsai = (
                DiameterAVP.create("Vendor-Id", 10415).serialize()
                + DiameterAVP.create("Auth-Application-Id", 16777217).serialize()
            )
            resp.add_avp("Vendor-Specific-Application-Id", vsai)
            return resp

        # Base Watchdog DWR -> DWA
        if req.cmd_code == 280:  # Device-Watchdog
            resp.add_avp("Result-Code", 2001)
            return resp

        # RFC 4006's CC-Answer ABNF (section 3.2) marks Auth-Application-Id,
        # CC-Request-Type, and CC-Request-Number as mandatory ({ }), not
        # optional. dm_tx_send() (mod_diameter's Ro/Sh client) hands the
        # request to freeDiameter's own fd_msg_send_timeout(), so answer
        # validation against the loaded dictionary (dict_dcca.fdx) happens
        # inside libfdcore itself -- an answer missing a dictionary-mandatory
        # AVP can be silently discarded there before the app ever sees it,
        # which looks identical to "no answer arrived" (TIMEOUT) even though
        # one genuinely reached the TCP socket.
        if req.cmd_code == 272:  # Credit-Control
            resp.add_avp("Auth-Application-Id", req.app_id)
            for name in ("CC-Request-Type", "CC-Request-Number"):
                val = req.get_avp_value(name)
                if val is not None:
                    resp.add_avp(name, val)

        # If test case scenario is provided, match scenario steps
        _single_default_avps = {
            "origin-host",
            "origin-realm",
            "auth-application-id",
            "cc-request-type",
            "cc-request-number",
        }
        matched_avps = self._match_scenario_response(req)
        if matched_avps:
            for k, v in matched_avps.items():
                k_lower = k.lower()
                if k_lower == "session-id" and resp.get_avp("Session-Id"):
                    continue
                if k == "CC-Time":
                    # The DSL's avps: is a flat Dict[str, Any] -- it can't
                    # express the nested Multiple-Services-Credit-Control /
                    # Granted-Service-Unit grouping a real Ro CCA needs for a
                    # charging client (mod_mmtel's mm_charging.c in
                    # particular) to recognize a valid grant; a scenario
                    # author writing a flat "CC-Time: 60" gets the properly
                    # wrapped grouped AVP instead of a rejected/ignored one.
                    gsu = DiameterAVP.create("CC-Time", v).serialize()
                    mscc = DiameterAVP.create("Granted-Service-Unit", gsu).serialize()
                    resp.add_avp("Multiple-Services-Credit-Control", mscc)
                    continue
                if k_lower in _single_default_avps:
                    existing_idx = next(
                        (i for i, a in enumerate(resp.avps) if a.name and a.name.lower() == k_lower),
                        None,
                    )
                    if existing_idx is not None:
                        resp.avps[existing_idx] = DiameterAVP.create(k, v)
                        continue
                resp.add_avp(k, v)
        else:
            # Default response Result-Code 2001
            resp.add_avp("Result-Code", 2001)

        return resp

    def _match_scenario_response(self, req: DiameterMessage) -> Optional[Dict[str, Any]]:
        """Matches incoming message against test case scenario steps and assertions."""
        if not self.test_case or not self.test_case.scenario:
            return None

        scenario = self.test_case.scenario
        req_cmd_name = req.command_name.upper()
        answer_name = COMMAND_CODE_NAMES.get(req.cmd_code, (None, None))[1]

        def _matches_cmd(step_type: str) -> bool:
            return step_type in (answer_name, req_cmd_name) or COMMAND_CODES.get(step_type) == req.cmd_code

        # Each request consumes the next unconsumed matching step, so a call
        # with CCR-Initial then CCR-Terminate gets each step's own answer and
        # assertions. Once all are consumed, the last match keeps answering
        # (e.g. repeated CCR-Updates) without re-running its assertions.
        candidates = []
        for idx, step in enumerate(scenario):
            if step.protocol != ProtocolType.DIAMETER:
                continue
            if self.actor and step.actor != self.actor:
                continue
            step_type = step.type.upper()
            if step.action == ActionType.RECEIVE_REQUEST and (
                step_type == req_cmd_name or COMMAND_CODES.get(step_type) == req.cmd_code
            ):
                candidates.append(idx)
            elif step.action == ActionType.SEND_RESPONSE and _matches_cmd(step_type):
                # a standalone response step with no matching receive step before it
                prev = scenario[idx - 1] if idx else None
                prev_is_matching_recv = (
                    prev is not None
                    and prev.protocol == ProtocolType.DIAMETER
                    and prev.action == ActionType.RECEIVE_REQUEST
                    and prev.actor == step.actor
                    and (prev.type.upper() == req_cmd_name or COMMAND_CODES.get(prev.type.upper()) == req.cmd_code)
                )
                if not prev_is_matching_recv:
                    candidates.append(idx)
        if not candidates:
            return None
        fresh = [i for i in candidates if i not in self._consumed_steps]
        idx = fresh[0] if fresh else candidates[-1]
        step = scenario[idx]
        if fresh:
            self._consumed_steps.add(idx)
            if step.action == ActionType.RECEIVE_REQUEST:
                self.assertion_errors.extend(check_avp_assertions(req, step.assertions))
        if step.action == ActionType.SEND_RESPONSE:
            return step.avps or {"Result-Code": 2001}
        nxt = scenario[idx + 1] if idx + 1 < len(scenario) else None
        if (
            nxt
            and nxt.protocol == ProtocolType.DIAMETER
            and nxt.action == ActionType.SEND_RESPONSE
            and nxt.actor == step.actor
            and _matches_cmd(nxt.type.upper())
        ):
            return nxt.avps or {"Result-Code": 2001}
        return {"Result-Code": 2001}

    async def send_request(
        self, command: str, avps: Optional[Dict[str, Any]] = None, app_id: Optional[int] = None
    ) -> bool:
        """Proactively sends a request to the connected peer (e.g. an Sh PNR
        push) -- the inverse of this server's normal request/response role.
        Returns False if no peer is connected yet.

        Adds the AVPs every application request needs (RFC 6733 / TS 29.329):
        Session-Id first, Auth-Session-State, the application id AVP, and a
        Destination-Realm taken from the peer's CER when the scenario gives none.
        A flat Public-Identity is wrapped in User-Identity, as TS 29.329 requires."""
        if not self._writer or self._writer.is_closing():
            return False
        code = COMMAND_CODES.get(command.upper())
        if code is None:
            raise ValueError(f"unknown Diameter command {command!r}")
        if app_id is None:
            app_id = COMMAND_APPLICATION.get(code, 0)
        avps = dict(avps or {})
        hbh = self._next_hbh
        self._next_hbh += 1
        msg = DiameterMessage(flags=0x80, cmd_code=code, app_id=app_id, hbh=hbh, ete=hbh)
        msg.add_avp("Session-Id", avps.pop("Session-Id", f"{self.origin_host};{int(time.time())};{hbh}"))
        if app_id:
            if app_id in (APPLICATION_IDS["RO"], APPLICATION_IDS["RF"]):
                msg.add_avp("Auth-Application-Id", app_id)
            else:
                vsai = (DiameterAVP.create("Vendor-Id", VENDOR_3GPP).serialize()
                        + DiameterAVP.create("Auth-Application-Id", app_id).serialize())
                msg.add_avp("Vendor-Specific-Application-Id", vsai)
            msg.add_avp("Auth-Session-State", avps.pop("Auth-Session-State", 1))  # NO_STATE_MAINTAINED
        msg.add_avp("Origin-Host", self.origin_host)
        msg.add_avp("Origin-Realm", self.origin_realm)
        if "Destination-Realm" not in avps:
            peer_realm = next((m.get_avp_value("Origin-Realm") for m in self.received_messages
                               if m.cmd_code == 257 and m.is_request), None)
            if peer_realm:
                msg.add_avp("Destination-Realm", peer_realm)
        if app_id == APPLICATION_IDS["SH"] and "Public-Identity" in avps and "User-Identity" not in avps:
            avps["User-Identity"] = DiameterAVP.create("Public-Identity", avps.pop("Public-Identity")).serialize()
        for name, value in avps.items():
            msg.add_avp(name, value)
        self._writer.write(msg.serialize())
        await self._writer.drain()
        return True

    async def start(self):
        """Starts the async Diameter TCP server."""
        self.server = await asyncio.start_server(self._handle_client, self.host, self.port)
        self.is_running = True

    async def stop(self):
        """Stops the async Diameter TCP server."""
        self.is_running = False
        for writer in list(self._writers):
            try:
                writer.close()
            except Exception:
                pass
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            self.server = None
        self._writers.clear()
        self._writer = None
