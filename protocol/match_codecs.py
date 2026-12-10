"""Exact Free Fire 1.16.0 Binary RUDP / UDP Match Codecs.

Every message ID, struct field order, integer width, and replication pool
encoding in this file is derived directly from FF 1.16.0 libil2cpp.so and
global-metadata.dat.
"""

from __future__ import annotations

import math
import struct
from typing import Any, Dict, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Reserved & Match UDP Command IDs (message.MatchUDPMessageID)
# ---------------------------------------------------------------------------

CMD_UDP_HELLO = 1
# Wire size of message.PSyncedPlayerState (see PSyncedPlayerState::UnSerialize).
PSYNCED_PLAYER_STATE_SIZE = 26

CMD_UDP_ACK = 2
CMD_UDP_PING = 3
CMD_UDP_BYEBYE = 4
CMD_UDP_LONGTIMENOSEE = 5

CMD_RUDP_JOIN_MATCH = 100
CMD_RUDP_PLAYER_JOIN = 101
CMD_RUDP_PLAYER_QUIT = 102
CMD_RUDP_AI_JOIN = 103
CMD_RUDP_MATCH_END = 104
CMD_RUDP_START_FIRE = 105
CMD_RUDP_STOP_FIRE = 106
CMD_RUDP_TAKE_DAMAGE = 107
CMD_RUDP_DEAD = 108
CMD_RUDP_CHANGE_INVENTORY_ON_HAND = 109
CMD_RUDP_OPEN_DOOR = 110
CMD_RUDP_BATTLE_START = 111
CMD_RUDP_PICKUP_INVENTORY = 112
CMD_RUDP_DROP_INVENTORY = 113
CMD_RUDP_USE_INVENTORY = 114
CMD_RUDP_ADD_PICKUP = 115
CMD_RUDP_DEL_PICKUP = 116
CMD_RUDP_SYNC_SCENE_INFO = 117
CMD_RUDP_SAFE_ZONE_CHANGE = 118
CMD_RUDP_BIND_PRI = 119
CMD_RUDP_EQUIP = 120
CMD_RUDP_UNEQUIP = 121
CMD_RUDP_EQUIPMENT_CHANGED = 122
CMD_RUDP_EQUIP_ATTACHMENT = 123
CMD_RUDP_UNEQUIP_ATTACHMENT = 124
CMD_RUDP_ATTACHMENT_CHANGED = 125
CMD_RUDP_GETON_VEHICLE = 126
CMD_RUDP_GETOFF_VEHICLE = 127
CMD_RUDP_VEHICLE_TAKE_DAMAGE = 128
CMD_RUDP_VEHICLE_DEAD = 129
CMD_RUDP_FORCE_SYNC_VEHICLE_STATE = 130
CMD_RUDP_JOIN_MATCH_FINISHED = 131
CMD_RUDP_TRYUSE_INVENTORY = 132
CMD_RUDP_CANCELUSE_INVENTORY = 133
CMD_RUDP_START_RELOAD = 134
CMD_RUDP_STOP_RELOAD = 135
CMD_RUDP_SYNC_PLAYERS_VISIBILITY = 136
CMD_RUDP_SYNC_VEHICLES_VISIBILITY = 137
CMD_RUDP_READY_FIRE = 138
CMD_RUDP_START_SNIPER = 139
CMD_RUDP_STOP_SNIPER = 140
CMD_RUDP_KNOCK_DOWN = 141
CMD_RUDP_KNOCK_REVIVE = 142
CMD_RUDP_START_RESCURE = 143
CMD_RUDP_STOP_RESCURE = 144
CMD_RUDP_SYNC_SCENEPICKUP_INFO = 145
CMD_RUDP_FORCE_SYNC_PLAYER_STATE = 146
CMD_RUDP_INIT_VEHICLE_STATE = 147
CMD_RUDP_MAPMARK_CHANGED = 148
CMD_RUDP_SWITCH_OBSERVE = 149
CMD_RUDP_NOTIFY_AI_INFO = 150
CMD_RUDP_AIRDROP_START = 151
CMD_RUDP_BOMB = 152
CMD_RUDP_HITPROTECTION = 153
CMD_RUDP_PROJECTILE_STATE_SYNC = 154
CMD_RUDP_PROJECTILE_THROW = 155
CMD_RUDP_PROJECTILE_EXPLODE = 156
CMD_RUDP_START_GRENADE = 157
CMD_RUDP_STOP_GRENADE = 158
CMD_RUDP_CUSTOM_ANIMATION = 159
CMD_RUDP_UAV_REVEAL_PLAYERS = 160
CMD_RUDP_UAV_TAKE_DAMAGE = 161
CMD_RUDP_UAV_DEAD = 162
CMD_RUDP_SHOW_DAMAGE = 163
CMD_RUDP_VEHICLE_EXPLODE = 164
CMD_RUDP_AIRDROP_INWATER = 165
CMD_RUDP_SWITCH_ATTACHMENT = 166
CMD_RUDP_SYNC_DYNAMIC_CONTAINER_INFO = 167
CMD_RUDP_SYNC_INVENTORY_INFO = 168
CMD_RUDP_SYNC_OTHER_ATTACHMENT_INFO = 169
CMD_RUDP_SYNC_REGION_ACTIVITIES = 170
CMD_RUDP_PLAYER_QUIT_REQ = 185
CMD_RUDP_PLAYER_QUIT_RES = 186
CMD_RUDP_START_CLIMB = 187
CMD_RUDP_VEHICLE_CHANGE_PARACHUTE = 188
CMD_RUDP_TEAM_INFO = 189

