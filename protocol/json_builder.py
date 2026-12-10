"""
Free Fire 1.16.0 (2018) HTTP JSON Response Builder
================================================
The 1.16.0 client sends and expects JSON (`EHttpDataType.Json = 1`, deserialized
via `LitJson.JsonMapper::ToObject`) on HTTP game endpoints. Every returned dictionary
strictly matches the corresponding `message.HTTP_*` C# class field names and types
in FF 1.16.0 `global-metadata.dat`. Zero external dependencies.
"""

import time

# Default 2018 avatar definitions matching config/avatar.csv & config/avatarsuit.csv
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

DEFAULT_SKILLS = [101, 201, 301, 401, 501, 601]


def normalize_avatar_id(avatar_id: int) -> int:
    """Map legacy gender indices (0/1/2) to canonical 2018 avatar IDs."""
    aid = int(avatar_id)
    if aid in (0, 1):
        return 101000001
    if aid == 2:
        return 102000004
    return aid


def _default_item_count(item_id: int) -> int:
    """Return appropriate stack count for consumables/shards vs unique items."""
    if 800000000 <= item_id < 900000000:  # Character memory fragments/shards
        return 9999
    if 400000000 <= item_id < 800000000:  # Boxes, loadouts, bundles
        return 99
    return 1


def build_account_wallet_dict(account: dict) -> dict:
    """message.HTTP_AccountWallet / message.AccountWallet."""
    return {
        "coins": int(account.get("coins", 999999)),
        "gems": int(account.get("gems", 999999)),
    }


def build_selected_items_dict(account: dict) -> dict:
    """message.SelectedItems."""
    banner_id = int(account.get("banner_id", 901000001))
    # head_pic 902000001..902000003 have IsOpen=0 in collectionheadpic.csv;
    # open head pics start at 902000004 (Adam) and 902000005 (Eve).
    head_pic = int(account.get("head_pic", 902000004))
    if 902000001 <= head_pic <= 902000003:
        head_pic = 902000004
    slots = [int(s) for s in account.get("slots", [903000001, 904000001])]
    if len(slots) != 2:
        slots = [903000001, 904000001]
    loadouts = [int(x) for x in account.get("loadouts", [500000001])]
    return {
        "loadouts": loadouts,
        "banner_id": banner_id,
        "head_pic": head_pic,
        "slots": slots,
    }


def build_item_dict(item_id: int, count: int = None) -> dict:
    """message.Item (ItemStatus.PERMANENT = 1)."""
    iid = int(item_id)
    cnt = _default_item_count(iid) if count is None else int(count)
    return {
        "id": iid,
        "cnt": cnt,
        "expire_time": 0,
        "left_use_times": -1,
        "history_owned_cnt": max(1, cnt),
        "left_expire_time": 0,
        "item_status": 1,
    }


def _extract_equiped_skills(av_data: dict, default_skills: list) -> list:
    """Normalize profile skills to list of message.AvatarSkillSlot dicts."""
    raw_slots = av_data.get("equiped_skills")
    if isinstance(raw_slots, dict):
        return [
            {"slot_id": int(k), "skill_id": int(v)}
            for k, v in sorted(raw_slots.items(), key=lambda kv: int(kv[0]))
            if int(v) > 0
        ]
    if isinstance(raw_slots, list):
        out = []
        for entry in raw_slots:
            if isinstance(entry, dict) and int(entry.get("skill_id", 0)) > 0:
                out.append({
                    "slot_id": int(entry.get("slot_id", 0)),
                    "skill_id": int(entry["skill_id"]),
                })
        return out
    flat_skills = av_data.get("skills", default_skills)
    return [
        {"slot_id": idx, "skill_id": int(sid)}
        for idx, sid in enumerate(flat_skills)
        if int(sid) > 0
    ]


def build_avatar_profile_dict(account: dict, avatar_id: int) -> dict:
    """message.AvatarProfile."""
    aid = normalize_avatar_id(avatar_id)
    def_data = DEFAULT_PROFILES.get(aid, DEFAULT_PROFILES[102000004])
    profiles = account.get("profiles", {})
    av_data = profiles.get(str(aid), profiles.get(aid, def_data))

    clothes = [int(c) for c in av_data.get("clothes", []) if int(c) > 0]
    if not clothes:
        clothes = list(def_data["clothes"])

    active_avatar = normalize_avatar_id(account.get("active_avatar_id", 102000004))
    if active_avatar not in DEFAULT_PROFILES:
        active_avatar = 102000004

    return {
        "avatar_id": aid,
        "unlocked_level": int(av_data.get("unlocked_level", def_data["unlocked_level"])),
        "skin_color": int(av_data.get("skin_color", def_data["skin_color"])),
        "clothes": clothes,
        "equiped_skills": _extract_equiped_skills(av_data, def_data["skills"]),
        "is_selected": (aid == active_avatar),
    }


