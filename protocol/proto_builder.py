"""
Free Fire 1.16.0 (2018) Protobuf Wire Protocol Builder
Strictly conforms to FF 1.16.0 Il2Cpp schema definitions (ProtoBuf-net wire format).
Zero external dependencies.
"""

import time
import struct

# ==============================================================================
# Low-level Protobuf Wire Encoders & Decoders
# ==============================================================================

def encode_varint(value: int) -> bytes:
    """Encode an integer into protobuf varint format."""
    value = int(value)
    if value < 0:
        value = (1 << 64) + value
    buf = bytearray()
    while value > 0x7F:
        buf.append((value & 0x7F) | 0x80)
        value >>= 7
    buf.append(value & 0x7F)
    return bytes(buf)

def decode_varint(data: bytes, offset: int = 0):
    """Decode a protobuf varint from bytes."""
    val = 0
    shift = 0
    idx = offset
    while idx < len(data):
        b = data[idx]
        idx += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, idx
        shift += 7
    return val, idx

def encode_field(tag: int, wire_type: int, data: bytes) -> bytes:
    """Wrap raw data in a field header."""
    header = encode_varint((tag << 3) | wire_type)
    return header + data

def encode_varint_field(tag: int, value: int) -> bytes:
    """Encode a varint field (Wire Type 0)."""
    return encode_field(tag, 0, encode_varint(value))

def encode_bytes_field(tag: int, data: bytes) -> bytes:
    """Encode length-delimited bytes / embedded message (Wire Type 2)."""
    return encode_field(tag, 2, encode_varint(len(data)) + data)

def encode_string_field(tag: int, s: str) -> bytes:
    """Encode a UTF-8 string field (Wire Type 2)."""
    encoded = s.encode('utf-8')
    return encode_bytes_field(tag, encoded)

def encode_packed_varints(tag: int, values: list) -> bytes:
    """Encode a list of integers as packed varints (Wire Type 2)."""
    if not values:
        return b""
    content = b"".join(encode_varint(v) for v in values)
    return encode_bytes_field(tag, content)

def decode_packed_varints(data: bytes) -> list:
    """Decode a packed varint buffer into a list of integers."""
    result = []
    idx = 0
    n = len(data)
    while idx < n:
        val, idx = decode_varint(data, idx)
        result.append(val)
    return result

def parse_protobuf_fields(data: bytes) -> dict:
    """Parse raw protobuf bytes into a dictionary of {tag: [values]}."""
    fields = {}
    idx = 0
    n = len(data)
    while idx < n:
        try:
            tag_wire, idx = decode_varint(data, idx)
        except Exception:
            break
        tag = tag_wire >> 3
        wire_type = tag_wire & 0x07
        
        if wire_type == 0:  # Varint
            val, idx = decode_varint(data, idx)
        elif wire_type == 1:  # 64-bit
            val = data[idx:idx+8]
            idx += 8
        elif wire_type == 2:  # Length-delimited
            length, idx = decode_varint(data, idx)
            val = data[idx:idx+length]
            idx += length
        elif wire_type == 5:  # 32-bit
            val = data[idx:idx+4]
            idx += 4
        else:
            break
            
        if tag not in fields:
            fields[tag] = []
        fields[tag].append(val)
    return fields


# ==============================================================================
# FF 1.16.0 HTTP Message Builders
# ==============================================================================