CMD_RUDP_VAR_SYNC_PRI_DATA = 500
CMD_RUDP_VAR_SYNC_GRI_DATA = 501

CMD_UDP_SYNC_SERVER_TIME = 1000
CMD_UDP_PLAYER_STATE_SYNC = 1001
CMD_UDP_VEHICLE_STATE_SYNC = 1002
CMD_UDP_AIRDROP_STATE_SYNC = 1003
CMD_UDP_SYNC_AI_MOVE = 1004
CMD_UDP_UAV_STATE_SYNC = 1005
CMD_UDP_SYNC_AI_SKILL = 1006
CMD_UDP_PASSENGER_STATE_SYNC = 1007
CMD_UDP_WEAPON_AMMO_IN_CLIP_SYNC = 1008


# BindPRI EntityType dispatch indices verified in HPbsWkX::F jPBmQ (0x39ad7c)
PRI_ENTITY_PLAYER = 1
PRI_ENTITY_DOOR = 2
PRI_ENTITY_VEHICLE = 3
PRI_ENTITY_AI_BOT = 4
PRI_ENTITY_UAV = 5

# Exact Free Fire 1.16.0 message.EPlayerPhysXState (Type 3569)
PHYSX_NORMAL = 0       # EPHYSXSTATE_WALKING
PHYSX_FALLING = 1      # EPHYSXSTATE_FALLING
PHYSX_PARACHUTE = 2    # EPHYSXSTATE_PARACHUTING
PHYSX_ONBOARD = 3      # EPHYSXSTATE_ONBOARD
PHYSX_SKYDIVE = 4      # EPHYSXSTATE_SKYDIVING
PHYSX_HITFLY = 5       # EPHYSXSTATE_HITFLY
PHYSX_SWIMMING = 6     # EPHYSXSTATE_SWIMMING
PHYSX_DRIVE = 0        # In vehicle, physx is normal, vehicle_id tracks state
PHYSX_DEAD = 10        # Server-internal death marker (never clashes with client physx)

# message.EAIType
AI_TYPE_NULL = 0
AI_TYPE_BOT = 1

# ReplicationDataPool var types (GCommon.ReplicationDataPool::SyncReplicationData)
VAR_INT8 = 0
VAR_UINT8 = 1
VAR_INT16 = 2
VAR_UINT16 = 3
VAR_INT32 = 4
VAR_UINT32 = 5
VAR_BOOL = 6
VAR_FLOAT = 7
VAR_UINT64 = 8
VAR_INT64 = 9

_VAR_STRUCTS = {
    VAR_INT8: "<b",
    VAR_UINT8: "<B",
    VAR_INT16: "<h",
    VAR_UINT16: "<H",
    VAR_INT32: "<i",
    VAR_UINT32: "<I",
    VAR_BOOL: "<B",
    VAR_FLOAT: "<f",
    VAR_UINT64: "<Q",
    VAR_INT64: "<q",
}


# ---------------------------------------------------------------------------
# Basic Primitives
# ---------------------------------------------------------------------------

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


def to_pos_mm(pos_m: Sequence[float]) -> Tuple[int, int, int]:
    """Convert Unity world meters (x, y, z) to PVector3IntPos millimeters (*1000)."""
    return (
        int(round(pos_m[0] * 1000.0)),
        int(round(pos_m[1] * 1000.0)),
        int(round(pos_m[2] * 1000.0)),
    )


def _i16(v: float) -> int:
    iv = int(round(v))
    if iv < -32768:
        return -32768
    if iv > 32767:
        return 32767
    return iv


def from_pos_mm(pos_mm: Sequence[int]) -> Tuple[float, float, float]:
    return (pos_mm[0] / 1000.0, pos_mm[1] / 1000.0, pos_mm[2] / 1000.0)


def _encode_var_pool(entries: Sequence[Tuple[int, int, Any]]) -> bytes:
    body = bytearray()
    for var_id, var_type, value in entries:
        fmt = _VAR_STRUCTS[var_type]
        if var_type == VAR_BOOL:
            val = 1 if value else 0
        elif var_type == VAR_FLOAT:
            val = float(value)
        else:
            val = int(value)
        # Client GCommon.ReplicationDataPool::SyncReplicationData (VA 0x16206d4):
        # 1st byte is VarType (r7 <= 9 switch table), 2nd byte is VarID (r6)
        body.extend(struct.pack("<BB", var_type & 0xFF, var_id & 0xFF))
        body.extend(struct.pack(fmt, val))
    # SyncReplicationData reads entries until the reader is exhausted (the loop compares the
    # 64-bit read position against the buffer length at 0x1620694). The old u16 byte-length
    # prefix was consumed as a bogus (type, id) pair and every value after it was garbage,
    # which froze the lobby countdown at its initial 0:36 and left the alive count at 0.
    return bytes(body)


def build_s2c_var_sync_pri_data(rep_entity_id: int, entries: Sequence[Tuple[int, int, Any]]) -> bytes:
    """cmd=500 S2C_RUDP_VarSync_PRI_Data: RepEntityID(u32) + SyncReplicationData pool."""
    return struct.pack("<I", rep_entity_id & 0xFFFFFFFF) + _encode_var_pool(entries)