def build_login_res_json(account: dict, host_ip: str = "192.168.1.2") -> dict:
    """message.HTTP_LoginRes (Opcodes 1..5)."""
    now = int(time.time())
    account_id = int(account.get("account_id", 100000001))
    region = str(account.get("region", "IND"))
    return {
        "account_id": account_id,
        "clan_id": int(account.get("clan_id", 0)),
        "account_type": 1,
        "region": region,
        "noti_region": region,
        "nickname": str(account.get("nickname", "SMOKEY-DEV")),
        "create_at": int(account.get("created_at", now - 86400 * 30)),
        "level": int(account.get("level", 25)),
        "exp": int(account.get("exp", 60000)),
        "coins": int(account.get("coins", 999999)),
        "gems": int(account.get("gems", 999999)),
        "notification_channel": f"{host_ip}:10010",
        "token": f"token_{account_id}_{now}",
        "ttl": 86400 * 7,
        "event_log_url": "",
        "voice_server": 0,
        "chat_server": 0,
        "region_id_mapping": [],
        "new_active_region": region,
        "recommend_regions": [region],
        "server_time": now,
        "role": 0,
        "is_emulator": False,
        "queue_position": 0,
        "need_waiting_secs": 0,
    }


def build_platform_profile_res_json(account: dict) -> dict:
    """message.HTTP_PlatformProfileRes (Opcode 8)."""
    return {
        "external_id": str(account.get("account_id", 100000001)),
        "external_type": 1,
        "external_name": str(account.get("nickname", "SMOKEY-DEV")),
        "external_icon": "",
    }


def build_wallet_res_json(account: dict) -> dict:
    """message.HTTP_GetWalletResp (Opcode 10)."""
    return {
        "account_id": int(account.get("account_id", 100000001)),
        "wallet": build_account_wallet_dict(account),
    }


def build_backpack_res_json(account: dict) -> dict:
    """message.HTTP_GetBackpackRes (Opcode 11)."""
    items = [build_item_dict(item_id) for item_id in account.get("owned_items", [])]
    return {
        "wallet": build_account_wallet_dict(account),
        "selected_items": build_selected_items_dict(account),
        "items": items,
    }


def build_profile_list_res_json(account: dict) -> dict:
    """message.HTTP_GetProfileListRes (Opcode 67)."""
    return {
        "profiles": [build_avatar_profile_dict(account, av_id) for av_id in DEFAULT_PROFILES]
    }


def build_skills_res_json(account: dict) -> dict:
    """message.HTTP_GetSkillListRes (Opcode 68)."""
    skills = [int(s) for s in account.get("skills", DEFAULT_SKILLS)]
    return {
        "account_id": int(account.get("account_id", 100000001)),
        "skills": skills,
    }


def build_unlock_profile_res_json(account: dict, avatar_id: int, award_item_ids: list = None) -> dict:
    """message.HTTP_UnlockProfileRes (Opcode 70)."""
    awards = [build_item_dict(iid, 1) for iid in (award_item_ids or [])]
    return {
        "affected_profiles": [build_avatar_profile_dict(account, avatar_id)],
        "award_items": awards,
    }


def build_profile_res_json(account: dict, avatar_id: int) -> dict:
    """message.HTTP_EquipSkillRes (Opcode 71) / message.HTTP_ChangeClothesRes (Opcode 72)."""
    return {
        "profile": build_avatar_profile_dict(account, avatar_id)
    }


def build_modify_nickname_res_json(nickname: str) -> dict:
    """message.HTTP_ModifyNicknameRes (Opcode 73)."""
    return {"nickname": str(nickname)}


def build_ranking_info_res_json(account: dict) -> dict:
    """message.HTTP_GetPlayerRankingInfoRes (Opcode 75)."""
    return {
        "rank": int(account.get("rank", 1)),
        "ranking_points": int(account.get("ranking_points", 1200)),
        "last_modified_time": int(time.time()),
        "max_rank": int(account.get("max_rank", 1)),
    }