def build_login_res(account: dict, host_ip: str = "192.168.1.2") -> bytes:
    """
    message.HTTP_LoginRes:
      Tag 1:  account_id (uint64)
      Tag 2:  clan_id (uint64)
      Tag 3:  account_type (uint32, 1 = Guest)
      Tag 4:  region (string, e.g. "IND") - non-empty skips region picker
      Tag 5:  noti_region (string, e.g. "IND")
      Tag 6:  nickname (string)
      Tag 7:  create_at (uint64)
      Tag 8:  level (uint32)
      Tag 9:  exp (uint32)
      Tag 10: coins (uint32)
      Tag 11: gems (uint32)
      Tag 12: notification_channel (string) -> MUST BE "<host_ip>:10010" FOR LOBBY TCP SERVICE!
      Tag 13: token (string)
      Tag 14: ttl (uint32)
      Tag 15: event_log_url (string)
      Tag 16: voice_server (uint32)
      Tag 17: chat_server (uint32)
      Tag 18: region_id_mapping (omitted if empty)
      Tag 19: new_active_region (string)
      Tag 20: recommend_regions (repeated string)
      Tag 21: server_time (uint64)
      Tag 22: role (uint32, 0)
      Tag 23: is_emulator (bool)
      Tag 24: queue_position (uint32, 0)
      Tag 25: need_waiting_secs (uint32, 0) -> MUST BE 0 FOR INSTANT LOGIN!
    """
    now = int(time.time())
    account_id = account.get("account_id", 100000001)
    nickname = account.get("nickname", "SMOKEY-DEV")
    level = account.get("level", 20)
    exp = account.get("exp", 50000)
    coins = account.get("coins", 999999)
    gems = account.get("gems", 999999)
    region = account.get("region", "IND")
    token = f"token_{account_id}_{now}"
    lobby_addr = f"{host_ip}:10010"

    return b"".join([
        encode_varint_field(1, account_id),
        encode_varint_field(2, account.get("clan_id", 0)),
        encode_varint_field(3, 1),
        encode_string_field(4, region),
        encode_string_field(5, region),
        encode_string_field(6, nickname),
        encode_varint_field(7, account.get("created_at", now - 86400 * 30)),
        encode_varint_field(8, level),
        encode_varint_field(9, exp),
        encode_varint_field(10, coins),
        encode_varint_field(11, gems),
        encode_string_field(12, lobby_addr),
        encode_string_field(13, token),
        encode_varint_field(14, 86400 * 7),
        encode_string_field(15, ""),
        encode_varint_field(16, 0),
        encode_varint_field(17, 0),
        encode_string_field(19, region),
        encode_varint_field(21, now),
        encode_varint_field(22, 0),
        encode_varint_field(23, 0),
        encode_varint_field(24, 0),
        encode_varint_field(25, 0),  # CRITICAL: 0 bypasses queue wait
    ])

def build_account_wallet(coins: int, gems: int) -> bytes:
    """
    message.HTTP_AccountWallet:
      Tag 1: coins (uint32)
      Tag 2: gems (uint32)
    """
    return b"".join([
        encode_varint_field(1, coins),
        encode_varint_field(2, gems)
    ])

def build_wallet_res(account: dict) -> bytes:
    """
    message.HTTP_GetWalletResp (Opcode 10):
      Tag 1: account_id (uint64)
      Tag 2: wallet (HTTP_AccountWallet)
    """
    wallet = build_account_wallet(account.get("coins", 999999), account.get("gems", 999999))
    return b"".join([
        encode_varint_field(1, account.get("account_id", 100000001)),
        encode_bytes_field(2, wallet)
    ])

def build_selected_items(account: dict) -> bytes:
    """
    message.SelectedItems:
      Tag 2: banner_id (uint32)
      Tag 3: head_pic (uint32)
      Tag 4: repeated uint32 slots (slot 0 = lootbox, slot 1 = backpack)
    """
    banner_id = int(account.get("banner_id", 901000001))
    head_pic = int(account.get("head_pic", 902000001))
    slots = account.get("slots", [903000001, 904000001])
    if not slots or len(slots) != 2:
        slots = [903000001, 904000001]
    
    parts = [
        encode_varint_field(2, banner_id),
        encode_varint_field(3, head_pic),
    ]
    for sid in slots:
        parts.append(encode_varint_field(4, int(sid)))
            
    return b"".join(parts)

def build_item(item_id: int, count: int = 1) -> bytes:
    """
    message.Item:
      Tag 1: id (uint32)
      Tag 2: cnt (uint32)
      Tag 3: expire_time (uint64, 0 = permanent)
      Tag 4: left_use_times (int32, -1 = unlimited uses)
      Tag 5: history_owned_cnt (uint32, 1)
      Tag 6: left_expire_time (uint64, 0)
      Tag 7: item_status (uint32, 1 = normal/owned)
    """
    return b"".join([
        encode_varint_field(1, item_id),
        encode_varint_field(2, count),
        encode_varint_field(3, 0),
        encode_varint_field(4, -1),
        encode_varint_field(5, 1),
        encode_varint_field(6, 0),
        encode_varint_field(7, 1)
    ])

def build_backpack_res(account: dict) -> bytes:
    """
    message.HTTP_GetBackpackRes (Opcode 11):
      Tag 1: wallet (HTTP_AccountWallet)
      Tag 2: selected_items (SelectedItems)
      Tag 3: repeated Item items
    """
    wallet_bytes = build_account_wallet(account.get("coins", 999999), account.get("gems", 999999))
    selected_bytes = build_selected_items(account)
    
    parts = [
        encode_bytes_field(1, wallet_bytes),
        encode_bytes_field(2, selected_bytes),
    ]
    
    items = account.get("owned_items", [])
    for item_id in items:
        parts.append(encode_bytes_field(3, build_item(int(item_id), 1)))
        
    return b"".join(parts)