def build_s2c_var_sync_gri_data(entries: Sequence[Tuple[int, int, Any]]) -> bytes:
    """cmd=501 S2C_RUDP_VarSync_GRI_Data: SyncReplicationData pool (var 0:u8 AliveCount)."""
    return _encode_var_pool(entries)


def build_player_pri_entries(
    hp: int = 200,
    max_hp: int = 200,
    cur_ep: int = 0,
    max_ep: int = 100,
    status: int = 0,
    is_sighting: int = 0,
    kill_count: int = 0,
) -> List[Tuple[int, int, Any]]:
    # Var ids follow message.EPlayerReplicationInfo: 0 CUR_HP, 1 MAX_HP, 6 CUR_EP,
    # 7 MAX_EP, 8 STATUS, 9 SIGHTING_ID, 10 KILL_COUNT. Values are sent as 32-bit so a
    # typed getter on the client reads them instead of returning 0 for a narrower size.
    return [
        (0, VAR_UINT32, max(0, int(hp)) & 0xFFFFFFFF),
        (1, VAR_UINT32, max(1, int(max_hp)) & 0xFFFFFFFF),
        (6, VAR_UINT32, max(0, int(cur_ep)) & 0xFFFFFFFF),
        (7, VAR_UINT32, max(0, int(max_ep)) & 0xFFFFFFFF),
        (8, VAR_UINT32, int(status) & 0xFFFFFFFF),
        (9, VAR_UINT32, int(is_sighting) & 0xFFFFFFFF),
        (10, VAR_UINT32, max(0, int(kill_count)) & 0xFFFFFFFF),
    ]


def build_ai_pri_entries(hp: int = 100, max_hp: int = 100) -> List[Tuple[int, int, Any]]:
    return [
        (0, VAR_UINT32, max(0, int(hp)) & 0xFFFFFFFF),
        (1, VAR_UINT32, max(1, int(max_hp)) & 0xFFFFFFFF),
    ]


def build_vehicle_pri_entries(
    hp: int = 400,
    max_hp: int = 400,
    is_dead: bool = False,
    shape: int = 0,
    parachute_state: int = 0,
) -> List[Tuple[int, int, Any]]:
    return [
        (0, VAR_UINT16, max(0, min(65535, int(hp)))),
        (1, VAR_UINT16, max(1, min(65535, int(max_hp)))),
        (2, VAR_BOOL, bool(is_dead)),
        (3, VAR_UINT8, int(shape) & 0xFF),
        (4, VAR_UINT8, int(parachute_state) & 0xFF),
    ]


def build_door_pri_entries(is_opened: bool = False) -> List[Tuple[int, int, Any]]:
    return [(0, VAR_BOOL, bool(is_opened))]


# ---------------------------------------------------------------------------
# Match Join, Start, Players & Bots
# ---------------------------------------------------------------------------

def build_s2c_hello_res(session_key: str, order_id: int = 0, required_id: int = 0) -> bytes:
    return pack_str(session_key) + struct.pack("<HH", order_id & 0xFFFF, required_id & 0xFFFF)


def build_udp_ack(ack_seq: int, ack_bits: int) -> bytes:
    return struct.pack("<HI", ack_seq & 0xFFFF, ack_bits & 0xFFFFFFFF)


def build_s2c_ping_res(send_tick_ms: int) -> bytes:
    return struct.pack("<I", send_tick_ms & 0xFFFFFFFF)


def build_s2c_sync_server_time_req(server_game_tick_ms: int) -> bytes:
    return struct.pack("<I", server_game_tick_ms & 0xFFFFFFFF)


def parse_c2s_join_match_req(payload: bytes) -> dict:
    user_id, room_id, room_type, game_mode, service_room_id = struct.unpack_from("<QQBBQ", payload, 0)
    off = struct.calcsize("<QQBBQ")
    token, off = unpack_str(payload, off)
    map_id, is_reconnect, role = struct.unpack_from("<IBB", payload, off)
    return {
        "user_id": user_id,
        "room_id": room_id,
        "room_type": room_type,
        "game_mode": game_mode,
        "service_room_id": service_room_id,
        "token": token,
        "map_id": map_id,
        "is_reconnect": bool(is_reconnect),
        "role": role,
    }


def build_s2c_join_match_res(
    room_id: int,
    group_id: int = 1,
    match_time: int = 35,
    group_mode: int = 1,
    server_time_ms: int = 100,
    match_seed: int = 12345,
    reason: int = 0,
) -> bytes:
    return struct.pack(
        "<IQQiBIH",
        reason & 0xFFFFFFFF,
        room_id & 0xFFFFFFFFFFFFFFFF,
        group_id & 0xFFFFFFFFFFFFFFFF,
        int(match_time),
        group_mode & 0xFF,
        server_time_ms & 0xFFFFFFFF,
        match_seed & 0xFFFF,
    )


def build_s2c_battle_start_res(key: str, room_id: int, battle_id: int) -> bytes:
    return pack_str(key) + struct.pack("<QQ", room_id & 0xFFFFFFFFFFFFFFFF, battle_id & 0xFFFFFFFFFFFFFFFF)


