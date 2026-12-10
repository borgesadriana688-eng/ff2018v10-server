"""Free Fire 1.16.0 (April 2018) UDP Match Server & Binary RUDP Protocol.

Implements the exact FF 1.16.0 wire framing, CRC7 table, 16-round QQ TEA CBC
cipher, reliable UDP sequence/ordering/ACK tracking, and Battle Royale match
session lifecycle verified directly against libil2cpp.so and global-metadata.dat.
(Battle Royale / Speed Royale / PVE Hyakki only; no Clash Squad mode in 1.16.0.)
"""

from __future__ import annotations

import os
import socket
import struct
import threading
import time
import traceback
from typing import Callable, Dict, List, Optional, Tuple

from protocol.match_codecs import (
    CMD_RUDP_BATTLE_START,
    CMD_RUDP_BIND_PRI,
    CMD_RUDP_CHANGE_INVENTORY_ON_HAND,
    CMD_RUDP_DROP_INVENTORY,
    CMD_RUDP_EQUIP,
    CMD_RUDP_FORCE_SYNC_PLAYER_STATE,
    CMD_RUDP_GETOFF_VEHICLE,
    CMD_RUDP_GETON_VEHICLE,
    CMD_RUDP_JOIN_MATCH,
    CMD_RUDP_JOIN_MATCH_FINISHED,
    CMD_RUDP_MATCH_END,
    CMD_RUDP_NOTIFY_AI_INFO,
    CMD_RUDP_OPEN_DOOR,
    CMD_RUDP_PICKUP_INVENTORY,
    CMD_RUDP_PLAYER_JOIN,
    CMD_RUDP_PLAYER_QUIT,
    CMD_RUDP_PLAYER_QUIT_REQ,
    CMD_RUDP_PLAYER_QUIT_RES,
    CMD_RUDP_SAFE_ZONE_CHANGE,
    CMD_RUDP_START_FIRE,
    CMD_RUDP_START_RELOAD,
    CMD_RUDP_STOP_FIRE,
    CMD_RUDP_SYNC_SCENE_INFO,
    CMD_RUDP_TAKE_DAMAGE,
    CMD_RUDP_TEAM_INFO,
    CMD_RUDP_USE_INVENTORY,
    CMD_RUDP_VAR_SYNC_GRI_DATA,
    CMD_RUDP_VAR_SYNC_PRI_DATA,
    CMD_UDP_ACK,
    CMD_UDP_BYEBYE,
    CMD_UDP_HELLO,
    CMD_UDP_LONGTIMENOSEE,
    CMD_UDP_PING,
    CMD_UDP_PLAYER_STATE_SYNC,
    CMD_UDP_SYNC_SERVER_TIME,
    CMD_UDP_VEHICLE_STATE_SYNC,
    PHYSX_ONBOARD,
    PRI_ENTITY_PLAYER,
    VAR_UINT8,
    VAR_UINT32,
    build_player_pri_entries,
    build_s2c_ai_info,
    build_s2c_battle_start_res,
    build_s2c_bind_pri_res,
    build_s2c_hello_res,
    build_s2c_join_match_res,
    build_s2c_ping_res,
    build_s2c_player_join_res,
    build_s2c_player_state_res,
    build_s2c_start_fire_res,
    build_s2c_start_reload_res,
    build_s2c_stop_fire_res,
    build_s2c_sync_scene_info_res,
    build_s2c_team_info,
    build_s2c_var_sync_gri_data,
    build_s2c_var_sync_pri_data,
    build_udp_ack,
    pack_str,
    parse_c2s_change_inventory_on_hand_req,
    parse_c2s_drop_inventory_req,
    parse_c2s_equip_req,
    parse_c2s_get_off_vehicle_req,
    parse_c2s_get_on_vehicle_req,
    parse_c2s_join_match_req,
    parse_c2s_open_door_req,
    parse_c2s_pickup_inventory_req,
    parse_c2s_player_state_req,
    parse_c2s_start_fire_req,
    parse_c2s_take_damage_req,
    parse_c2s_use_inventory_req,
    parse_c2s_vehicle_state_req,
    to_pos_mm,
    unpack_str,
)
from protocol.match_world import BattleRoomState, MatchWorldManager

ENTITY_TAG_NONE = 0
ENTITY_TAG_PLAYER = PRI_ENTITY_PLAYER

MSG_KEY = 0x6C

SEND_NONE = 0
SEND_HELLO = 1
SEND_RELIABLE = 2
SEND_BYEBYE = 3
SEND_VAR = 4
SEND_VAR_RELIABLE = 5

FLAG_ENCRYPTION = 1

DEFAULT_SECRET_HEX = "0102030405060708090a0b0c0d0e0f10"
DEFAULT_SECRET_KEY = bytes.fromhex(DEFAULT_SECRET_HEX)

TEA_DELTA = 0x9E3779B9
TEA_ROUNDS = 16

CRC7_TABLE: Tuple[int, ...] = (
    0x00, 0x09, 0x12, 0x1B, 0x24, 0x2D, 0x36, 0x3F, 0x48, 0x41, 0x5A, 0x53, 0x6C, 0x65, 0x7E, 0x77,
    0x19, 0x10, 0x0B, 0x02, 0x3D, 0x34, 0x2F, 0x26, 0x51, 0x58, 0x43, 0x4A, 0x75, 0x7C, 0x67, 0x6E,
    0x32, 0x3B, 0x20, 0x29, 0x16, 0x1F, 0x04, 0x0D, 0x7A, 0x73, 0x68, 0x61, 0x5E, 0x57, 0x4C, 0x45,
    0x2B, 0x22, 0x39, 0x30, 0x0F, 0x06, 0x1D, 0x14, 0x63, 0x6A, 0x71, 0x78, 0x47, 0x4E, 0x55, 0x5C,
    0x64, 0x6D, 0x76, 0x7F, 0x40, 0x49, 0x52, 0x5B, 0x2C, 0x25, 0x3E, 0x37, 0x08, 0x01, 0x1A, 0x13,
    0x7D, 0x74, 0x6F, 0x66, 0x59, 0x50, 0x4B, 0x42, 0x35, 0x3C, 0x27, 0x2E, 0x11, 0x18, 0x03, 0x0A,
    0x56, 0x5F, 0x44, 0x4D, 0x72, 0x7B, 0x60, 0x69, 0x1E, 0x17, 0x0C, 0x05, 0x3A, 0x33, 0x28, 0x21,
    0x4F, 0x46, 0x5D, 0x54, 0x6B, 0x62, 0x79, 0x70, 0x07, 0x0E, 0x15, 0x1C, 0x23, 0x2A, 0x31, 0x38,
    0x41, 0x48, 0x53, 0x5A, 0x65, 0x6C, 0x77, 0x7E, 0x09, 0x00, 0x1B, 0x12, 0x2D, 0x24, 0x3F, 0x36,
    0x58, 0x51, 0x4A, 0x43, 0x7C, 0x75, 0x6E, 0x67, 0x10, 0x19, 0x02, 0x0B, 0x34, 0x3D, 0x26, 0x2F,
    0x73, 0x7A, 0x61, 0x68, 0x57, 0x5E, 0x45, 0x4C, 0x3B, 0x32, 0x29, 0x20, 0x1F, 0x16, 0x0D, 0x04,
    0x6A, 0x63, 0x78, 0x71, 0x4E, 0x47, 0x5C, 0x55, 0x22, 0x2B, 0x30, 0x39, 0x06, 0x0F, 0x14, 0x1D,
    0x25, 0x2C, 0x37, 0x3E, 0x01, 0x08, 0x13, 0x1A, 0x6D, 0x64, 0x7F, 0x76, 0x49, 0x40, 0x5B, 0x52,
    0x3C, 0x35, 0x2E, 0x27, 0x18, 0x11, 0x0A, 0x03, 0x74, 0x7D, 0x66, 0x6F, 0x50, 0x59, 0x42, 0x4B,
    0x17, 0x1E, 0x05, 0x0C, 0x33, 0x3A, 0x21, 0x28, 0x5F, 0x56, 0x4D, 0x44, 0x7B, 0x72, 0x69, 0x60,
    0x0E, 0x07, 0x1C, 0x15, 0x2A, 0x23, 0x38, 0x31, 0x46, 0x4F, 0x54, 0x5D, 0x62, 0x6B, 0x70, 0x79,
)