def build_skill_slot(slot_id: int, skill_id: int) -> bytes:
    """
    message.AvatarSkillSlot:
      Tag 1: slot_id (uint32)
      Tag 2: skill_id (uint32)
    """
    return encode_varint_field(1, int(slot_id)) + encode_varint_field(2, int(skill_id))

def build_avatar_profile(avatar_id: int, unlocked_level: int = 1, skin_color: int = 1,
                         clothes: list = None, skills: list = None, is_selected: bool = False) -> bytes:
    """
    message.AvatarProfile:
      Tag 1: avatar_id (uint32) [102000004 = Adam, 101000001 = Eve, 102000005 = Andrew, etc.]
      Tag 2: unlocked_level (uint32)
      Tag 3: skin_color (uint32)
      Tag 4: repeated uint32 clothes
      Tag 5: repeated AvatarSkillSlot equiped_skills (Wire Type 2 - Length-Delimited)
      Tag 6: is_selected (bool)
    """
    if clothes is None:
        clothes = []
    if skills is None:
        skills = []

    parts = [
        encode_varint_field(1, int(avatar_id)),
        encode_varint_field(2, int(unlocked_level)),
        encode_varint_field(3, int(skin_color)),
    ]
    for cid in clothes:
        parts.append(encode_varint_field(4, int(cid)))
    for slot_id, sid in enumerate(skills):
        skill_slot_bytes = build_skill_slot(slot_id, int(sid))
        parts.append(encode_bytes_field(5, skill_slot_bytes))
    parts.append(encode_varint_field(6, 1 if is_selected else 0))
    return b"".join(parts)

DEFAULT_PROFILES = {
    102000004: {  # Adam (Default Male)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000001, 204000001, 205000001],
        "skills": []
    },
    101000001: {  # Eve (Default Female)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000001, 204000001, 205000001],
        "skills": []
    },
    102000005: {  # Andrew (Cop)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000056, 204000043, 205000026],
        "skills": [401]
    },
    102000006: {  # Ford (Seaman)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000057, 204000044, 205000027],
        "skills": [301]
    },
    101000005: {  # Olivia (Nurse)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000058, 204000045, 205000028],
        "skills": [101]
    },
    101000006: {  # Kelly (Runner)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000059, 204000046, 205000029],
        "skills": [201]
    },
    101000007: {  # Nikita (Bodyguard)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000090, 204000062, 205000046],
        "skills": [501]
    },
    101000008: {  # Misha (Racer Girl)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000127, 204000075, 205000055],
        "skills": [601]
    },
}

def build_profile_list_res(account: dict) -> bytes:
    """
    message.HTTP_GetProfileListRes (Opcode 67):
      Tag 1: repeated AvatarProfile profiles
    """
    active_avatar = int(account.get("active_avatar_id", 102000004))
    if active_avatar not in DEFAULT_PROFILES:
        active_avatar = 102000004
    user_profiles = account.get("profiles", {})

    parts = []
    for av_id, def_data in DEFAULT_PROFILES.items():
        av_key = str(av_id)
        av_user = user_profiles.get(av_key, {})
        clothes = av_user.get("clothes", def_data["clothes"])
        if not clothes:
            clothes = def_data["clothes"]
        skills = av_user.get("skills", def_data["skills"])
        level = av_user.get("unlocked_level", def_data["unlocked_level"])
        skin_color = av_user.get("skin_color", def_data["skin_color"])
        is_sel = (av_id == active_avatar)

        prof_bytes = build_avatar_profile(
            avatar_id=av_id,
            unlocked_level=int(level),
            skin_color=int(skin_color),
            clothes=[int(c) for c in clothes],
            skills=[int(s) for s in skills],
            is_selected=is_sel
        )
        parts.append(encode_bytes_field(1, prof_bytes))
    return b"".join(parts)