def build_s2c_team_info(team_id: int, members: List[dict]) -> bytes:
    out = bytearray(struct.pack("<Bi", team_id & 0xFF, len(members)))
    for m in members:
        out.extend(
            struct.pack(
                "<QIB",
                int(m["user_id"]) & 0xFFFFFFFFFFFFFFFF,
                int(m["player_id"]) & 0xFFFFFFFF,
                int(m.get("team_index", 0)) & 0xFF,
            )
        )
        out.extend(pack_str(m.get("nickname", "Player")))
        out.extend(
            struct.pack(
                "<BhhBB",
                1 if m.get("has_mark") else 0,
                int(m.get("mark_x", 0)),
                int(m.get("mark_y", 0)),
                1 if m.get("has_player", True) else 0,
                int(m.get("player_status", 0)) & 0xFF,
            )
        )
    return bytes(out)


def build_s2c_player_join_res(player: dict, profile: dict, tick_count: int = 100) -> bytes:
    px, py, pz = player.get("pos", (0, 21600, 0))
    rx, ry, rz = player.get("rot", (0, 0, 0))
    equips = player.get("equipments", [])

    out = bytearray(struct.pack("<QI", int(player["user_id"]), int(player["player_id"])))
    out.extend(pack_str(player.get("nickname", "Player")))
    out.extend(
        struct.pack(
            "<iiihhh",
            int(px),
            int(py),
            int(pz),
            _i16(rx),
            _i16(ry),
            _i16(rz),
        )
    )
    out.extend(
        struct.pack(
            "<BBBi",
            1 if player.get("is_bot") else 0,
            int(player.get("physx_state", 0)) & 0xFF,
            int(player.get("physx_pose", 0)) & 0xFF,
            len(equips),
        )
    )
    for eq in equips:
        out.extend(
            struct.pack(
                "<BII",
                int(eq.get("slot_id", 0)) & 0xFF,
                int(eq.get("data_id", 0)) & 0xFFFFFFFF,
                int(eq.get("unique_id", 0)) & 0xFFFFFFFF,
            )
        )
    out.extend(
        struct.pack(
            "<BIIBHB",
            int(player.get("team_index", 0)) & 0xFF,
            int(player.get("item_on_hand", 0)) & 0xFFFFFFFF,
            int(player.get("vehicle_id", 0)) & 0xFFFFFFFF,
            int(player.get("seat_id", 0)) & 0xFF,
            int(player.get("vehicle_data_id", 0)) & 0xFFFF,
            int(player.get("vehicle_parachute_state", 0)) & 0xFF,
        )
    )
    out.extend(struct.pack("<I", tick_count & 0xFFFFFFFF))

    clothes = [int(c) for c in (profile.get("clothes") or [])]
    skills = [int(s) for s in (profile.get("skills") or [])]
    slots = [int(s) for s in (profile.get("slots") or [])]
    out.extend(
        struct.pack(
            "<III",
            int(profile.get("avatar_id", 102000004)) & 0xFFFFFFFF,
            int(profile.get("skin_color", 1)) & 0xFFFFFFFF,
            len(clothes),
        )
    )
    for c in clothes:
        out.extend(struct.pack("<I", c & 0xFFFFFFFF))
    out.extend(struct.pack("<i", len(skills)))
    for s in skills:
        out.extend(struct.pack("<I", s & 0xFFFFFFFF))
    out.extend(
        struct.pack(
            "<II",
            int(profile.get("banner_id", 901000001)) & 0xFFFFFFFF,
            int(profile.get("head_pic", 902000004)) & 0xFFFFFFFF,
        )
    )
    out.extend(pack_str(profile.get("clan_name", "")))
    out.extend(
        struct.pack(
            "<IIIi",
            int(profile.get("season_rank", 101)) & 0xFFFFFFFF,
            int(profile.get("level", 1)) & 0xFFFFFFFF,
            int(profile.get("skateboard_id", 0)) & 0xFFFFFFFF,
            len(slots),
        )
    )
    for sl in slots:
        out.extend(struct.pack("<I", sl & 0xFFFFFFFF))
    return bytes(out)


def build_s2c_ai_info(player_count: int = 1, bot_count: int = 0) -> bytes:
    return struct.pack("<BB", player_count & 0xFF, bot_count & 0xFF)


def build_s2c_ai_join_res(
    player_id: int,
    nickname: str,
    pos_mm: Tuple[int, int, int],
    rot_x100: Tuple[int, int, int] = (0, 0, 0),
    ai_type: int = AI_TYPE_BOT,
    physx_state: int = PHYSX_NORMAL,
    team_index: int = 0,
    tick_count: int = 100,
) -> bytes:
    """cmd=103 S2C_RUDP_AIJoin_Res."""
    out = bytearray(struct.pack("<I", player_id & 0xFFFFFFFF))
    out.extend(pack_str(nickname))
    out.extend(
        struct.pack(
            "<iiihhhBBBI",
            int(pos_mm[0]),
            int(pos_mm[1]),
            int(pos_mm[2]),
            _i16(rot_x100[0]),
            _i16(rot_x100[1]),
            _i16(rot_x100[2]),
            ai_type & 0xFF,
            physx_state & 0xFF,
            team_index & 0xFF,
            tick_count & 0xFFFFFFFF,
        )
    )
    return bytes(out)


def build_s2c_bind_pri_res(bindings: Sequence[Tuple[int, int, int]]) -> bytes:
    """cmd=119 S2C_RUDP_BindPRI_Res: (RepID, EntityType[1..5], EntityGameID)."""
    out = bytearray(struct.pack("<i", len(bindings)))
    for rep_id, entity_tag, entity_game_id in bindings:
        out.extend(struct.pack("<IBI", rep_id & 0xFFFFFFFF, entity_tag & 0xFF, entity_game_id & 0xFFFFFFFF))
    return bytes(out)