def build_daily_bonus_res_json() -> dict:
    """message.HTTP_GetDailyBonusRes (Opcode 48)."""
    return {
        "has_exp_achieved": False,
        "exp_bonus": 0,
        "has_gold_achieved": False,
        "gold_bonus": 0,
    }


def build_account_info_with_presence_json(account: dict) -> dict:
    """message.AccountInfoWithPresence (used by AccountInfo / Friend responses)."""
    sel = build_selected_items_dict(account)
    return {
        "account_id": int(account.get("account_id", 100000001)),
        "account_type": 1,
        "nickname": str(account.get("nickname", "SMOKEY-DEV")),
        "external_id": str(account.get("account_id", 100000001)),
        "external_name": str(account.get("nickname", "SMOKEY-DEV")),
        "external_type": 1,
        "portrait": "",
        "level": int(account.get("level", 25)),
        "exp": int(account.get("exp", 60000)),
        "presence": 1,
        "update_time": int(time.time()),
        "region": str(account.get("region", "IND")),
        "rank": int(account.get("rank", 1)),
        "ranking_points": int(account.get("ranking_points", 1200)),
        "banner_id": sel["banner_id"],
        "head_pic": sel["head_pic"],
        "clan_name": "",
    }


def build_static_json_response(opcode: int, account: dict) -> dict:
    """
    Build clean, non-null JSON response dictionaries for auxiliary HTTP endpoints
    so `LitJson.JsonMapper` and Unity UI controllers never encounter null arrays
    or unexpected JSON parse failures.
    """
    if opcode == 7:  # PlatformRegister
        return {"success": True, "reason": ""}
    if opcode == 9:  # AccountMatchStats
        return {"income": "", "match_stats": ""}
    if opcode in (13, 21, 22, 26):  # GetFriend / GetFacebookFriend / GetPlatformFriends / GetRecommendedFriend
        return {"friends": []}
    if opcode in (14, 19, 51, 62, 65):  # FriendRequest / SearchFriend / ClanApplicant / SearchClan / RandomClan
        return {"infos": []}
    if opcode == 20:  # GetAccountInfoByAccountID
        return build_account_info_with_presence_json(account)
    if opcode == 23:  # GetStore
        return build_get_store_res_json()
    if opcode == 24:  # Purchase
        return {
            "data": {"trans_id": 0, "add_item_list": [], "del_item_list": [], "coins_delta": 0, "gems_delta": 0},
            "coins": int(account.get("coins", 999999)),
            "gems": int(account.get("gems", 999999)),
        }
    if opcode == 25:  # OpenTreasureBox
        return {"awards": {"items": [], "scores": 0, "coins": 0, "gems": 0}, "left_box_num": 0}
    if opcode == 27:  # Leaderboard
        return {"items": [], "self": None}
    if opcode == 28:  # GetPlayerStats
        return {
            "mmr": 0.0,
            "games_played": 0,
            "wins": 0,
            "kills": 0,
            "ranking_points": int(account.get("ranking_points", 1200)),
            "detailed_stats": "",
        }
    if opcode == 29:  # GetAttendanceList
        return {"attendance": [], "end_time": 0, "url": "", "loc_key": ""}
    if opcode == 33:  # PlatformGuestBind
        return {"result": 0}
    if opcode == 35:  # GetTopNDailyLeaderboard
        return {"items": []}
    if opcode == 36:  # GetDailyLeaderboardByAccountID
        return {
            "ranking": 0,
            "account_id": int(account.get("account_id", 100000001)),
            "nickname": str(account.get("nickname", "SMOKEY-DEV")),
            "wins": 0,
            "win_ratio": 0.0,
            "kills": 0,
            "kill_death_ratio": 0.0,
            "last_ranking": 0,
        }
    if opcode == 37:  # GetAnnouncement
        return {"announcements": []}
    if opcode == 38:  # GetSplashBanner
        return {"splashBanners": []}
    if opcode == 39:  # GetPresenceByAccountIds
        return {"presences": []}
    if opcode == 40:  # GetCBTGiftsAnnouncement
        return {"has_announcement": False}
    if opcode == 43:  # GetNewPlayerRewardsList
        return {"rewards": []}
    if opcode == 44:  # GetActivityDesc
        return {"activity_descs": []}
    if opcode == 45:  # GetActivityInfo
        return {"activitys": []}
    if opcode == 46:  # GetActivityRewards
        return {"awards": {"items": [], "scores": 0, "coins": 0, "gems": 0}}
    if opcode == 47:  # CSVConfig
        return {"config": ""}
    if opcode == 48:  # GetMatchDailyBonus
        return build_daily_bonus_res_json()
    if opcode == 49:  # CreateClan
        return {"clan_id": 0}
    if opcode == 63:  # GetClanMembers
        return {"member_list": []}
    if opcode == 66:  # OpenBundle
        return {
            "data": {"trans_id": 0, "add_item_list": [], "del_item_list": [], "coins_delta": 0, "gems_delta": 0},
            "transfer_to_items": [],
        }
    if opcode == 76:  # GetMailList
        return {"mails": []}
    if opcode == 78:  # GetMatchStatsHistory
        return {"match_stats_list": []}
    if opcode == 82:  # GetRoomList
        return {"room_list": []}
    # Empty response types (SelectProfile, ChooseBanner, ChooseHeadPic, ChooseSlots, ChooseLoadout,
    # ReadMail, AttendanceSignin, NewPlayerSignin, ReadCBTGiftsAnnouncement, Logout, ClanRes, etc.)
    return {}