# ---------------------------------------------------------------------------
# Crypto & Checksum (GCommon.NetworkCryptologyUtil & GCommon.UDPChecksum)
# ---------------------------------------------------------------------------

def crc7(data: bytes, init: int = 0) -> int:
    crc = init & 0xFF
    for b in data:
        crc = CRC7_TABLE[((crc << 1) ^ b) & 0xFF]
    return crc


def _xor8(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def _tea_ecb_encrypt(block: bytes, k0: int, k1: int, k2: int, k3: int) -> bytes:
    v0, v1 = struct.unpack("<II", block)
    s = 0
    for _ in range(TEA_ROUNDS):
        s = (s + TEA_DELTA) & 0xFFFFFFFF
        v0 = (v0 + (((v1 << 4) + k0) ^ (v1 + s) ^ ((v1 >> 5) + k1))) & 0xFFFFFFFF
        v1 = (v1 + (((v0 << 4) + k2) ^ (v0 + s) ^ ((v0 >> 5) + k3))) & 0xFFFFFFFF
    return struct.pack("<II", v0, v1)


def _tea_ecb_decrypt(block: bytes, k0: int, k1: int, k2: int, k3: int) -> bytes:
    v0, v1 = struct.unpack("<II", block)
    s = (TEA_DELTA * TEA_ROUNDS) & 0xFFFFFFFF
    for _ in range(TEA_ROUNDS):
        v1 = (v1 - (((v0 << 4) + k2) ^ (v0 + s) ^ ((v0 >> 5) + k3))) & 0xFFFFFFFF
        v0 = (v0 - (((v1 << 4) + k0) ^ (v1 + s) ^ ((v1 >> 5) + k1))) & 0xFFFFFFFF
        s = (s - TEA_DELTA) & 0xFFFFFFFF
    return struct.pack("<II", v0, v1)


def tea_encrypt(plain: bytes, key: bytes = DEFAULT_SECRET_KEY, salt: Optional[bytes] = None) -> bytes:
    """QQ 16-round TEA CBC encrypt matching GCommon.NetworkCryptologyUtil::TeaEncrypt."""
    if len(key) != 16:
        raise ValueError("TEA key must be 16 bytes")
    k0, k1, k2, k3 = struct.unpack("<IIII", key)
    pad = (8 - ((len(plain) + 10) & 7)) & 7
    header_byte = bytes([pad & 7])
    salt_len = pad + 2
    if salt is None:
        salt_bytes = os.urandom(salt_len)
    else:
        salt_bytes = (salt + b"\x00" * salt_len)[:salt_len]
    padded = header_byte + salt_bytes + plain + (b"\x00" * 7)

    prev_x = b"\x00" * 8
    prev_cipher = b"\x00" * 8
    out = bytearray()
    for i in range(0, len(padded), 8):
        blk = padded[i : i + 8]
        x = _xor8(blk, prev_cipher)
        cipher_blk = _xor8(_tea_ecb_encrypt(x, k0, k1, k2, k3), prev_x)
        out.extend(cipher_blk)
        prev_x = x
        prev_cipher = cipher_blk
    return bytes(out)


def tea_decrypt(cipher: bytes, key: bytes = DEFAULT_SECRET_KEY) -> Optional[bytes]:
    """QQ 16-round TEA CBC decrypt matching GCommon.NetworkCryptologyUtil::TeaDecrypt."""
    if len(key) != 16 or len(cipher) < 16 or (len(cipher) % 8) != 0:
        return None
    k0, k1, k2, k3 = struct.unpack("<IIII", key)
    prev_x = b"\x00" * 8
    prev_cipher = b"\x00" * 8
    plain_padded = bytearray()
    for i in range(0, len(cipher), 8):
        cblk = cipher[i : i + 8]
        y = _xor8(cblk, prev_x)
        x = _tea_ecb_decrypt(y, k0, k1, k2, k3)
        pblk = _xor8(x, prev_cipher)
        plain_padded.extend(pblk)
        prev_x = x
        prev_cipher = cblk

    pad = plain_padded[0] & 7
    out_len = len(plain_padded) - 10 - pad
    if out_len < 0 or plain_padded[-7:] != b"\x00" * 7:
        return None
    start = 1 + pad + 2
    return bytes(plain_padded[start : start + out_len])


# ---------------------------------------------------------------------------
# UDPMsgPacket Framing & Binary Serialization
# ---------------------------------------------------------------------------

def is_reliable(send_option: int, cmd: int) -> bool:
    if cmd == CMD_UDP_ACK:
        return False
    return send_option in (SEND_HELLO, SEND_RELIABLE, SEND_VAR_RELIABLE)


def pack_str(s: str) -> bytes:
    raw = str(s or "").encode("utf-8")
    return struct.pack("<i", len(raw)) + raw


def unpack_str(buf: bytes, off: int) -> Tuple[str, int]:
    if off + 4 > len(buf):
        raise ValueError("Truncated string length")
    (n,) = struct.unpack_from("<i", buf, off)
    off += 4
    if n < 0 or off + n > len(buf):
        raise ValueError(f"Invalid string length {n}")
    return buf[off : off + n].decode("utf-8", errors="replace"), off + n


def pack_udp_packet(
    send_option: int,
    cmd: int,
    payload: bytes = b"",
    key: bytes = DEFAULT_SECRET_KEY,
    seq_id: int = 0,
    order_id: int = 0,
    flags: Optional[int] = None,
) -> bytes:
    """Serialize a UDPMsgPacket with optional TEA payload encryption and CRC7."""
    rel = is_reliable(send_option, cmd)
    if flags is None:
        flags = FLAG_ENCRYPTION if (rel and cmd != CMD_UDP_LONGTIMENOSEE) else 0
    wire_payload = tea_encrypt(payload, key) if (flags & FLAG_ENCRYPTION) else payload
    if rel:
        body = struct.pack(
            "<BHHHBH",
            send_option & 0xFF,
            cmd & 0xFFFF,
            seq_id & 0xFFFF,
            order_id & 0xFFFF,
            flags & 0xFF,
            len(wire_payload) & 0xFFFF,
        ) + wire_payload
    else:
        body = struct.pack(
            "<BHBH",
            send_option & 0xFF,
            cmd & 0xFFFF,
            flags & 0xFF,
            len(wire_payload) & 0xFFFF,
        ) + wire_payload
    return bytes([MSG_KEY, crc7(body)]) + body


def unpack_udp_packet(
    raw: bytes,
    key: bytes = DEFAULT_SECRET_KEY,
    check_crc: bool = True,
) -> Optional[dict]:
    """Parse and decrypt a UDPMsgPacket. Returns dict or None on malformed packet."""
    if len(raw) < 8 or raw[0] != MSG_KEY:
        return None
    wire_crc = raw[1]
    send_option, cmd = struct.unpack_from("<BH", raw, 2)
    rel = is_reliable(send_option, cmd)
    if rel:
        if len(raw) < 12:
            return None
        _, _, seq_id, order_id, flags, length = struct.unpack_from("<BHHHBH", raw, 2)
        hdr_len = 12
    else:
        _, _, flags, length = struct.unpack_from("<BHBH", raw, 2)
        seq_id = 0
        order_id = 0
        hdr_len = 8

    if hdr_len + length > len(raw):
        return None
    if check_crc and crc7(raw[2 : hdr_len + length]) != wire_crc:
        return None

    wire_payload = raw[hdr_len : hdr_len + length]
    if flags & FLAG_ENCRYPTION:
        payload = tea_decrypt(wire_payload, key)
        if payload is None:
            return None
    else:
        payload = wire_payload

    return {
        "send_option": send_option,
        "cmd": cmd,
        "reliable": rel,
        "seq_id": seq_id,
        "order_id": order_id,
        "flags": flags,
        "payload": payload,
    }


# ---------------------------------------------------------------------------
# Match Message Codecs live in protocol.match_codecs (FF 1.16.0 Exact Wire Schemas)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Match Registry & Live RUDP Peer / Session State
# ---------------------------------------------------------------------------

class MatchRegistry:
    """Thread-safe directory of matches created by TCP lobby matchmaking."""

    def __init__(self, db_loader: Optional[Callable[[int], Optional[dict]]] = None):
        self._lock = threading.Lock()
        self._matches: Dict[int, dict] = {}
        self._battle_aliases: Dict[int, int] = {}
        self._user_rooms: Dict[int, int] = {}
        self._drop_callbacks: List[Callable[[int, Optional[int]], None]] = []
        self._next_match_id = int(time.time()) & 0x7FFFFFFF
        self._db_loader = db_loader

    def register_drop_callback(self, callback: Callable[[int, Optional[int]], None]) -> None:
        with self._lock:
            if callback not in self._drop_callbacks:
                self._drop_callbacks.append(callback)

    def allocate_match(
        self,
        map_id: int = 1,
        game_mode: int = 1,
        match_mode: int = 1,
        players: Optional[List[dict]] = None,
        secret_hex: str = DEFAULT_SECRET_HEX,
    ) -> dict:
        with self._lock:
            self._next_match_id += 1
            room_id = self._next_match_id
            secret_bytes = bytes.fromhex(secret_hex)
            token_map: Dict[int, str] = {}
            profile_map: Dict[int, dict] = {}
            for idx, p in enumerate(players or []):
                uid = int(p.get("uid") or p.get("account_id") or 0)
                if not uid:
                    continue
                token_map[uid] = f"prep_{room_id}_{uid}"
                profile_map[uid] = self.build_profile_from_account(p, fallback_uid=uid, slot_idx=idx)
                self._user_rooms[uid] = room_id
            rec = {
                "room_id": room_id,
                "battle_id": room_id,
                "secret_hex": secret_hex,
                "secret_key": secret_bytes,
                "map_id": int(map_id or 1),
                "game_mode": int(game_mode or 1),
                "match_mode": int(match_mode or 1),
                "tokens": token_map,
                "profiles": profile_map,
                "created_at": time.monotonic(),
            }
            self._matches[room_id] = rec
            self._battle_aliases[rec["battle_id"]] = room_id
            return rec

    def get_match(self, room_id: int) -> Optional[dict]:
        with self._lock:
            rid = int(room_id)
            rec = self._matches.get(rid)
            if rec is None:
                alias = self._battle_aliases.get(rid)
                if alias is not None:
                    rec = self._matches.get(alias)
            return rec

    def drop_user(self, user_id: int, notify: bool = True) -> Optional[int]:
        uid = int(user_id or 0)
        if not uid:
            return None
        with self._lock:
            room_id = self._user_rooms.pop(uid, None)
            if room_id is not None:
                rec = self._matches.get(room_id)
                if rec:
                    rec["tokens"].pop(uid, None)
                    rec["profiles"].pop(uid, None)
                    if not rec["tokens"]:
                        self._matches.pop(room_id, None)
                        self._battle_aliases.pop(int(rec.get("battle_id", room_id)), None)
            callbacks = list(self._drop_callbacks) if notify else []
        for cb in callbacks:
            try:
                cb(uid, room_id)
            except Exception:
                pass
        return room_id

    def load_profile(self, room_id: int, user_id: int) -> dict:
        with self._lock:
            rid = int(room_id)
            rec = self._matches.get(rid)
            if rec is None:
                alias = self._battle_aliases.get(rid)
                if alias is not None:
                    rec = self._matches.get(alias)
            if rec and user_id in rec["profiles"]:
                return dict(rec["profiles"][user_id])
        if self._db_loader:
            acc = self._db_loader(int(user_id))
            if acc:
                return self.build_profile_from_account(acc, fallback_uid=user_id, slot_idx=0)
        return self.build_profile_from_account({}, fallback_uid=user_id, slot_idx=0)

    @staticmethod
    def build_profile_from_account(acc: dict, fallback_uid: int = 0, slot_idx: int = 0) -> dict:
        profiles = acc.get("profiles") if isinstance(acc.get("profiles"), dict) else {}
        avatar_id = int(acc.get("active_avatar_id") or acc.get("avatar_id") or 0)
        if not avatar_id:
            for k, pdata in profiles.items():
                if isinstance(pdata, dict) and pdata.get("is_selected"):
                    try:
                        avatar_id = int(k)
                    except (TypeError, ValueError):
                        pass
                    break
        if not avatar_id:
            avatar_id = 102000004  # Adam (FF 1.16.0 default)
        prof = profiles.get(str(avatar_id)) or profiles.get(avatar_id) or {}
        if not isinstance(prof, dict):
            prof = {}
        clothes = acc.get("clothes")
        if not clothes:
            clothes = prof.get("clothes") or []
        skin_color = acc.get("skin_color")
        if skin_color is None:
            skin_color = prof.get("skin_color")
        skills = prof.get("skills")
        if not skills:
            skills = acc.get("skills") or []
        return {
            "nickname": str(acc.get("nickname") or f"Player_{fallback_uid or slot_idx + 1}"),
            "avatar_id": avatar_id,
            "skin_color": int(skin_color if skin_color is not None else 1),
            "clothes": [int(c) for c in clothes],
            "skills": [int(s) for s in skills],
            "banner_id": int(acc.get("banner_id") or 901000001),
            "head_pic": int(acc.get("head_pic") or 902000004),
            "clan_name": str(acc.get("clan_name") or ""),
            "season_rank": int(acc.get("rank") or 101),
            "level": int(acc.get("level") or 1),
            "skateboard_id": int(acc.get("skateboard_id") or 0),
            "slots": [int(x) for x in (acc.get("slots") or [])],
        }


class _UDPPeerSession:
    """Tracks one UDP client's encryption key, reliable TX/RX windows, and match join state."""

    def __init__(self, addr: Tuple[str, int], secret_key: bytes = DEFAULT_SECRET_KEY):
        self.addr = addr
        self.secret_key = secret_key
        self.session_key = f"sess_{addr[0]}_{addr[1]}_{int(time.time() * 1000)}"
        self.user_id = 0
        self.room_id = 0
        self.room_type = 0
        self.service_room_id = 0
        self.map_id = 1
        self.game_mode = 1
        self.player_id = 0x01000001
        self.rep_id = 0x01000001
        self.team_index = 1
        self.joined = False
        self.battle_started = False
        self.quit_sent = False
        self.hello_done = False

        self.start_mono = time.monotonic()
        self.last_recv_mono = self.start_mono
        self.join_mono = 0.0
        self.last_time_sync_mono = 0.0
        self.last_gri_timer_mono = 0.0
        self.last_gri_alive_mono = 0.0
        self.last_bot_state_mono = 0.0
        self.scene_sync_sent = False

        # Reliable TX counters MUST start at 0 (matches GCommon.UDPReliableTracking::.ctor)
        self.tx_seq = 0
        self.tx_order = 0
        self.pending_tx: Dict[int, dict] = {}
        self.acked_tx: set = set()

        # Reliable RX dedup & ACK bitfield
        self.recv_seq_highest: Optional[int] = None
        self.recv_seq_history: set = set()
        self.recv_cmd_seqs: set = set()
        self.latest_state_bytes: Optional[bytes] = None
        self.player_info: Optional[dict] = None
        self.profile: Optional[dict] = None

    def elapsed_ms(self) -> int:
        return int((time.monotonic() - self.start_mono) * 1000) & 0xFFFFFFFF

    def record_inbound_seq(self, seq_id: int, cmd: int = 0) -> Tuple[bool, int]:
        """Record reliable client (seq_id, cmd), returning (is_duplicate, ack_bits)."""
        key = (seq_id, cmd)
        dup = (cmd != CMD_UDP_HELLO) and (key in self.recv_cmd_seqs)
        self.recv_cmd_seqs.add(key)
        self.recv_seq_history.add(seq_id)
        if len(self.recv_seq_history) > 256:
            # Keep bounded history around highest seen seq
            hi = self.recv_seq_highest or seq_id
            self.recv_seq_history = {s for s in self.recv_seq_history if ((hi - s) & 0xFFFF) < 64}
            self.recv_cmd_seqs = {k for k in self.recv_cmd_seqs if k[0] in self.recv_seq_history}
        if self.recv_seq_highest is None:
            self.recv_seq_highest = seq_id
        else:
            diff = (seq_id - self.recv_seq_highest) & 0xFFFF
            if 0 < diff < 0x8000:
                self.recv_seq_highest = seq_id
        ack_bits = 0
        for s in self.recv_seq_history:
            delta = (seq_id - s) & 0xFFFF
            if 1 <= delta <= 32:
                ack_bits |= 1 << (delta - 1)
        return dup, ack_bits

    def handle_ack(self, ack_seq: int, ack_bits: int) -> None:
        self.pending_tx.pop(ack_seq, None)
        self.acked_tx.add(ack_seq)
        for bit in range(32):
            if ack_bits & (1 << bit):
                s = (ack_seq - bit - 1) & 0xFFFF
                self.pending_tx.pop(s, None)
                self.acked_tx.add(s)


class UDPMatchServer:
    """Pure-stdlib UDP Match Server handling Hello, RUDP JoinMatch, WaitingIsland -> BattleStart, and Quit."""

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 10100,
        registry: Optional[MatchRegistry] = None,
        battle_start_delay: float = 35.0,
    ):
        self.host = host
        self.port = int(port)
        self.registry = registry or MatchRegistry()
        self.battle_start_delay = float(battle_start_delay)
        self.world_mgr = MatchWorldManager(battle_start_delay=self.battle_start_delay)
        self._sock: Optional[socket.socket] = None
        self._running = False
        self._lock = threading.Lock()
        self._peers: Dict[Tuple[str, int], _UDPPeerSession] = {}
        self._rooms: Dict[int, List[_UDPPeerSession]] = {}
        self._rx_thread: Optional[threading.Thread] = None
        self._tick_thread: Optional[threading.Thread] = None
        self.registry.register_drop_callback(self._on_registry_user_drop)

    def start(self) -> None:
        if self._running:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # SO_REUSEADDR on Windows lets a second server instance bind the same UDP port, and
        # datagrams are then split between the two: the client's HELLO reaches one instance
        # while its JoinMatch reaches the other, leaving it stuck in the lobby forever.
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if os.name == "nt":
            try:
                import ctypes

                inbuf = ctypes.c_uint32(0)
                outbytes = ctypes.c_uint32(0)
                ctypes.windll.ws2_32.WSAIoctl(
                    ctypes.c_size_t(sock.fileno()),
                    ctypes.c_uint32(0x9800000C),
                    ctypes.byref(inbuf),
                    ctypes.c_uint32(4),
                    None,
                    ctypes.c_uint32(0),
                    ctypes.byref(outbytes),
                    None,
                    None,
                )
            except Exception:
                pass
        try:
            sock.bind((self.host, self.port))
        except OSError as exc:
            print(f"[UDP] FATAL: cannot bind {self.host}:{self.port} ({exc}). Another server instance is already running.")
            raise
        sock.settimeout(0.25)
        self._sock = sock
        self._running = True
        self._rx_thread = threading.Thread(target=self._recv_loop, name="UDPMatchRecv", daemon=True)
        self._tick_thread = threading.Thread(target=self._tick_loop, name="UDPMatchTick", daemon=True)
        self._rx_thread.start()
        self._tick_thread.start()
        print(f"[UDP] Match server listening on {self.host}:{self.port}")

    def stop(self) -> None:
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    # ------------------------------------------------------------------
    # Send helpers
    # ------------------------------------------------------------------

    def _raw_send(self, addr: Tuple[str, int], data: bytes) -> None:
        if self._sock:
            try:
                self._sock.sendto(data, addr)
            except OSError:
                pass

    def _send_unreliable(self, peer: _UDPPeerSession, cmd: int, payload: bytes, send_option: int = SEND_NONE) -> None:
        pkt = pack_udp_packet(send_option, cmd, payload, key=peer.secret_key, flags=0)
        self._raw_send(peer.addr, pkt)

    def _send_reliable(self, peer: _UDPPeerSession, cmd: int, payload: bytes, send_option: int = SEND_RELIABLE) -> None:
        seq = peer.tx_seq & 0xFFFF
        order = peer.tx_order & 0xFFFF
        peer.tx_seq = (seq + 1) & 0xFFFF
        peer.tx_order = (order + 1) & 0xFFFF
        pkt = pack_udp_packet(
            send_option,
            cmd,
            payload,
            key=peer.secret_key,
            seq_id=seq,
            order_id=order,
            flags=FLAG_ENCRYPTION,
        )
        peer.pending_tx[seq] = {
            "pkt": pkt,
            "cmd": cmd,
            "sent_at": time.monotonic(),
            "retries": 0,
        }
        self._raw_send(peer.addr, pkt)

    def _emit_room_locked(
        self,
        room_id: int,
        room_type: int,
        target_player_id: int,
        cmd: int,
        payload: bytes,
        reliable: bool,
    ) -> None:
        room_list = self._rooms.get(room_id, [])
        for p in room_list:
            if not p.joined or p.room_type != room_type or p.quit_sent:
                continue
            if target_player_id > 0 and p.player_id != target_player_id:
                continue
            if reliable:
                self._send_reliable(p, cmd, payload)
            else:
                self._send_unreliable(p, cmd, payload)

    def _make_emitter_locked(self, room_id: int, room_type: int):
        def _emit(target_player_id: int, cmd: int, payload: bytes, reliable: bool) -> None:
            self._emit_room_locked(room_id, room_type, target_player_id, cmd, payload, reliable)

        return _emit

    # ------------------------------------------------------------------
    # Loops
    # ------------------------------------------------------------------

    def _recv_loop(self) -> None:
        while self._running and self._sock:
            try:
                data, addr = self._sock.recvfrom(8192)
            except socket.timeout:
                continue
            except (ConnectionResetError, ConnectionAbortedError, ConnectionRefusedError):
                continue
            except OSError as exc:
                if not self._running or self._sock is None:
                    break
                winerr = getattr(exc, "winerror", None)
                if winerr in (10054, 10052, 10051, 10040):
                    continue
                if winerr in (10004, 10038) or getattr(exc, "errno", None) in (9, 22):
                    break
                time.sleep(0.01)
                continue
            try:
                self._handle_datagram(addr, data)
            except Exception as exc:
                print(f"[UDP] Error handling packet from {addr}: {exc}")
                traceback.print_exc()

    def _tick_loop(self) -> None:
        while self._running:
            time.sleep(0.2)
            now = time.monotonic()
            with self._lock:
                peers = list(self._peers.values())
                active_battle_rooms: Dict[int, BattleRoomState] = {}

                for peer in peers:
                    # 1. Drop dead peers (90s silent -> gives ample room for scene loading)
                    if now - peer.last_recv_mono > 90.0:
                        self._remove_peer_locked(peer)
                        continue
                    # 2. Retransmit unacked reliable packets (350ms backoff, up to ~15.75s so slow scene loads never drop -> no GS_4)
                    for seq, meta in list(peer.pending_tx.items()):
                        if now - meta["sent_at"] >= 0.35:
                            if meta["retries"] >= 45:
                                peer.pending_tx.pop(seq, None)
                                continue
                            meta["sent_at"] = now
                            meta["retries"] += 1
                            self._raw_send(peer.addr, meta["pkt"])

                    if not peer.joined or peer.quit_sent:
                        continue

                    room = self.world_mgr.get_or_create_room(
                        peer.room_id, peer.room_id, peer.map_id, peer.game_mode
                    )

                    # 3. Waiting Island (RoomType=0) -> authentic countdown -> BattleStart (111)
                    if peer.room_type == 0 and not peer.battle_started:
                        rem_s = room.waiting_remaining_s(now)
                        if rem_s <= 0:
                            self._trigger_battle_start_locked(peer, room)
                        elif now - peer.last_gri_timer_mono >= 1.0:
                            peer.last_gri_timer_mono = now
                            room_peers = self._rooms.get(peer.room_id, [])
                            self._send_reliable(
                                peer,
                                CMD_RUDP_VAR_SYNC_GRI_DATA,
                                build_s2c_var_sync_gri_data([(0, VAR_UINT32, len(room_peers))]),
                            )
                            # Free Fire 1.16.0: UIModelMatch::UpdateMatchTime (0x13a16a4) takes MatchTime
                            # from CMD 1001 (PlayerStateSync) and sets m_MatchTime = MatchTime / 1000,
                            # which notifies UIHudTimerController (0x16b5810) to format minutes:seconds ("00:XX").
                            # Streaming CMD 1001 with remaining seconds makes the waiting lobby countdown tick 1:1!
                            match_time_ms = int(max(0, rem_s) * 1000)
                            server_tick_30hz = int((peer.elapsed_ms() * 30.30303) / 1000.0) & 0xFFFFFFFF
                            st_bytes = [peer.latest_state_bytes] if peer.latest_state_bytes else []
                            self._send_unreliable(
                                peer,
                                CMD_UDP_PLAYER_STATE_SYNC,
                                build_s2c_player_state_res(match_time_ms, st_bytes, server_tick_30hz),
                            )

                    # 4. Periodic SyncServerTime (1000): anchored to 30.303 Hz server tick
                    # Client Il2Cpp: CurrentServerTime = (localTick - anchorTick) * 0.033f
                    # where anchorTick = localTick - ServerGameTickCount.
                    # Hence CurrentServerTime = ServerGameTickCount * 0.033s.
                    # For CurrentServerTime to advance 1:1 with real-world elapsed seconds:
                    # ServerGameTickCount = uint32(elapsed_seconds / 0.033) = uint32(elapsed_ms * 30.30303 / 1000.0)
                    sync_interval = 1.0 if (peer.room_type == 1 and room.battle_elapsed_ms(now) < 70000) else 2.0
                    if now - peer.last_time_sync_mono >= sync_interval:
                        peer.last_time_sync_mono = now
                        tick_ms = room.battle_elapsed_ms(now) if peer.room_type == 1 else peer.elapsed_ms()
                        server_tick_30hz = int((tick_ms * 30.30303) / 1000.0) & 0xFFFFFFFF
                        if not hasattr(peer, "last_time_log"):
                            peer.last_time_log = 0.0
                        if now - peer.last_time_log >= 5.0:
                            peer.last_time_log = now
                            print(
                                f"[Clock] room_type={peer.room_type} elapsed_ms={tick_ms} "
                                f"tick_30hz={server_tick_30hz} (client_s={server_tick_30hz * 0.033:.1f}s, lobby rem_s={room.waiting_remaining_s(now)})"
                            )
                        self._send_unreliable(
                            peer,
                            CMD_UDP_SYNC_SERVER_TIME,
                            struct.pack("<I", server_tick_30hz),
                        )

                    # 5. Stream nearby alive bots & periodic AliveCount GRI in Battle Match (Bermuda)
                    if peer.room_type == 1:
                        if now - getattr(peer, "last_gri_alive_mono", 0.0) >= 1.5:
                            peer.last_gri_alive_mono = now
                            self._send_reliable(
                                peer,
                                CMD_RUDP_VAR_SYNC_GRI_DATA,
                                build_s2c_var_sync_gri_data([(0, VAR_UINT32, room.alive_count())]),
                            )

                        if now - peer.last_bot_state_mono >= 0.2:
                            peer.last_bot_state_mono = now
                            st = room.players.get(peer.player_id)
                            px, pz = (st.pos_m[0], st.pos_m[2]) if st else (0.0, 0.0)
                            alive_bots = [b for b in room.bots.values() if b.alive and b.latest_raw_state]
                            alive_bots.sort(key=lambda b: (b.pos_m[0] - px) ** 2 + (b.pos_m[2] - pz) ** 2)
                            nearby_states = [b.latest_raw_state for b in alive_bots[:30]]
                            if nearby_states:
                                tick_ms = room.battle_elapsed_ms(now)
                                server_tick_30hz = int((tick_ms * 30.30303) / 1000.0) & 0xFFFFFFFF
                                self._send_unreliable(
                                    peer,
                                    CMD_UDP_PLAYER_STATE_SYNC,
                                    build_s2c_player_state_res(tick_ms, nearby_states, server_tick_30hz),
                                )
                        active_battle_rooms[peer.room_id] = room

                # 5. Tick world simulation (plane flight/forced jump, pickup streaming, native NetworkAIPawn bots, safe zone)
                for rid, room in active_battle_rooms.items():
                    room.tick(now, self._make_emitter_locked(rid, 1))

    def _on_registry_user_drop(self, user_id: int, room_id: Optional[int] = None) -> None:
        self.evict_user(user_id)
        if room_id is not None:
            with self._lock:
                if not self._rooms.get(room_id) and self.registry.get_match(room_id) is None:
                    self.world_mgr.drop_room(room_id)

    def evict_user(self, user_id: int) -> None:
        uid = int(user_id or 0)
        if not uid:
            return
        with self._lock:
            for existing in [p for p in self._peers.values() if p.user_id == uid]:
                self._remove_peer_locked(existing)

    def _remove_peer_locked(self, peer: _UDPPeerSession) -> None:
        peer.pending_tx.clear()
        self._peers.pop(peer.addr, None)
        room_list = self._rooms.get(peer.room_id)
        if room_list and peer in room_list:
            room_list.remove(peer)
            if not room_list:
                self._rooms.pop(peer.room_id, None)
                if self.registry.get_match(peer.room_id) is None:
                    self.world_mgr.drop_room(peer.room_id)

    def _decrypt_for_peer(self, peer: _UDPPeerSession, raw: bytes) -> Optional[dict]:
        pkt = unpack_udp_packet(raw, key=peer.secret_key, check_crc=True)
        if pkt is not None:
            return pkt
        if peer.secret_key != DEFAULT_SECRET_KEY:
            pkt = unpack_udp_packet(raw, key=DEFAULT_SECRET_KEY, check_crc=True)
            if pkt is not None:
                peer.secret_key = DEFAULT_SECRET_KEY
                return pkt
        return None

    # ------------------------------------------------------------------
    # Packet Dispatch
    # ------------------------------------------------------------------

    def _handle_datagram(self, addr: Tuple[str, int], raw: bytes) -> None:
        with self._lock:
            peer = self._peers.get(addr)
            if peer is None:
                peer = _UDPPeerSession(addr, secret_key=DEFAULT_SECRET_KEY)
                self._peers[addr] = peer
            peer.last_recv_mono = time.monotonic()

            pkt = self._decrypt_for_peer(peer, raw)
            if pkt is None:
                return

            cmd = pkt["cmd"]
            send_option = pkt["send_option"]
            payload = pkt["payload"]

            if cmd == CMD_UDP_ACK:
                if len(payload) >= 6:
                    ack_seq, ack_bits = struct.unpack_from("<HI", payload, 0)
                    before = dict(peer.pending_tx)
                    peer.handle_ack(ack_seq, ack_bits)
                    # Confirm the client actually received the packets that gate its UI.
                    for seq, meta in before.items():
                        if seq in peer.pending_tx:
                            continue
                        if meta.get("cmd") in (CMD_RUDP_JOIN_MATCH_FINISHED, CMD_RUDP_BATTLE_START):
                            print(
                                f"[UDP] ACK cmd={meta['cmd']} uid={peer.user_id} "
                                f"room_type={peer.room_type} elapsed={time.monotonic() - peer.join_mono:.1f}s"
                            )
                return

            if pkt["reliable"]:
                dup, ack_bits = peer.record_inbound_seq(pkt["seq_id"], cmd)
                self._send_unreliable(peer, CMD_UDP_ACK, build_udp_ack(pkt["seq_id"], ack_bits), send_option=SEND_NONE)
                if dup and cmd != CMD_UDP_HELLO:
                    return

            if peer.joined and peer.room_type == 1 and cmd != CMD_UDP_ACK:
                self._note_battle_activity_locked(peer, cmd)

            # Log each distinct command a peer sends, so a client that stalls between HELLO
            # and JoinMatch is visible in the log instead of being guessed at.
            seen = getattr(peer, "seen_cmds", None)
            if seen is None:
                seen = peer.seen_cmds = set()
            if cmd not in seen and cmd not in (CMD_UDP_ACK, CMD_UDP_PLAYER_STATE_SYNC):
                seen.add(cmd)
                print(f"[RX] {peer.addr[0]}:{peer.addr[1]} cmd={cmd} len={len(payload)}")

            if cmd == CMD_UDP_HELLO or send_option == SEND_HELLO:
                self._on_hello_locked(peer)
            elif cmd == CMD_UDP_PING:
                if len(payload) >= 4:
                    (tick,) = struct.unpack_from("<I", payload, 0)
                    self._send_unreliable(peer, CMD_UDP_PING, build_s2c_ping_res(tick))
            elif cmd == CMD_UDP_LONGTIMENOSEE:
                self._send_unreliable(peer, CMD_UDP_LONGTIMENOSEE, payload)
            elif cmd == CMD_UDP_BYEBYE or send_option == SEND_BYEBYE:
                self._remove_peer_locked(peer)
            elif cmd == CMD_RUDP_JOIN_MATCH:
                self._on_join_match_locked(peer, payload)
            elif cmd == CMD_UDP_SYNC_SERVER_TIME:
                tick_ms = peer.elapsed_ms()
                if peer.joined and peer.room_type == 1:
                    room = self.world_mgr.get_or_create_room(peer.room_id, peer.room_id, peer.map_id, peer.game_mode)
                    tick_ms = room.battle_elapsed_ms()
                server_tick_30hz = int((tick_ms * 30.30303) / 1000.0) & 0xFFFFFFFF
                self._send_unreliable(peer, CMD_UDP_SYNC_SERVER_TIME, struct.pack("<I", server_tick_30hz))
            elif cmd == CMD_UDP_PLAYER_STATE_SYNC:
                self._on_player_state_locked(peer, payload)
            elif cmd == CMD_RUDP_PLAYER_QUIT_REQ:
                self._on_player_quit_locked(peer)
            elif peer.joined and not peer.quit_sent:
                self._on_gameplay_cmd_locked(peer, cmd, payload)

    def _on_gameplay_cmd_locked(self, peer: _UDPPeerSession, cmd: int, payload: bytes) -> None:
        room = self.world_mgr.get_or_create_room(peer.room_id, peer.room_id, peer.map_id, peer.game_mode)
        st = room.players.get(peer.player_id)
        if st is None:
            return
        emit = self._make_emitter_locked(peer.room_id, peer.room_type)
        now = time.monotonic()

        if cmd == CMD_RUDP_PICKUP_INVENTORY:
            uid_item, _ = parse_c2s_pickup_inventory_req(payload)
            room.on_pickup_req(st, uid_item, emit)
        elif cmd == CMD_RUDP_DROP_INVENTORY:
            uid_item, cnt = parse_c2s_drop_inventory_req(payload)
            room.on_drop_req(st, uid_item, cnt, emit)
        elif cmd == CMD_RUDP_USE_INVENTORY:
            uid_item, cnt, param = parse_c2s_use_inventory_req(payload)
            room.on_use_req(st, uid_item, cnt, param, emit)
        elif cmd == CMD_RUDP_CHANGE_INVENTORY_ON_HAND:
            pid_req, uid_item = parse_c2s_change_inventory_on_hand_req(payload)
            room.on_change_hand_req(st, pid_req or st.player_id, uid_item, emit)
        elif cmd == CMD_RUDP_EQUIP:
            slot_id, uid_item = parse_c2s_equip_req(payload)
            room.on_equip_req(st, slot_id, uid_item, emit)
        elif cmd == CMD_RUDP_OPEN_DOOR:
            obj_id, is_open = parse_c2s_open_door_req(payload)
            room.on_open_door_req(obj_id, is_open, emit)
        elif cmd == CMD_RUDP_START_FIRE:
            _, _, state = parse_c2s_start_fire_req(payload)
            emit(0, CMD_RUDP_START_FIRE, build_s2c_start_fire_res(st.player_id, state or 1), True)
        elif cmd == CMD_RUDP_STOP_FIRE:
            emit(0, CMD_RUDP_STOP_FIRE, build_s2c_stop_fire_res(st.player_id), True)
        elif cmd == CMD_RUDP_START_RELOAD:
            emit(0, CMD_RUDP_START_RELOAD, build_s2c_start_reload_res(st.player_id, 100), True)
        elif cmd == CMD_RUDP_TAKE_DAMAGE:
            parsed = parse_c2s_take_damage_req(payload)
            room.on_take_damage_req(st, parsed, emit)
        elif cmd == CMD_RUDP_FORCE_SYNC_PLAYER_STATE:
            room.on_force_sync_req(st, now, emit)
        elif cmd == CMD_RUDP_GETON_VEHICLE:
            vid, as_driver = parse_c2s_get_on_vehicle_req(payload)
            room.on_get_on_vehicle(st, vid, as_driver, emit)
        elif cmd == CMD_RUDP_GETOFF_VEHICLE:
            vid, pos_mm = parse_c2s_get_off_vehicle_req(payload)
            room.on_get_off_vehicle(st, vid, pos_mm, emit)
        elif cmd == CMD_UDP_VEHICLE_STATE_SYNC:
            parsed = parse_c2s_vehicle_state_req(payload)
            room.on_vehicle_state(st, parsed, now, emit)

    def _on_hello_locked(self, peer: _UDPPeerSession) -> None:
        peer.hello_done = True
        hello_body = build_s2c_hello_res(peer.session_key, order_id=0, required_id=0)
        pkt = pack_udp_packet(
            SEND_HELLO,
            CMD_UDP_HELLO,
            hello_body,
            key=peer.secret_key,
            seq_id=0,
            order_id=0,
            flags=FLAG_ENCRYPTION,
        )
        self._raw_send(peer.addr, pkt)
        print(f"[UDP] HELLO <-> {peer.addr[0]}:{peer.addr[1]} session={peer.session_key}")

    def _on_join_match_locked(self, peer: _UDPPeerSession, payload: bytes) -> None:
        req = parse_c2s_join_match_req(payload)
        user_id = int(req["user_id"])
        room_type = int(req["room_type"])
        raw_room_id = int(req["room_id"] or 0)
        service_room_id = int(req["service_room_id"] or 0)
        lookup_id = service_room_id or raw_room_id or 1

        rec = self.registry.get_match(lookup_id)
        if rec is None and raw_room_id and raw_room_id != lookup_id:
            rec = self.registry.get_match(raw_room_id)
        room_id = int(rec["room_id"]) if rec else lookup_id
        battle_id = int(rec["battle_id"]) if rec else room_id

        game_mode = int(req["game_mode"] or (rec["game_mode"] if rec else 1))
        map_id = int(req["map_id"] or (rec["map_id"] if rec else 1))

        if peer.joined and peer.room_id == room_id and peer.room_type == room_type:
            return

        # Evict any superseded UDP socket for the same user (e.g. WaitingIsland socket #1 -> BattleMatch socket #2)
        reused_player_id = 0
        if user_id:
            for existing in list(self._peers.values()):
                if existing is not peer and existing.user_id == user_id:
                    if existing.room_id == room_id and existing.player_id > 0:
                        reused_player_id = existing.player_id
                    self._remove_peer_locked(existing)

        peer.user_id = user_id
        peer.room_id = room_id
        peer.room_type = room_type
        peer.service_room_id = service_room_id
        peer.map_id = map_id
        peer.game_mode = game_mode
        peer.battle_started = (room_type != 0)
        peer.quit_sent = False

        if rec and rec.get("secret_key"):
            peer.secret_key = rec["secret_key"]

        room_list = self._rooms.setdefault(room_id, [])
        if peer not in room_list:
            if reused_player_id > 0 and all(p.player_id != reused_player_id for p in room_list):
                peer.player_id = reused_player_id
            else:
                # Solo match: never derive group mode from game_mode (Rush Hour == Solo).
                eff_group_mode = 0
                slot_idx = len(room_list) + 1
                team_idx = slot_idx if eff_group_mode == 0 else 1
                peer.player_id = ((team_idx & 0xFF) << 24) | (slot_idx & 0x00FFFFFF)
            peer.rep_id = peer.player_id
            peer.team_index = (peer.player_id >> 24) & 0xFF
            room_list.append(peer)

        now = time.monotonic()
        peer.joined = True
        peer.join_mono = now
        peer.last_time_sync_mono = now

        profile = self.registry.load_profile(room_id, user_id)
        peer.profile = profile

        room = self.world_mgr.get_or_create_room(room_id, battle_id, map_id, game_mode)
        st = room.ensure_player(user_id, peer.player_id, profile["nickname"], room_type)

        init_pos_mm = to_pos_mm(st.pos_m)
        peer.player_info = {
            "user_id": user_id,
            "player_id": peer.player_id,
            "nickname": profile["nickname"],
            "pos": init_pos_mm,
            "rot": (0, 0, 0),
            "is_bot": False,
            "physx_state": st.physx_state,
            "physx_pose": 0,
            "equipments": [],
            "team_index": getattr(peer, "team_index", 1),
            "item_on_hand": st.weapon_on_hand,
            "vehicle_id": 0,
            "seat_id": 0,
            "vehicle_data_id": 0,
            "vehicle_parachute_state": 0,
        }

        print(
            f"[UDP] JoinMatch uid={user_id} room={room_id} room_type={room_type} "
            f"map={map_id} mode={game_mode} pid={peer.player_id} seed={room.match_seed} "
            f"airline={room.airline.get('index', 0)} pos={tuple(round(x, 1) for x in st.pos_m)} "
            f"physx={st.physx_state}"
        )

        # 1. JoinMatch_Res (100) — Always 0 (EGROUPMODE_SOLO) in Solo match
        eff_group_mode = 0  # 0 = EGROUPMODE_SOLO
        eff_group_id = peer.player_id

        if room_type == 0:
            match_time_val = int(room.waiting_remaining_s(now) * 1000)
            srv_time_ms = 0
        else:
            match_time_val = 0
            room.battle_start_mono = None  # Airline clock starts when client sends first in-scene state
            srv_time_ms = 0

        self._send_reliable(
            peer,
            CMD_RUDP_JOIN_MATCH,
            build_s2c_join_match_res(
                room_id=room_id,
                group_id=eff_group_id,
                match_time=match_time_val,
                group_mode=eff_group_mode,
                server_time_ms=srv_time_ms,
                match_seed=room.match_seed,
            ),
        )

        # 2. TeamInfo (189) — NEVER send in Solo mode (eff_group_mode == 0)!
        if eff_group_mode > 0:
            team_members = [
                {
                    "user_id": p.user_id,
                    "player_id": p.player_id,
                    "team_index": idx + 1,
                    "nickname": (p.profile or {}).get("nickname", f"Player_{p.player_id}"),
                    "has_player": True,
                    "player_status": 0,
                }
                for idx, p in enumerate(room_list)
            ]
            self._send_reliable(peer, CMD_RUDP_TEAM_INFO, build_s2c_team_info(1, team_members))

        # 3. PlayerJoin_Res (101) for human peers (anchor client clock at 30.303 Hz)
        initial_tick_30hz = int((srv_time_ms * 30.30303) / 1000.0) & 0xFFFFFFFF
        for other in room_list:
            if other.player_info and other.profile:
                self._send_reliable(
                    peer,
                    CMD_RUDP_PLAYER_JOIN,
                    build_s2c_player_join_res(other.player_info, other.profile, tick_count=initial_tick_30hz),
                )
            if other is not peer and other.joined and other.room_type == room_type:
                self._send_reliable(
                    other,
                    CMD_RUDP_PLAYER_JOIN,
                    build_s2c_player_join_res(peer.player_info, peer.profile, tick_count=initial_tick_30hz),
                )

        # 4. SyncSceneInfo_Res (117)
        self._send_reliable(peer, CMD_RUDP_SYNC_SCENE_INFO, build_s2c_sync_scene_info_res([]))

        if room_type == 0:
            # BindPRI (119) for human player
            bindings = [(p.rep_id, PRI_ENTITY_PLAYER, p.player_id) for p in room_list]
            self._send_reliable(peer, CMD_RUDP_BIND_PRI, build_s2c_bind_pri_res(bindings))

            # PRI Data (500): HP=200/200 for human
            for p in room_list:
                pst = room.players.get(p.player_id)
                hp, mhp = (pst.hp, pst.max_hp) if pst else (200, 200)
                self._send_reliable(
                    peer,
                    CMD_RUDP_VAR_SYNC_PRI_DATA,
                    build_s2c_var_sync_pri_data(p.rep_id, build_player_pri_entries(hp=hp, max_hp=mhp)),
                )

            total_waiting = len(room_list)
            wait_secs = max(0, min(255, room.waiting_remaining_s(now)))
            self._send_reliable(peer, CMD_RUDP_NOTIFY_AI_INFO, build_s2c_ai_info(total_waiting, 0))
            self._send_reliable(
                peer,
                CMD_RUDP_VAR_SYNC_GRI_DATA,
                build_s2c_var_sync_gri_data([
                    (0, VAR_UINT32, total_waiting),
                    (1, VAR_UINT8, wait_secs),
                    (2, VAR_UINT8, wait_secs),
                ]),
            )
            self._send_reliable(peer, CMD_RUDP_JOIN_MATCH_FINISHED, b"")
        else:
            # Battle Match (Bermuda): Human PRI, native bots, vehicles, AliveCount GRI, SafeZone, loot.
            # The client loads the map after JoinMatch, so the airline clock is re-anchored later
            # when the battle socket shows real activity (see _note_battle_activity_locked).
            # The client is still loading Bermuda here. Entities sent now are discarded and the
            # airline clock would already be near its end when the player appears. The clock and
            # the world burst are deferred to the first in-scene PlayerState (see below).
            room.battle_start_mono = None
            peer.scene_sync_sent = False
            peer.scene_reanchored = False
            self._send_reliable(peer, CMD_RUDP_JOIN_MATCH_FINISHED, b"")

    def _trigger_battle_start_locked(self, peer: _UDPPeerSession, room: Optional[BattleRoomState] = None) -> None:
        peer.battle_started = True
        rec = self.registry.get_match(peer.room_id)
        battle_id = int(rec["battle_id"]) if rec else peer.room_id
        if room is not None:
            room.battle_triggered = True
            room.battle_start_mono = None  # Reset so Bermuda plane timer cleanly starts at 0ms!
        self._send_reliable(
            peer,
            CMD_RUDP_BATTLE_START,
            build_s2c_battle_start_res(peer.session_key, peer.room_id, battle_id),
        )
        print(f"[UDP] BattleStart uid={peer.user_id} room={peer.room_id} battle_id={battle_id}")

    def _note_battle_activity_locked(self, peer: _UDPPeerSession, cmd: int) -> None:
        """First real traffic on the battle socket = the client is in the Bermuda scene.

        The airline clock is restarted then, so a slow map load no longer leaves the plane
        sitting at the end of its path (or, if the clock was never started, stuck at the start).
        """
        seen = getattr(peer, "seen_battle_cmds", None)
        if seen is None:
            peer.seen_battle_cmds = seen = set()
        since_join = time.monotonic() - peer.join_mono
        if cmd not in seen:
            seen.add(cmd)
            print(f"[UDP] BattleRx uid={peer.user_id} cmd={cmd} +{since_join:.1f}s")
        if getattr(peer, "scene_reanchored", False):
            return
        peer.scene_reanchored = True
        room = self.world_mgr.get_or_create_room(peer.room_id, peer.room_id, peer.map_id, peer.game_mode)
        room.reanchor_flight(time.monotonic())
        st = room.players.get(peer.player_id)
        if st is not None:
            room.resync_hud(st, self._make_emitter_locked(peer.room_id, 1))
        print(f"[UDP] FlightReanchor uid={peer.user_id} after={since_join:.1f}s cmd={cmd}")

    def _on_player_state_locked(self, peer: _UDPPeerSession, payload: bytes) -> None:
        # Exact client 1001 size = 44B (PSyncedPlayerState 40B + ServerTimeOnClient 4B)
        if not peer.joined or len(payload) < 26:
            return
        parsed = parse_c2s_player_state_req(payload)
        peer.latest_state_bytes = parsed["raw_state"]
        room = self.world_mgr.get_or_create_room(peer.room_id, peer.room_id, peer.map_id, peer.game_mode)
        st = room.players.get(peer.player_id)

        # Diagnostics: report what the real client reports about itself (no guessing).
        seen = getattr(peer, "physx_seen", None)
        if seen is None:
            peer.physx_seen = seen = set()
        if parsed["physx_state"] not in seen:
            seen.add(parsed["physx_state"])
            print(
                f"[UDP] ClientPhysx uid={peer.user_id} room_type={peer.room_type} "
                f"state={parsed['physx_state']} pose={parsed['physx_pose']} "
                f"pos_m={tuple(round(v / 1000.0, 1) for v in parsed['pos'])} "
                f"since_join={time.monotonic() - peer.join_mono:.1f}s"
            )

        # Dump the client's real 1001 bytes once per socket so the layout can be verified
        # against the binary instead of guessed.
        if peer.room_type == 1 and not getattr(peer, "hex_dumped", False):
            peer.hex_dumped = True
            print(f"[UDP] Raw1001 uid={peer.user_id} len={len(payload)} hex={payload.hex()}")

        # First real in-scene state: the client has Bermuda loaded, so start the airline now
        # and flush the bot/loot/vehicle burst that was withheld at JoinMatch.
        if peer.room_type == 1 and st is not None and not peer.scene_sync_sent:
            now = time.monotonic()
            peer.scene_sync_sent = True
            peer.scene_reanchored = True
            room.reanchor_flight(now)
            st.physx_state = PHYSX_ONBOARD
            st.pos_m = list(room.plane_pos_m(now))
            room.emit_battle_initial_sync(st, now, self._make_emitter_locked(peer.room_id, 1))
            print(
                f"[UDP] SceneSync uid={peer.user_id} room={peer.room_id} "
                f"load={now - peer.join_mono:.1f}s bots={len(room.bots)} pickups={len(room.pickups)}"
            )

        if st is not None:
            room.on_player_state(st, parsed)
        room_list = self._rooms.get(peer.room_id, [])
        other_states = [p.latest_state_bytes for p in room_list if p is not peer and p.latest_state_bytes]
        if peer.room_type == 0:
            wbots = room.get_waiting_bots()
            other_states.extend([wb["raw_state"] for wb in wbots[:16]])
            rem_s = max(0, room.waiting_remaining_s())
            match_time_ms = int(rem_s * 1000)
            server_tick_30hz = int((peer.elapsed_ms() * 30.30303) / 1000.0) & 0xFFFFFFFF
            self._send_unreliable(
                peer,
                CMD_UDP_PLAYER_STATE_SYNC,
                build_s2c_player_state_res(match_time_ms, other_states[:20], server_tick_30hz),
            )
        else:
            if other_states:
                tick_ms = room.battle_elapsed_ms()
                server_tick_30hz = int((tick_ms * 30.30303) / 1000.0) & 0xFFFFFFFF
                self._send_unreliable(
                    peer,
                    CMD_UDP_PLAYER_STATE_SYNC,
                    build_s2c_player_state_res(tick_ms, other_states[:20], server_tick_30hz),
                )

    def _on_player_quit_locked(self, peer: _UDPPeerSession) -> None:
        if not peer.quit_sent:
            peer.quit_sent = True
            room = self.world_mgr.get_or_create_room(peer.room_id, peer.room_id, peer.map_id, peer.game_mode)
            st = room.players.get(peer.player_id)
            if st is not None:
                st.alive = False
            self._send_reliable(peer, CMD_RUDP_PLAYER_QUIT_RES, b"\x00")
            self._send_reliable(peer, CMD_RUDP_MATCH_END, b"")
            print(f"[UDP] PlayerQuit uid={peer.user_id} room={peer.room_id}")