# ---------------------------------------------------------------------------
# Player Movement & Plane State
# ---------------------------------------------------------------------------

def parse_c2s_player_state_req(payload: bytes) -> dict:
    """cmd=1001 C2S_UDP_PlayerState_Req: exact 44B = PSyncedPlayerState(40B) + ServerTimeOnClient(4B)."""
    # Layout taken from message.PSyncedPlayerState::UnSerialize (0x194ed88): it reads
    # ReadUInt32, then FOUR int32 values, then two ReadByte values, then another int32.
    # i.e. payload = id(u32) | x,y,z (int32 mm) | rot (int32) | physx_state(u8) |
    # physx_pose(u8) | ... . Reading physx at 34 (nine shorts after pos) returned random
    # bytes, which broke every grounded/state check.
    if len(payload) < 26:
        raise ValueError(f"Short PlayerState_Req payload: {len(payload)}")
    player_id, px, py, pz, rot_raw = struct.unpack_from("<Iiiii", payload, 0)
    physx_state = payload[20]
    physx_pose = payload[21]
    client_server_time = struct.unpack_from("<I", payload, len(payload) - 4)[0]
    return {
        "player_id": player_id,
        "pos": (px, py, pz),
        "rot": (0, rot_raw, 0),
        "target_dir": (0, 0, 0),
        "vel": (0, 0, 0),
        "physx_state": physx_state,
        "physx_pose": physx_pose,
        "aim_rot": (0, 0),
        "server_time": client_server_time,
        "raw_state": payload[:40],
    }


def build_s2c_player_state_res(match_time_ms: int, states: Sequence[bytes], tick_count: int) -> bytes:
    """cmd=1001 S2C_UDP_PlayerState_Res."""
    out = bytearray(struct.pack("<ii", int(match_time_ms), len(states)))
    for raw_state in states:
        out.extend(raw_state[:PSYNCED_PLAYER_STATE_SIZE])
    out.extend(struct.pack("<I", tick_count & 0xFFFFFFFF))
    return bytes(out)


def pack_player_state_raw(
    player_id: int,
    pos_mm: Tuple[int, int, int],
    rot_deg: float = 0.0,
    vel_mps: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    physx_state: int = 0,
    physx_pose: int = 0,
    aim_rot: Tuple[int, int] = (0, 0),
) -> bytes:
    """26B PSyncedPlayerState, matching message.PSyncedPlayerState::UnSerialize.

    That method reads exactly: ReadUInt32 (id), four int32 (x, y, z, rot), two ReadByte
    (physx_state, physx_pose) and one int32 -> 26 bytes. The previous 40-byte packing put
    extra shorts in the middle, so every bot after the first in a state bundle was parsed
    from the wrong offset and teleported around the map.
    """
    rot_deg = ((float(rot_deg) + 180.0) % 360.0) - 180.0
    return struct.pack(
        "<IiiiiBBi",
        int(player_id) & 0xFFFFFFFF,
        int(pos_mm[0]),
        int(pos_mm[1]),
        int(pos_mm[2]),
        int(round(rot_deg * 100.0)),
        int(physx_state) & 0xFF,
        int(physx_pose) & 0xFF,
        int(aim_rot[1]) if aim_rot else 0,
    )


def build_bot_profile(player_id: int, nickname: str, is_female: bool = False) -> dict:
    """Generate authentic FF 1.16.0 PProfileData for bots so PlayerJoin creates native player pawns without model errors."""
    if is_female:
        avatar_id = 102000005  # Eve
        clothes = [201000002, 202000002, 203000002, 204000002]
        head_pic = 902000005
    else:
        avatar_id = 102000004  # Adam
        clothes = [201000001, 202000001, 203000001, 204000001]
        head_pic = 902000004
    return {
        "avatar_id": avatar_id,
        "skin_color": 1,
        "clothes": clothes,
        "skills": [],
        "banner_id": 901000001,
        "head_pic": head_pic,
        "clan_name": "",
        "season_rank": 101,
        "level": 12,
        "skateboard_id": 0,
        "slots": [],
        "nickname": str(nickname or f"Player_{player_id}"),
    }


def build_s2c_force_sync_player_state_res(
    player_id: int,
    pos_mm: Tuple[int, int, int],
    vel_x100: Tuple[int, int, int] = (0, 0, 0),
    physx_state: int = PHYSX_SKYDIVE,
    physx_pose: int = 0,
) -> bytes:
    """cmd=146 S2C_RUDP_ForceSyncPlayerState_Res."""
    return struct.pack(
        "<IiiihhhBB",
        player_id & 0xFFFFFFFF,
        int(pos_mm[0]),
        int(pos_mm[1]),
        int(pos_mm[2]),
        _i16(vel_x100[0]),
        _i16(vel_x100[1]),
        _i16(vel_x100[2]),
        physx_state & 0xFF,
        physx_pose & 0xFF,
    )