# ---------------------------------------------------------------------------
# Dynamic Store / Purchase / OpenBundle / OpenTreasureBox Builders (FF 1.16.0)
# ---------------------------------------------------------------------------

def make_item_entry(item_id: int, cnt: int = 1) -> dict:
    """Build exact message.Item dictionary for FF 1.16.0."""
    q = max(1, int(cnt))
    return {
        "id": int(item_id),
        "cnt": q,
        "expire_time": 0,
        "left_use_times": 0,
        "history_owned_cnt": q,
        "left_expire_time": 0,
        "item_status": 1,
    }


def build_get_store_res_json() -> dict:
    """Build message.HTTP_GetStoreRes with 2018 items from database/items.csv."""
    from database.storage import get_store_catalog
    return {"store_items": get_store_catalog()}


def build_purchase_res_json(
    account: dict,
    item_id: int,
    cnt: int,
    coins_delta: int,
    gems_delta: int,
    trans_id: int = 0,
) -> dict:
    """Build exact message.HTTP_PurchaseRes."""
    return {
        "data": {
            "trans_id": int(trans_id or 0),
            "add_item_list": [make_item_entry(item_id, cnt)],
            "del_item_list": [],
            "coins_delta": max(0, int(coins_delta)),
            "gems_delta": max(0, int(gems_delta)),
        },
        "coins": int(account.get("coins", 999999)),
        "gems": int(account.get("gems", 999999)),
    }


def build_open_bundle_res_json(added_item_ids: list, del_item_ids: list, trans_id: int = 0) -> dict:
    """Build exact message.HTTP_OpenBundleRes."""
    import time
    return {
        "data": {
            "trans_id": int(trans_id or int(time.time() * 1000)),
            "add_item_list": [make_item_entry(iid, 1) for iid in added_item_ids],
            "del_item_list": [make_item_entry(iid, 1) for iid in del_item_ids],
            "coins_delta": 0,
            "gems_delta": 0,
        },
        "transfer_to_items": [],
    }


def build_open_treasure_box_res_json(dropped_ids: list, bonus_coins: int, left_box_num: int) -> dict:
    """Build exact message.HTTP_OpenTreasureBoxRes (awards is a singular message.Award object)."""
    return {
        "awards": {
            "items": [make_item_entry(iid, 1) for iid in dropped_ids],
            "scores": 0,
            "coins": int(bonus_coins),
            "gems": 0,
        },
        "left_box_num": max(0, int(left_box_num)),
    }


# ---------------------------------------------------------------------------
# TCP Lobby Payload & Notification Builders (LobbyServiceConnectionHandler)
# ---------------------------------------------------------------------------

def build_tcp_ntf_holder_json(sub_cmd: int, inner_obj=None, ret: int = 0) -> dict:
    """Build message.TCP_NtfHolder expected by all LobbyServiceConnectionHandler handlers except Cmd=9."""
    import json
    if inner_obj is None:
        data_str = ""
    elif isinstance(inner_obj, str):
        data_str = inner_obj
    else:
        data_str = json.dumps(inner_obj)
    return {"ret": int(ret), "cmd": int(sub_cmd), "data": data_str}