def build_unlock_profile_res(account: dict, avatar_id: int) -> bytes:
    """
    message.HTTP_UnlockProfileRes (Opcode 70):
      Tag 1: repeated AvatarProfile affected_profiles
      Tag 2: repeated Item award_items
    """
    avatar_id = int(avatar_id)
    if avatar_id in (1, 0): avatar_id = 101000001
    elif avatar_id == 2: avatar_id = 102000004

    def_data = DEFAULT_PROFILES.get(avatar_id, {
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000001, 204000001, 205000001],
        "skills": []
    })
    profiles = account.get("profiles", {})
    av_data = profiles.get(str(avatar_id), profiles.get(avatar_id, def_data))
    clothes = [int(c) for c in av_data.get("clothes", [])]
    if not clothes:
        clothes = def_data["clothes"]
    skills = [int(s) for s in av_data.get("skills", def_data["skills"])]

    active_avatar = int(account.get("active_avatar_id", 102000004))
    prof_bytes = build_avatar_profile(
        avatar_id=avatar_id,
        unlocked_level=int(av_data.get("unlocked_level", def_data["unlocked_level"])),
        skin_color=int(av_data.get("skin_color", def_data["skin_color"])),
        clothes=clothes,
        skills=skills,
        is_selected=(avatar_id == active_avatar)
    )
    return encode_bytes_field(1, prof_bytes)

def build_skills_res(account: dict) -> bytes:
    """
    message.HTTP_GetSkillListRes (Opcode 68):
      Tag 1: account_id (uint64)
      Tag 2: repeated uint32 skills
    """
    skills = account.get("skills", [101, 201, 301, 401, 501, 601])
    parts = [encode_varint_field(1, account.get("account_id", 100000001))]
    for sid in skills:
        parts.append(encode_varint_field(2, sid))
    return b"".join(parts)

def build_ranking_info_res(account: dict) -> bytes:
    """
    message.HTTP_GetPlayerRankingInfoRes (Opcode 75):
      Tag 1: rank (uint32)
      Tag 2: ranking_points (uint32)
      Tag 3: last_modified_time (uint64)
      Tag 4: max_rank (uint32)
    """
    return b"".join([
        encode_varint_field(1, account.get("rank", 1)),
        encode_varint_field(2, account.get("ranking_points", 1000)),
        encode_varint_field(3, int(time.time())),
        encode_varint_field(4, account.get("max_rank", 1))
    ])

def build_platform_profile_res(account: dict) -> bytes:
    """
    message.HTTP_PlatformProfileRes (Opcode 8):
      Tag 1: external_id (string)
      Tag 2: external_type (uint32)
      Tag 3: external_name (string)
      Tag 4: external_icon (string)
    """
    return b"".join([
        encode_string_field(1, str(account.get("account_id", 100000001))),
        encode_varint_field(2, 1),
        encode_string_field(3, account.get("nickname", "SMOKEY-DEV")),
        encode_string_field(4, "")
    ])

def build_modify_nickname_res(nickname: str) -> bytes:
    """
    message.HTTP_ModifyNicknameRes (Opcode 73):
      Tag 1: nickname (string)
    """
    return encode_string_field(1, nickname)

def build_change_clothes_res(account: dict, avatar_id: int) -> bytes:
    """
    message.HTTP_ChangeClothesRes (Opcode 72):
      Tag 1: profile (AvatarProfile)
    """
    avatar_id = int(avatar_id)
    if avatar_id in (1, 0): avatar_id = 101000001
    elif avatar_id == 2: avatar_id = 102000004

    def_data = DEFAULT_PROFILES.get(avatar_id, {
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000001, 204000001, 205000001],
        "skills": []
    })
    profiles = account.get("profiles", {})
    av_data = profiles.get(str(avatar_id), profiles.get(avatar_id, def_data))
    clothes = [int(c) for c in av_data.get("clothes", [])]
    if not clothes:
        clothes = def_data["clothes"]
    skills = [int(s) for s in av_data.get("skills", def_data["skills"])]

    prof_bytes = build_avatar_profile(
        avatar_id=avatar_id,
        unlocked_level=int(av_data.get("unlocked_level", def_data["unlocked_level"])),
        skin_color=int(av_data.get("skin_color", def_data["skin_color"])),
        clothes=clothes,
        skills=skills,
        is_selected=(avatar_id == int(account.get("active_avatar_id", 102000004)))
    )
    return encode_bytes_field(1, prof_bytes)

def build_daily_bonus_res() -> bytes:
    """
    message.HTTP_GetDailyBonusRes:
      Tag 1: has_exp_achieved (uint32, 0)
      Tag 2: exp_bonus (uint32, 0)
      Tag 3: has_gold_achieved (uint32, 0)
      Tag 4: gold_bonus (uint32, 0)
    """
    return b"".join([
        encode_varint_field(1, 0),
        encode_varint_field(2, 0),
        encode_varint_field(3, 0),
        encode_varint_field(4, 0),
    ])