def build_s2c_safe_zone_changed(
    stage_id: int = 0,
    outer_center_mm: Tuple[int, int] = (200000, 0),
    outer_radius_x100: int = 120000,
    inner_center_mm: Tuple[int, int] = (200000, 0),
    inner_radius_x100: int = 70000,
    time_span_type: int = 0,
    start_time_ms: int = 45000,
    end_time_ms: int = 165000,
) -> bytes:
    """cmd=118 S2C_RUDP_SafeZone_Changed."""
    return struct.pack(
        "<BiiIiiIBII",
        stage_id & 0xFF,
        int(outer_center_mm[0]),
        int(outer_center_mm[1]),
        outer_radius_x100 & 0xFFFFFFFF,
        int(inner_center_mm[0]),
        int(inner_center_mm[1]),
        inner_radius_x100 & 0xFFFFFFFF,
        time_span_type & 0xFF,
        start_time_ms & 0xFFFFFFFF,
        end_time_ms & 0xFFFFFFFF,
    )


# ---------------------------------------------------------------------------
# Map Scene, Pickups, Containers, Inventory & Equipment
# ---------------------------------------------------------------------------

def build_s2c_sync_scene_info_res(spawns: Optional[Sequence[Tuple[int, int, int]]] = None) -> bytes:
    items = spawns or []
    out = bytearray(struct.pack("<i", len(items)))
    for spawn_id, obj_type, data_id in items:
        out.extend(struct.pack("<BBH", spawn_id & 0xFF, obj_type & 0xFF, data_id & 0xFFFF))
    return bytes(out)


def build_s2c_sync_scene_pickup_info_res(items: Sequence[Tuple[int, int, int, int, int]]) -> bytes:
    """cmd=145: list of (unique_id:u16, data_id:u16, count:u8, container_obj_id:u16, container_type:u8)."""
    out = bytearray(struct.pack("<i", len(items)))
    for uid, data_id, cnt, cont_id, cont_type in items:
        out.extend(
            struct.pack(
                "<HHBHB",
                uid & 0xFFFF,
                data_id & 0xFFFF,
                cnt & 0xFF,
                cont_id & 0xFFFF,
                cont_type & 0xFF,
            )
        )
    return bytes(out)


def build_s2c_sync_dynamic_container_info_res(
    containers: Sequence[Tuple[int, Tuple[int, int, int], int, int]],
) -> bytes:
    """cmd=167: list of (container_obj_id:u16, pos_mm, visual_type:u8, killer_id:u32)."""
    out = bytearray(struct.pack("<i", len(containers)))
    for cid, pos_mm, vtype, killer_id in containers:
        out.extend(
            struct.pack(
                "<HiiiBI",
                cid & 0xFFFF,
                int(pos_mm[0]),
                int(pos_mm[1]),
                int(pos_mm[2]),
                vtype & 0xFF,
                killer_id & 0xFFFFFFFF,
            )
        )
    return bytes(out)


def pack_pickup_inventory(
    unique_id: int,
    data_id: int,
    count: int,
    container_obj_id: int = 0,
    container_type: int = 0,
) -> bytes:
    return struct.pack(
        "<IIIHB",
        unique_id & 0xFFFFFFFF,
        data_id & 0xFFFFFFFF,
        count & 0xFFFFFFFF,
        container_obj_id & 0xFFFF,
        container_type & 0xFF,
    )


def build_s2c_add_pickup_res(
    unique_id: int,
    data_id: int,
    count: int,
    pos_mm: Tuple[int, int, int],
    pickup_type: int = 0,
    container_obj_id: int = 0,
    container_type: int = 0,
) -> bytes:
    """cmd=115 S2C_RUDP_AddPickup_Res."""
    return pack_pickup_inventory(unique_id, data_id, count, container_obj_id, container_type) + struct.pack(
        "<iiiB", int(pos_mm[0]), int(pos_mm[1]), int(pos_mm[2]), pickup_type & 0xFF
    )


def build_s2c_del_pickup_res(
    unique_id: int,
    data_id: int = 0,
    count: int = 0,
    container_obj_id: int = 0,
    container_type: int = 0,
) -> bytes:
    """cmd=116 S2C_RUDP_DelPickup_Res."""
    return pack_pickup_inventory(unique_id, data_id, count, container_obj_id, container_type)


def parse_c2s_pickup_inventory_req(payload: bytes) -> Tuple[int, int]:
    if len(payload) < 8:
        raise ValueError("Short PickUpInventory_Req")
    return struct.unpack_from("<II", payload, 0)


def build_s2c_pickup_inventory_res(
    player_id: int, unique_id: int, data_id: int, count: int, runtime_value: int = 0
) -> bytes:
    return struct.pack(
        "<IIIII",
        player_id & 0xFFFFFFFF,
        unique_id & 0xFFFFFFFF,
        data_id & 0xFFFFFFFF,
        count & 0xFFFFFFFF,
        runtime_value & 0xFFFFFFFF,
    )


def parse_c2s_drop_inventory_req(payload: bytes) -> Tuple[int, int]:
    if len(payload) < 8:
        raise ValueError("Short DropInventory_Req")
    return struct.unpack_from("<II", payload, 0)


def build_s2c_drop_inventory_res(unique_id: int, count: int, reason: int = 0) -> bytes:
    return struct.pack("<IIB", unique_id & 0xFFFFFFFF, count & 0xFFFFFFFF, reason & 0xFF)


def parse_c2s_use_inventory_req(payload: bytes) -> Tuple[int, int, int]:
    if len(payload) < 12:
        raise ValueError("Short UseInventory_Req")
    return struct.unpack_from("<III", payload, 0)


def build_s2c_use_inventory_res(unique_id: int, count: int, param: int = 0) -> bytes:
    return struct.pack("<III", unique_id & 0xFFFFFFFF, count & 0xFFFFFFFF, param & 0xFFFFFFFF)