def _opening_info_entry(map_id: int, mode_id: int) -> dict:
    """Build a 24/7 enabled message.GameOpeningInfoDesc entry."""
    return {
        "map_id": int(map_id),
        "mode_id": int(mode_id),
        "language": "",
        "start_week_day": 0,
        "start_time": "00:00",
        "end_week_day": 8,
        "end_time": "23:59",
        "tips": "",
        "limited_rank": 0,
        "limited_count": 0,
        "enable": True,
    }


def build_tcp_game_opening_info_ntf_data() -> dict:
    """Build message.TCP_GameOpeningInfoNtfData (2018 Battle Royale/SpeedRoyale/Hyakki only, no CS mode)."""
    pairs = (
        (1, 1),    # Paradise - Battle Royale
        (3, 1),    # Azores - Battle Royale
        (1, 2),    # Paradise - Speed Royale
        (3, 2),    # Azores - Speed Royale
        (2, 1),    # Hyakki - Battle Royale
        (2, 101),  # Hyakki - PVE Hyakki
    )
    return {
        "opening_info_list": {
            "gameOpeningInfos": [_opening_info_entry(m, mode) for m, mode in pairs],
        },
        "timezone_offset_secs": 0,
    }


def build_tcp_matchmaking_suss_ntf_data(
    server_addr: str,
    secret: str,
    match_id: int,
    prepare_token: str,
    map_id: int = 1,
    game_mode: int = 1,
    match_mode: int = 1,
    sleep_ms: int = 0,
) -> dict:
    """Build message.TCP_MatchmakingSussNtfData matching FF 1.16.0 schema."""
    return {
        "server_addr": str(server_addr),
        "secret": str(secret),
        "match_id": int(match_id),
        "prepare_token": str(prepare_token),
        "sleep_ms": int(sleep_ms),
        "map_id": int(map_id),
        "game_mode": int(game_mode),
        "match_mode": int(match_mode),
    }


def build_tcp_match_stats_ntf_data(account: dict) -> dict:
    """Build message.TCP_MatchStatsNtfData."""
    lvl = int(account.get("level", 1))
    return {
        "account_id": int(account.get("account_id", 100000001)),
        "match_id": 0,
        "income": "",
        "match_stats": "",
        "level_before": lvl,
        "level_after": lvl,
    }


def build_tcp_group_member_info(account: dict, ready: bool = True, join_time: int = 0) -> dict:
    """Build message.GroupMemeberInfor matching FF 1.16.0 metadata fields."""
    aid = normalize_avatar_id(account.get("active_avatar_id", 102000004))
    profiles = account.get("profiles", {})
    prof = profiles.get(str(aid)) or profiles.get(aid) or {}
    clothes = [int(c) for c in prof.get("clothes", [203000001, 204000001, 205000001]) if int(c) > 0]
    return {
        "account_id": int(account.get("account_id", 100000001)),
        "nickname": str(account.get("nickname", "Player")),
        "region": str(account.get("region", "IND")),
        "join_time": int(join_time),
        "level": int(account.get("level", 1)),
        "avatar_id": int(aid),
        "skin_color": int(prof.get("skin_color", 0)),
        "clothes": clothes,
        "ready": bool(ready),
        "rank": int(account.get("rank", 1)),
        "ranking_points": int(account.get("ranking_points", 1200)),
        "banner_id": int(account.get("banner_id", 901000001)),
        "head_pic": int(account.get("head_pic", 902000004)),
    }


def build_tcp_group_info_data(group_state: dict, members_data: list) -> dict:
    """Build message.TCP_GroupInfoData."""
    return {
        "group_id": int(group_state["group_id"]),
        "region": str(group_state.get("region", "IND")),
        "members": members_data,
        "group_mode": int(group_state.get("group_mode", 4)),
        "auto_group": bool(group_state.get("auto_group", True)),
        "is_ranking_match": bool(group_state.get("is_ranking_match", False)),
        "map_id": int(group_state.get("map_id", 1)),
        "game_mode": int(group_state.get("game_mode", 1)),
    }


def build_tcp_group_leave_ntf_data(leaver_id: int, group_info=None, reason: int = 0) -> dict:
    """Build message.TCP_GroupLeaveNtfData."""
    return {
        "leaver_id": int(leaver_id),
        "reason": int(reason),
        "group_info": group_info,
    }


def build_tcp_group_dismiss_ntf(leaver_id: int, group_id: int, reason: int = 0) -> dict:
    """Build message.TCP_GroupDismissNtf."""
    return {
        "leaver_id": int(leaver_id),
        "group_id": int(group_id),
        "reason": int(reason),
    }