def parse_c2s_change_inventory_on_hand_req(payload: bytes) -> Tuple[int, int]:
    if len(payload) < 8:
        raise ValueError("Short ChangeInventoryOnHand_Req")
    return struct.unpack_from("<II", payload, 0)


def build_s2c_change_inventory_on_hand_res(player_id: int, unique_id: int) -> bytes:
    return struct.pack("<II", player_id & 0xFFFFFFFF, unique_id & 0xFFFFFFFF)


def parse_c2s_equip_req(payload: bytes) -> Tuple[int, int]:
    if len(payload) < 5:
        raise ValueError("Short Equip_Req")
    return struct.unpack_from("<BI", payload, 0)


def build_s2c_equipment_changed_res(
    player_id: int,
    slot_id: int,
    old_unique_id: int,
    new_unique_id: int,
    changed_data_id: int,
    runtime_value: int = 0,
) -> bytes:
    return struct.pack(
        "<IBIIII",
        player_id & 0xFFFFFFFF,
        slot_id & 0xFF,
        old_unique_id & 0xFFFFFFFF,
        new_unique_id & 0xFFFFFFFF,
        changed_data_id & 0xFFFFFFFF,
        runtime_value & 0xFFFFFFFF,
    )


# ---------------------------------------------------------------------------
# Combat, Fire, Reload, Damage, Death
# ---------------------------------------------------------------------------

def parse_c2s_start_fire_req(payload: bytes) -> Tuple[int, int, int]:
    return struct.unpack_from("<III", payload, 0)


def build_s2c_start_fire_res(player_id: int, state: int = 1) -> bytes:
    return struct.pack("<IB", player_id & 0xFFFFFFFF, state & 0xFF)


def parse_c2s_stop_fire_req(payload: bytes) -> Tuple[int, int, int, int]:
    return struct.unpack_from("<IIBI", payload, 0)


def build_s2c_stop_fire_res(player_id: int) -> bytes:
    return struct.pack("<I", player_id & 0xFFFFFFFF)


def parse_c2s_start_reload_req(payload: bytes) -> Tuple[int, int]:
    return struct.unpack_from("<IB", payload, 0)


def build_s2c_start_reload_res(player_id: int, reload_speed: int = 100) -> bytes:
    return struct.pack("<IB", player_id & 0xFFFFFFFF, reload_speed & 0xFF)


def build_s2c_stop_reload_res(player_id: int) -> bytes:
    return struct.pack("<I", player_id & 0xFFFFFFFF)


def parse_c2s_take_damage_req(payload: bytes) -> dict:
    """cmd=107 C2S_RUDP_TakeDamage_Req."""
    if len(payload) < 19:
        raise ValueError(f"Short TakeDamage_Req payload: {len(payload)}")
    target_id, dmg, damager_id, weapon_id, hit_part, tick = struct.unpack_from("<IHIiBI", payload, 0)
    return {
        "target_id": target_id,
        "damage": dmg,
        "damager_id": damager_id,
        "weapon_id": weapon_id,
        "hit_part": hit_part,
        "tick": tick,
    }


def build_s2c_take_damage_res(damager_id: int, damage_value: int, weapon_id: int) -> bytes:
    return struct.pack("<IHi", damager_id & 0xFFFFFFFF, damage_value & 0xFFFF, int(weapon_id))


def build_s2c_show_damage_res(
    damager_id: int, derived_id: int, damage_value: int, body_part: int, weapon_id: int
) -> bytes:
    return struct.pack(
        "<IIHIi",
        damager_id & 0xFFFFFFFF,
        derived_id & 0xFFFFFFFF,
        damage_value & 0xFFFF,
        body_part & 0xFFFFFFFF,
        int(weapon_id),
    )


def build_s2c_dead_res(
    player_id: int,
    killer_id: int,
    weapon_id: int,
    hit_part: int,
    drops: Sequence[Tuple[int, int, int, int, int]],
    drop_pos_mm: Tuple[int, int, int],
    observe_id: int = 0,
    drop_type: int = 0,
) -> bytes:
    out = bytearray(
        struct.pack(
            "<IIiBi",
            player_id & 0xFFFFFFFF,
            killer_id & 0xFFFFFFFF,
            int(weapon_id),
            hit_part & 0xFF,
            len(drops),
        )
    )
    for uid, data_id, cnt, cont_id, cont_type in drops:
        out.extend(pack_pickup_inventory(uid, data_id, cnt, cont_id, cont_type))
    out.extend(
        struct.pack(
            "<iiiIB",
            int(drop_pos_mm[0]),
            int(drop_pos_mm[1]),
            int(drop_pos_mm[2]),
            observe_id & 0xFFFFFFFF,
            drop_type & 0xFF,
        )
    )
    return bytes(out)


# ---------------------------------------------------------------------------
# Doors, Vehicles & Native AI Pawns
# ---------------------------------------------------------------------------

def parse_c2s_open_door_req(payload: bytes) -> Tuple[int, bool]:
    obj_id, is_open = struct.unpack_from("<HB", payload, 0)
    return obj_id, bool(is_open)


def build_s2c_open_door_res(obj_id: int, is_open: bool) -> bytes:
    return struct.pack("<HB", obj_id & 0xFFFF, 1 if is_open else 0)


def build_s2c_init_vehicle_state_res(vehicles: Sequence[dict]) -> bytes:
    """cmd=147 S2C_RUDP_InitVehicleState_Res: count(i32) + PVehicleInfo entries."""
    out = bytearray(struct.pack("<i", len(vehicles)))
    for v in vehicles:
        px, py, pz = v["pos_mm"]
        rx, ry, rz, rw = v.get("rot_q", (0, 0, 0, 1000))
        seats = v.get("seats", [])
        out.extend(
            struct.pack(
                "<HiiihhhhBi",
                int(v["vehicle_id"]) & 0xFFFF,
                int(px),
                int(py),
                int(pz),
                int(rx),
                int(ry),
                int(rz),
                int(rw),
                1 if v.get("is_dead") else 0,
                len(seats),
            )
        )
        for seat_player_id, seat_idx in seats:
            out.extend(struct.pack("<IB", int(seat_player_id) & 0xFFFFFFFF, int(seat_idx) & 0xFF))
    return bytes(out)


def parse_c2s_get_on_vehicle_req(payload: bytes) -> Tuple[int, bool]:
    vid, as_driver = struct.unpack_from("<HB", payload, 0)
    return vid, bool(as_driver)


def build_s2c_get_on_vehicle_res(vehicle_id: int, player_id: int, seat_idx: int) -> bytes:
    return struct.pack("<HIB", vehicle_id & 0xFFFF, player_id & 0xFFFFFFFF, seat_idx & 0xFF)


def parse_c2s_get_off_vehicle_req(payload: bytes) -> Tuple[int, Tuple[int, int, int]]:
    vid, px, py, pz = struct.unpack_from("<Hiii", payload, 0)
    return vid, (px, py, pz)


def build_s2c_get_off_vehicle_res(vehicle_id: int, player_id: int) -> bytes:
    return struct.pack("<HI", vehicle_id & 0xFFFF, player_id & 0xFFFFFFFF)


def parse_c2s_vehicle_state_req(payload: bytes) -> dict:
    vid, px, py, pz, rx, ry, rz, rw, drv, vx, vy, vz, tick = struct.unpack_from(
        "<IiiihhhhBhhhI", payload, 0
    )
    return {
        "vehicle_id": vid,
        "pos_mm": (px, py, pz),
        "rot_q": (rx, ry, rz, rw),
        "driving_op": drv,
        "vel": (vx, vy, vz),
        "tick": tick,
        "raw_state": payload[:31],
    }


def build_s2c_vehicle_state_res(raw_states: Sequence[bytes], tick_count: int) -> bytes:
    out = bytearray(struct.pack("<i", len(raw_states)))
    for raw in raw_states:
        out.extend(raw[:31])
    out.extend(struct.pack("<I", tick_count & 0xFFFFFFFF))
    return bytes(out)


def build_s2c_sync_ai_move_res(
    player_id: int,
    physx_state: int,
    pos_mm: Tuple[int, int, int],
    rot_x100: Tuple[int, int, int],
    target_dir_x100: Tuple[int, int],
    speed_x100: int,
    cur_time_ms: int,
    path_id: int,
    path_nodes: Sequence[Tuple[Tuple[int, int, int], int, int]],
) -> bytes:
    """cmd=1004 S2C_UDP_SyncAIMove_Res."""
    out = bytearray(
        struct.pack(
            "<IBiiihhhhhIIIi",
            player_id & 0xFFFFFFFF,
            physx_state & 0xFF,
            int(pos_mm[0]),
            int(pos_mm[1]),
            int(pos_mm[2]),
            _i16(rot_x100[0]),
            _i16(rot_x100[1]),
            _i16(rot_x100[2]),
            _i16(target_dir_x100[0]),
            _i16(target_dir_x100[1]),
            int(speed_x100) & 0xFFFFFFFF,
            cur_time_ms & 0xFFFFFFFF,
            path_id & 0xFFFFFFFF,
            len(path_nodes),
        )
    )
    for node_pos_mm, arrival_ms, action in path_nodes:
        out.extend(
            struct.pack(
                "<iiiIB",
                int(node_pos_mm[0]),
                int(node_pos_mm[1]),
                int(node_pos_mm[2]),
                arrival_ms & 0xFFFFFFFF,
                action & 0xFF,
            )
        )
    return bytes(out)


def build_s2c_sync_ai_skill_res(
    player_id: int,
    cur_time_ms: int,
    skill_type: int,
    phases: Sequence[Tuple[int, int, int, Tuple[int, int, int], Tuple[int, int, int]]],
) -> bytes:
    """cmd=1006 S2C_UDP_SyncAISkill_Res (phases: start_ms, end_ms, phase_type, pos_mm, tgt_mm)."""
    out = bytearray(struct.pack("<IIBi", player_id & 0xFFFFFFFF, cur_time_ms & 0xFFFFFFFF, skill_type & 0xFF, len(phases)))
    for start_ms, end_ms, phase_type, pos_mm, tgt_mm in phases:
        out.extend(
            struct.pack(
                "<IIBiiiiii",
                int(start_ms) & 0xFFFFFFFF,
                int(end_ms) & 0xFFFFFFFF,
                int(phase_type) & 0xFF,
                int(pos_mm[0]),
                int(pos_mm[1]),
                int(pos_mm[2]),
                int(tgt_mm[0]),
                int(tgt_mm[1]),
                int(tgt_mm[2]),
            )
        )
    return bytes(out)