def build_tcp_group_change_ntf_data(group_state: dict) -> dict:
    """Build message.TCP_GroupChangeNtfData."""
    return {
        "group_id": int(group_state["group_id"]),
        "auto_group": bool(group_state.get("auto_group", True)),
        "group_mode": int(group_state.get("group_mode", 4)),
    }


def build_tcp_group_stop_ntf_data(stoper_member_info: dict, group_info: dict) -> dict:
    """Build message.TCP_GroupStopNtfData."""
    return {
        "stoper_info": stoper_member_info,
        "group_info": group_info,
    }


def build_tcp_custom_room_list_res(rooms: list) -> dict:
    """Build message.TCP_CustomRoomListRes."""
    room_list = []
    for r in rooms:
        cur_members = sum(len(g.get("members", [])) for g in r.get("groups", []))
        room_list.append({
            "id": int(r["id"]),
            "name": str(r.get("name", f"Room {r['id']}")),
            "map_id": int(r.get("map_id", 1)),
            "game_mode": int(r.get("game_mode", 1)),
            "group_mode": int(r.get("group_mode", 1)),
            "cur_member_num": cur_members,
            "max_member_num": int(r.get("max_member_num", 48)),
            "cur_spectator_num": len(r.get("spectators", [])),
            "max_spectator_num": int(r.get("max_spectator_num", 2)),
            "state": int(r.get("status", 0)),
            "need_code": bool(r.get("code", "")),
            "banner": int(r.get("banner", 901000001)),
            "color": int(r.get("color", 0)),
            "icon": int(r.get("icon", 902000004)),
        })
    return {"room_list": room_list}


def build_tcp_custom_room_info(room: dict) -> dict:
    """Build message.TCP_CustomRoomInfo."""
    return {
        "id": int(room["id"]),
        "name": str(room.get("name", f"Room {room['id']}")),
        "owner": int(room["owner"]),
        "map_id": int(room.get("map_id", 1)),
        "game_mode": int(room.get("game_mode", 1)),
        "group_mode": int(room.get("group_mode", 1)),
        "max_member_num": int(room.get("max_member_num", 48)),
        "max_spectator_num": int(room.get("max_spectator_num", 2)),
        "status": int(room.get("status", 0)),
        "groups": room.get("groups", []),
        "spectators": room.get("spectators", []),
    }


def build_tcp_room_change_ntf(room: dict) -> dict:
    """Build message.TCP_RoomChangeNtf."""
    return {
        "room_id": int(room["id"]),
        "room_name": str(room.get("name", f"Room {room['id']}")),
        "map_id": int(room.get("map_id", 1)),
        "game_mode": int(room.get("game_mode", 1)),
        "group_mode": int(room.get("group_mode", 1)),
        "max_member_num": int(room.get("max_member_num", 48)),
        "max_spectator_num": int(room.get("max_spectator_num", 2)),
    }


def build_tcp_presence_list_res(account_ids: list, db, online_ids=None) -> dict:
    """Build message.TCP_PresenceListRes."""
    import time
    now = int(time.time())
    online_set = set(int(x) for x in (online_ids or []))
    presences = []
    for raw_id in (account_ids or []):
        aid = int(raw_id)
        acc = db.get_by_id(aid)
        pres = 1 if aid in online_set else 0
        presences.append({
            "account_id": aid,
            "region": str(acc.get("region", "IND")),
            "presence": pres,
            "update_time": now,
        })
    return {"presences": presences}


def build_tcp_mail_push_ntf(new_mail_cnt: int = 0) -> dict:
    """Build message.TCP_MailPushNtf."""
    return {"new_mail_cnt": int(new_mail_cnt)}


def build_tcp_inventory_wallet_update_ntf(account: dict) -> dict:
    """Build message.TCP_InventoryWalletUpdateNtf."""
    return {
        "coins": int(account.get("coins", 999999)),
        "gems": int(account.get("gems", 999999)),
    }


def build_tcp_activity_update_ntf() -> dict:
    """Build message.TCP_ActivityUpdateNtf."""
    return {"activitys": []}


def build_tcp_profile_new_skill_ntf(skill_id: int = 101) -> dict:
    """Build message.TCP_ProfileNewSkillNtf."""
    return {"new_skill_id": int(skill_id)}


