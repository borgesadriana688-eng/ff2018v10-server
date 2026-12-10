"""
TCP Lobby Service Handler & Stateful Group/CustomRoom/Presence Managers (FF 1.16.0 / Port 10010)
=================================================================================================
Matches exact wire framing and COW.LobbyServiceConnectionHandler dispatch in libil2cpp.so:
- Server -> Client framing: >BI (1B cmd + 4B big-endian length) + UTF-8 JSON body
- Heartbeat Cmd=2: single byte b"\\x02"
- Cmd=9 (Backpack): ONLY handler registered with HTTP_GetBackpackRes directly at top level
- All other registered TCP Cmds (3,4,5,6,7,8,10,12,13,14,15): wrapped in message.TCP_NtfHolder
  {"ret": <int>, "cmd": <sub_cmd>, "data": "<json string>"}
- Free Fire 1.16.0 (April 2018) is Battle Royale only (NO Clash Squad / CS mode).
"""

import json
import struct
import threading
import time

from protocol.json_builder import (
    build_backpack_res_json,
    build_tcp_activity_update_ntf,
    build_tcp_custom_room_info,
    build_tcp_custom_room_list_res,
    build_tcp_game_opening_info_ntf_data,
    build_tcp_group_change_ntf_data,
    build_tcp_group_dismiss_ntf,
    build_tcp_group_info_data,
    build_tcp_group_leave_ntf_data,
    build_tcp_group_member_info,
    build_tcp_group_stop_ntf_data,
    build_tcp_inventory_wallet_update_ntf,
    build_tcp_mail_push_ntf,
    build_tcp_match_stats_ntf_data,
    build_tcp_ntf_holder_json,
    build_tcp_presence_list_res,
    build_tcp_profile_new_skill_ntf,
    build_tcp_room_change_ntf,
)


def pack_tcp_direct(cmd: int, obj: dict) -> bytes:
    """Pack a raw top-level JSON object (used only for Cmd=9 Backpack)."""
    body = json.dumps(obj).encode("utf-8")
    return struct.pack(">BI", int(cmd), len(body)) + body


def pack_tcp_ntf(cmd: int, sub_cmd: int, inner_obj=None, ret: int = 0) -> bytes:
    """Pack a message.TCP_NtfHolder payload."""
    holder = build_tcp_ntf_holder_json(sub_cmd, inner_obj, ret=ret)
    return pack_tcp_direct(cmd, holder)


_MATCH_REGISTRY = None
_UDP_MATCH_PORT = 10100
_UDP_DEFAULT_HOST = "192.168.1.2"
_AID_LOCAL_HOST = {}
_LAST_LOCAL_HOST = None


def set_match_endpoint(registry, udp_port: int = 10100, default_host: str = "192.168.1.2") -> None:
    global _MATCH_REGISTRY, _UDP_MATCH_PORT, _UDP_DEFAULT_HOST
    _MATCH_REGISTRY = registry
    _UDP_MATCH_PORT = int(udp_port or 10100)
    if default_host:
        _UDP_DEFAULT_HOST = str(default_host)


def set_tcp_client_local_host(local_ip: str, aid: int = 0) -> None:
    global _LAST_LOCAL_HOST
    if local_ip and local_ip != "0.0.0.0":
        _LAST_LOCAL_HOST = str(local_ip)
        if aid:
            _AID_LOCAL_HOST[int(aid)] = str(local_ip)


def _get_udp_server_addr(aid: int = 0) -> str:
    host = _AID_LOCAL_HOST.get(int(aid)) if aid else None
    if not host:
        host = _LAST_LOCAL_HOST or _UDP_DEFAULT_HOST
    return f"{host}:{_UDP_MATCH_PORT}"


def _clear_user_match(aid: int) -> None:
    if _MATCH_REGISTRY is not None and aid:
        try:
            _MATCH_REGISTRY.drop_user(int(aid), notify=True)
        except Exception:
            pass


def _allocate_match_suss_ntfs(
    member_ids,
    db,
    map_id: int = 1,
    game_mode: int = 1,
    match_mode: int = 1,
    cmd: int = 3,
    sub_cmd: int = 5,
):
    from protocol.json_builder import build_tcp_matchmaking_suss_ntf_data
    from protocol.udp_match import MatchRegistry

    reg = _MATCH_REGISTRY
    if reg is None:
        reg = MatchRegistry()

    clean_ids = [int(m) for m in (member_ids or []) if m]
    players = []
    for uid in clean_ids:
        reg.drop_user(uid, notify=True)
        acc = db.get_by_id(uid, fallback_default=False) if hasattr(db, "get_by_id") else None
        if isinstance(acc, dict):
            if "uid" not in acc:
                acc = {**acc, "uid": int(acc.get("account_id") or uid)}
            players.append(acc)
        else:
            players.append({"account_id": uid, "uid": uid})

    # Free Fire 1.16.0 has Battle Royale modes only (1=BR, 2=SpeedRoyale, 101=PVE Hyakki)
    if game_mode not in (1, 2, 101):
        game_mode = 1
    if map_id not in (1, 2, 3):
        map_id = 1

    rec = reg.allocate_match(
        map_id=map_id,
        game_mode=game_mode,
        match_mode=match_mode or 1,
        players=players,
    )
    ntf_by_uid = {}
    for uid in clean_ids:
        token = rec["tokens"].get(uid, f"prep_{rec['room_id']}_{uid}")
        data = build_tcp_matchmaking_suss_ntf_data(
            server_addr=_get_udp_server_addr(uid),
            secret=rec["secret_hex"],
            match_id=rec["room_id"],
            prepare_token=token,
            map_id=rec["map_id"],
            game_mode=rec["game_mode"],
            match_mode=rec["match_mode"],
            sleep_ms=0,
        )
        ntf_by_uid[uid] = pack_tcp_ntf(cmd, sub_cmd, data)
    return rec, ntf_by_uid


def parse_tcp_request(sub_cmd: int, payload: bytes) -> tuple:
    """
    Parse FF 1.16.0 TCP request payload, supporting both TCP_ReqHolder
    ({"cmd": <subcmd>, "data": "<json string>"}) and direct JSON objects.
    Returns (resolved_sub_cmd: int, inner_dict: dict).
    """
    if not payload:
        return int(sub_cmd), {}
    text = payload.decode("utf-8", errors="ignore").strip()
    if not text:
        return int(sub_cmd), {}
    try:
        outer = json.loads(text)
    except Exception:
        return int(sub_cmd), {}

    if not isinstance(outer, dict):
        return int(sub_cmd), {}

    if "cmd" in outer and ("data" in outer or len(outer) <= 2):
        resolved_sub = int(outer.get("cmd", sub_cmd) or sub_cmd)
        raw_data = outer.get("data", "")
        if isinstance(raw_data, dict):
            return resolved_sub, raw_data
        if isinstance(raw_data, str) and raw_data.strip():
            try:
                parsed_inner = json.loads(raw_data)
                if isinstance(parsed_inner, dict):
                    return resolved_sub, parsed_inner
            except Exception:
                pass
        return resolved_sub, {}

    return int(sub_cmd), outer


def extract_account_id_from_auth(token_str: str, db) -> int:
    """Extract account_id from Cmd=1 TCP auth payload (e.g. token_<id>_<ts>)."""
    clean = (token_str or "").strip()
    if clean.lower().startswith("bearer "):
        clean = clean[7:].strip()

    # Check raw JSON auth payloads as well as token_<id>_<ts> strings
    if clean.startswith("{"):
        try:
            obj = json.loads(clean)
            if isinstance(obj, dict):
                if str(obj.get("account_id", "")).isdigit():
                    aid = int(obj["account_id"])
                    if db.get_by_id(aid, fallback_default=False):
                        return aid
                clean = str(obj.get("token", "") or obj.get("login_token", "")).strip()
        except Exception:
            pass

    if clean.startswith("token_"):
        parts = clean.split("_")
        if len(parts) >= 2 and parts[1].isdigit():
            aid = int(parts[1])
            if db.get_by_id(aid, fallback_default=False):
                return aid

    # Fallback: check exact token digits if client passed raw account_id
    if clean.isdigit():
        aid = int(clean)
        if db.get_by_id(aid, fallback_default=False):
            return aid

    return 100000001


class TcpLobbyManager:
    """Thread-safe per-server manager for TCP sessions, Presence, Groups, and Custom Rooms."""

    def __init__(self):
        self._lock = threading.RLock()
        self._sessions = {}         # account_id -> set(socket)
        self._sock_to_account = {}  # socket -> account_id
        self._groups = {}           # group_id -> dict
        self._acc_group = {}        # account_id -> group_id
        self._rooms = {}            # room_id -> dict
        self._acc_room = {}         # account_id -> room_id
        self._next_group_id = 1001
        self._next_room_id = 2001

    def register_session(self, client_sock, account_id: int):
        aid = int(account_id)
        with self._lock:
            old_aid = self._sock_to_account.get(client_sock)
            if old_aid is not None and old_aid != aid:
                socks = self._sessions.get(old_aid)
                if socks:
                    socks.discard(client_sock)
                    if not socks:
                        self._sessions.pop(old_aid, None)
            self._sock_to_account[client_sock] = aid
            self._sessions.setdefault(aid, set()).add(client_sock)

    def unregister_session(self, client_sock, db):
        pushes = []
        with self._lock:
            aid = self._sock_to_account.pop(client_sock, None)
            if aid is None:
                return
            socks = self._sessions.get(aid)
            if socks:
                socks.discard(client_sock)
                if not socks:
                    self._sessions.pop(aid, None)
                else:
                    # Another active socket still belongs to this account
                    return
            _, g_pushes = self._leave_group_locked(aid, db, reason=1)
            pushes.extend(g_pushes)
            _, r_pushes = self._leave_room_locked(aid)
            pushes.extend(r_pushes)
        self._dispatch_pushes(pushes)

    def get_online_ids(self) -> set:
        with self._lock:
            return set(self._sessions.keys())

    def _dispatch_pushes(self, pushes: list):
        """Send [(target_account_ids, packet_bytes), ...] outside lock safely."""
        for target_ids, pkt in pushes:
            with self._lock:
                targets = []
                for tid in target_ids:
                    for s in self._sessions.get(int(tid), ()):
                        targets.append(s)
            for s in targets:
                try:
                    s.sendall(pkt)
                except Exception:
                    pass

    def _build_group_view_locked(self, group_state: dict, db) -> dict:
        members_data = []
        for aid in group_state["members"]:
            acc = db.get_by_id(aid) or {"account_id": aid}
            members_data.append(
                build_tcp_group_member_info(
                    acc,
                    ready=bool(group_state["ready"].get(aid, True)),
                    join_time=int(group_state["join_times"].get(aid, group_state["created_at"])),
                )
            )
        return build_tcp_group_info_data(group_state, members_data)

    def _leave_group_locked(self, account_id: int, db, reason: int = 0):
        """Remove player from current group; returns (reply_for_leaver, peer_pushes)."""
        aid = int(account_id)
        gid = self._acc_group.pop(aid, None)
        if not gid or gid not in self._groups:
            dismiss_pkt = pack_tcp_ntf(5, 13, build_tcp_group_dismiss_ntf(aid, gid or 0, reason))
            return pack_tcp_ntf(5, 7, None) + dismiss_pkt, []

        grp = self._groups[gid]
        if aid in grp["members"]:
            grp["members"].remove(aid)
        grp["ready"].pop(aid, None)
        grp["join_times"].pop(aid, None)

        remaining = list(grp["members"])
        if not remaining:
            self._groups.pop(gid, None)
            dismiss_pkt = pack_tcp_ntf(5, 13, build_tcp_group_dismiss_ntf(aid, gid, reason))
            return pack_tcp_ntf(5, 7, None) + dismiss_pkt, []

        group_view = self._build_group_view_locked(grp, db)
        leave_ntf = build_tcp_group_leave_ntf_data(aid, group_view, reason=reason)
        leave_pkt = pack_tcp_ntf(5, 8, leave_ntf)
        self_clear = pack_tcp_ntf(5, 13, build_tcp_group_dismiss_ntf(aid, gid, reason))
        return pack_tcp_ntf(5, 7, None) + self_clear, [(remaining, leave_pkt)]

    def _remove_player_from_room_locked(self, room: dict, aid: int) -> dict:
        removed_info = None
        new_groups = []
        for grp in room.get("groups", []):
            kept_members = []
            for m in grp.get("members", []):
                if int(m["account_id"]) == int(aid):
                    removed_info = m
                else:
                    kept_members.append(m)
            if kept_members:
                grp["members"] = kept_members
                new_groups.append(grp)
        room["groups"] = new_groups

        kept_specs = []
        for s in room.get("spectators", []):
            if int(s["account_id"]) == int(aid):
                removed_info = s
            else:
                kept_specs.append(s)
        room["spectators"] = kept_specs
        return removed_info

    def _room_member_ids_locked(self, room: dict) -> list:
        ids = []
        for grp in room.get("groups", []):
            for m in grp.get("members", []):
                ids.append(int(m["account_id"]))
        for s in room.get("spectators", []):
            ids.append(int(s["account_id"]))
        return ids

    def _leave_room_locked(self, account_id: int):
        aid = int(account_id)
        rid = self._acc_room.pop(aid, None)
        if not rid or rid not in self._rooms:
            return pack_tcp_ntf(14, 8, None), []

        room = self._rooms[rid]
        removed_info = self._remove_player_from_room_locked(room, aid) or {
            "group_id": 0,
            "account_id": aid,
            "nickname": "Player",
            "join_time": int(time.time()),
        }
        remaining = self._room_member_ids_locked(room)

        if int(room["owner"]) == aid or not remaining:
            self._rooms.pop(rid, None)
            for rem_id in remaining:
                self._acc_room.pop(rem_id, None)
            dismiss_pkt = pack_tcp_ntf(14, 8, None)
            pushes = [(remaining, dismiss_pkt)] if remaining else []
            return dismiss_pkt, pushes

        room_view = build_tcp_custom_room_info(room)
        leave_ntf = pack_tcp_ntf(14, 7, {"leaver_info": removed_info, "room_info": room_view})
        return leave_ntf, [(remaining, leave_ntf)]

    def handle_packet(self, cmd: int, sub_cmd: int, payload: bytes, account_id: int, db) -> bytes:
        """Process a single TCP packet (Cmd >= 3) and return response bytes."""
        req_sub, inner = parse_tcp_request(sub_cmd, payload)
        aid = int(account_id)
        account = db.get_by_id(aid) or {"account_id": aid}
        pushes = []

        if cmd == 3:  # MatchMaking (BR only; no CS mode)
            if req_sub == 10:  # LATESTGAMEINFO -> null (no abandoned match to rejoin)
                return pack_tcp_ntf(3, 10, None)
            if req_sub == 7:  # GAMEOPENINGINFO
                return pack_tcp_ntf(3, 7, build_tcp_game_opening_info_ntf_data())
            if req_sub in (1, 3):  # START (1) / GROUPSTART (3)
                req_d = inner if isinstance(inner, dict) else {}
                map_id = int(req_d.get("map_id") or 1)
                game_mode = int(req_d.get("game_mode") or 1)
                match_mode = 2 if req_d.get("is_ranking_match") else 1
                member_ids = [aid] if aid else []
                if req_sub == 3 and aid:
                    gid = self._acc_group.get(aid)
                    grp = self._groups.get(gid) if gid else None
                    if grp and grp.get("members"):
                        member_ids = list(grp["members"])
                _, ntf_by_uid = _allocate_match_suss_ntfs(
                    member_ids or ([aid] if aid else [1]),
                    db,
                    map_id=map_id,
                    game_mode=game_mode,
                    match_mode=match_mode,
                    cmd=3,
                    sub_cmd=5,
                )
                target_uid = aid if (aid and aid in ntf_by_uid) else (next(iter(ntf_by_uid), 0))
                other_pushes = [([uid], pkt) for uid, pkt in ntf_by_uid.items() if uid != target_uid]
                if other_pushes:
                    self._dispatch_pushes(other_pushes)
                my_suss = ntf_by_uid.get(target_uid, b"")
                return pack_tcp_ntf(3, req_sub, None) + my_suss
            if req_sub in (6, 9):  # DROPMATCH, CLEARINGAMESTATUS
                _clear_user_match(aid)
                return pack_tcp_ntf(3, req_sub, None)
            if req_sub in (2, 4):  # CANCEL, GROUPCANCEL
                return pack_tcp_ntf(3, req_sub, None)
            return pack_tcp_ntf(3, req_sub or 1, None)

        if cmd == 4:  # MatchStats
            return pack_ntf_or_matchstats(account, req_sub)

        if cmd == 5:  # Group (EGroupSubCmd 1..18)
            with self._lock:
                if req_sub == 1:  # CREATE
                    # Clean up any stale group membership before creating
                    if aid in self._acc_group:
                        _, old_pushes = self._leave_group_locked(aid, db, reason=0)
                        pushes.extend(old_pushes)
                    gid = self._next_group_id
                    self._next_group_id += 1
                    now = int(time.time())
                    grp = {
                        "group_id": gid,
                        "leader_id": aid,
                        "region": str(account.get("region", "IND")),
                        "members": [aid],
                        "ready": {aid: True},
                        "join_times": {aid: now},
                        "created_at": now,
                        "group_mode": max(1, int(inner.get("group_mode", 4) or 4)),
                        "auto_group": True,
                        "is_ranking_match": bool(inner.get("is_ranking_match", False)),
                        "map_id": int(inner.get("map_id", 1) or 1),
                        "game_mode": int(inner.get("game_mode", 1) or 1),
                    }
                    self._groups[gid] = grp
                    self._acc_group[aid] = gid
                    reply = pack_tcp_ntf(5, 1, self._build_group_view_locked(grp, db))

                elif req_sub == 2:  # INVITE
                    invitee_id = int(inner.get("invitee_id", 0) or 0)
                    gid = self._acc_group.get(aid)
                    grp = self._groups.get(gid) if gid else None
                    if grp and invitee_id > 0 and invitee_id != aid:
                        inviter_member = build_tcp_group_member_info(
                            account,
                            ready=bool(grp["ready"].get(aid, True)),
                            join_time=int(grp["join_times"].get(aid, int(time.time()))),
                        )
                        invite_ntf = {
                            "group_id": grp["group_id"],
                            "inviter_info": inviter_member,
                            "is_ranking_match": grp["is_ranking_match"],
                            "map_id": grp["map_id"],
                            "game_mode": grp["game_mode"],
                            "group_mode": grp["group_mode"],
                        }
                        pushes.append(([invitee_id], pack_tcp_ntf(5, 3, invite_ntf)))
                    reply = pack_tcp_ntf(5, 2, None)

                elif req_sub == 4:  # ACCEPT
                    gid = int(inner.get("group_id", 0) or 0)
                    grp = self._groups.get(gid)
                    if not grp:
                        reply = pack_tcp_ntf(5, 4, None, ret=2)  # NOGROUP
                    elif len(grp["members"]) >= max(2, int(grp.get("group_mode", 4))):
                        reply = pack_tcp_ntf(5, 4, None, ret=8)  # REACHMAXMEMBER
                    else:
                        if aid in self._acc_group and self._acc_group[aid] != gid:
                            _, old_pushes = self._leave_group_locked(aid, db, reason=0)
                            pushes.extend(old_pushes)
                        if aid not in grp["members"]:
                            grp["members"].append(aid)
                            grp["ready"][aid] = False
                            grp["join_times"][aid] = int(time.time())
                        self._acc_group[aid] = gid
                        view = self._build_group_view_locked(grp, db)
                        join_pkt = pack_tcp_ntf(5, 6, view)
                        peers = [m for m in grp["members"] if m != aid]
                        if peers:
                            pushes.append((peers, join_pkt))
                        reply = pack_tcp_ntf(5, 4, None) + join_pkt

                elif req_sub == 5:  # REFUSE
                    reply = pack_tcp_ntf(5, 5, None)

                elif req_sub == 7:  # LEAVE
                    reply, leave_pushes = self._leave_group_locked(aid, db, reason=0)
                    pushes.extend(leave_pushes)

                elif req_sub == 9:  # START
                    gid = int(inner.get("group_id", 0) or 0) or self._acc_group.get(aid)
                    grp = self._groups.get(gid)
                    if not grp:
                        reply = pack_tcp_ntf(5, 9, None, ret=2)
                    else:
                        view = self._build_group_view_locked(grp, db)
                        start_ntf = pack_tcp_ntf(5, 10, view)
                        members = list(grp.get("members") or [aid])
                        _, ntf_by_uid = _allocate_match_suss_ntfs(
                            members,
                            db,
                            map_id=int(grp.get("map_id") or 1),
                            game_mode=int(grp.get("game_mode") or 1),
                            match_mode=2 if grp.get("is_ranking_match") else 1,
                        )
                        peers = [m for m in grp["members"] if m != aid]
                        if peers:
                            pushes.append((peers, start_ntf))
                            for m in peers:
                                if m in ntf_by_uid:
                                    pushes.append(([m], ntf_by_uid[m]))
                        reply = pack_tcp_ntf(5, 9, view) + start_ntf + ntf_by_uid.get(aid, b"")

                elif req_sub == 11:  # STOP
                    gid = int(inner.get("group_id", 0) or 0) or self._acc_group.get(aid)
                    grp = self._groups.get(gid)
                    if not grp:
                        reply = pack_tcp_ntf(5, 11, None)
                    else:
                        view = self._build_group_view_locked(grp, db)
                        stoper_info = build_tcp_group_member_info(
                            account,
                            ready=bool(grp["ready"].get(aid, True)),
                            join_time=int(grp["join_times"].get(aid, int(time.time()))),
                        )
                        stop_ntf = pack_tcp_ntf(5, 12, build_tcp_group_stop_ntf_data(stoper_info, view))
                        peers = [m for m in grp["members"] if m != aid]
                        if peers:
                            pushes.append((peers, stop_ntf))
                        reply = pack_tcp_ntf(5, 11, None) + stop_ntf

                elif req_sub == 14:  # GROUPINFO
                    gid = int(inner.get("group_id", 0) or 0) or self._acc_group.get(aid)
                    grp = self._groups.get(gid)
                    if not grp:
                        reply = pack_tcp_ntf(5, 14, None, ret=2)
                    else:
                        reply = pack_tcp_ntf(5, 14, self._build_group_view_locked(grp, db))

                elif req_sub == 15:  # READY
                    gid = int(inner.get("group_id", 0) or 0) or self._acc_group.get(aid)
                    grp = self._groups.get(gid)
                    if not grp:
                        reply = pack_tcp_ntf(5, 15, None, ret=2)
                    else:
                        if "ready" in inner:
                            grp["ready"][aid] = bool(inner["ready"])
                        else:
                            grp["ready"][aid] = not bool(grp["ready"].get(aid, False))
                        view = self._build_group_view_locked(grp, db)
                        peers = [m for m in grp["members"] if m != aid]
                        if peers:
                            pushes.append((peers, pack_tcp_ntf(5, 16, view)))
                        reply = pack_tcp_ntf(5, 15, view)

                elif req_sub == 17:  # CHANGE
                    gid = int(inner.get("group_id", 0) or 0) or self._acc_group.get(aid)
                    grp = self._groups.get(gid)
                    if not grp:
                        reply = pack_tcp_ntf(5, 17, None, ret=2)
                    else:
                        if "auto_group" in inner:
                            grp["auto_group"] = bool(inner["auto_group"])
                        if int(inner.get("group_mode", 0) or 0) > 0:
                            grp["group_mode"] = int(inner["group_mode"])
                        change_ntf = build_tcp_group_change_ntf_data(grp)
                        change_pkt = pack_tcp_ntf(5, 18, change_ntf)
                        peers = [m for m in grp["members"] if m != aid]
                        if peers:
                            pushes.append((peers, change_pkt))
                        reply = pack_tcp_ntf(5, 17, change_ntf) + change_pkt

                else:
                    reply = pack_tcp_ntf(5, req_sub, None)

            if pushes:
                self._dispatch_pushes(pushes)
            return reply

        if cmd == 6:  # Friend
            return pack_tcp_ntf(6, req_sub or 1, None)

        if cmd == 7:  # Mail
            return pack_tcp_ntf(7, req_sub or 1, build_tcp_mail_push_ntf(0))

        if cmd == 8:  # Inventory
            return pack_tcp_ntf(8, req_sub or 2, build_tcp_inventory_wallet_update_ntf(account))

        if cmd == 9:  # Backpack (ONLY non-TCP_NtfHolder message on Lobby TCP)
            return pack_tcp_direct(9, build_backpack_res_json(account))

        if cmd == 10:  # Activity
            return pack_tcp_ntf(10, req_sub or 1, build_tcp_activity_update_ntf())

        if cmd == 12:  # Clan
            return pack_tcp_ntf(12, req_sub or 1, None)

        if cmd == 13:  # AvatarProfile
            if req_sub == 2:
                return pack_tcp_ntf(13, 2, build_tcp_profile_new_skill_ntf(101))
            return pack_tcp_ntf(13, req_sub or 1, None)

        if cmd == 14:  # CustomRoom (ECustomRoomSubCmd 1..16)
            with self._lock:
                if req_sub == 1:  # ROOMLIST
                    filter_rid = int(inner.get("room_id", 0) or 0)
                    if filter_rid > 0:
                        rooms = [self._rooms[filter_rid]] if filter_rid in self._rooms else []
                    else:
                        rooms = list(self._rooms.values())
                    reply = pack_tcp_ntf(14, 1, build_tcp_custom_room_list_res(rooms))

                elif req_sub == 2:  # CREATE
                    if aid in self._acc_room:
                        _, old_r_pushes = self._leave_room_locked(aid)
                        pushes.extend(old_r_pushes)
                    rid = self._next_room_id
                    self._next_room_id += 1
                    now = int(time.time())
                    player_info = {
                        "group_id": 1,
                        "account_id": aid,
                        "nickname": str(account.get("nickname", "Player")),
                        "join_time": now,
                    }
                    room = {
                        "id": rid,
                        "name": str(inner.get("room_name", "") or f"{account.get('nickname', 'Room')}'s Room"),
                        "code": str(inner.get("code", "") or ""),
                        "owner": aid,
                        "map_id": int(inner.get("map_id", 1) or 1),
                        "game_mode": int(inner.get("game_mode", 1) or 1),
                        "group_mode": max(1, int(inner.get("group_mode", 1) or 1)),
                        "max_member_num": max(1, int(inner.get("max_member_num", 48) or 48)),
                        "max_spectator_num": max(0, int(inner.get("max_spectator_num", 2) or 2)),
                        "status": 0,
                        "banner": int(account.get("banner_id", 901000001)),
                        "color": 0,
                        "icon": int(account.get("head_pic", 902000004)),
                        "groups": [{"id": 1, "join_time": now, "members": [player_info]}],
                        "spectators": [],
                    }
                    self._rooms[rid] = room
                    self._acc_room[aid] = rid
                    reply = pack_tcp_ntf(14, 2, build_tcp_custom_room_info(room))

                elif req_sub == 3:  # JOIN
                    rid = int(inner.get("room_id", 0) or 0)
                    code = str(inner.get("code", "") or "")
                    room = self._rooms.get(rid)
                    if not room:
                        reply = pack_tcp_ntf(14, 3, None, ret=1)  # NOROOM
                    elif room.get("code") and code != room["code"]:
                        reply = pack_tcp_ntf(14, 3, None, ret=10)  # INVALIDCODE
                    else:
                        cur_members = sum(len(g.get("members", [])) for g in room.get("groups", []))
                        if cur_members >= int(room.get("max_member_num", 48)):
                            reply = pack_tcp_ntf(14, 3, None, ret=2)  # REACHMAXMEMBERS
                        else:
                            self._remove_player_from_room_locked(room, aid)
                            now = int(time.time())
                            target_gid = int(inner.get("group_id", 0) or 0)
                            if target_gid <= 0:
                                target_gid = len(room["groups"]) + 1
                            pinfo = {
                                "group_id": target_gid,
                                "account_id": aid,
                                "nickname": str(account.get("nickname", "Player")),
                                "join_time": now,
                            }
                            existing_grp = next((g for g in room["groups"] if int(g["id"]) == target_gid), None)
                            if existing_grp:
                                existing_grp["members"].append(pinfo)
                            else:
                                room["groups"].append({"id": target_gid, "join_time": now, "members": [pinfo]})
                            self._acc_room[aid] = rid
                            room_view = build_tcp_custom_room_info(room)
                            peers = [m for m in self._room_member_ids_locked(room) if m != aid]
                            if peers:
                                pushes.append((peers, pack_tcp_ntf(14, 5, room_view)))
                            reply = pack_tcp_ntf(14, 3, room_view)

                elif req_sub == 4:  # SPECTATE
                    rid = int(inner.get("room_id", 0) or 0)
                    code = str(inner.get("code", "") or "")
                    room = self._rooms.get(rid)
                    if not room:
                        reply = pack_tcp_ntf(14, 4, None, ret=1)
                    elif room.get("code") and code != room["code"]:
                        reply = pack_tcp_ntf(14, 4, None, ret=10)
                    elif len(room.get("spectators", [])) >= int(room.get("max_spectator_num", 2)):
                        reply = pack_tcp_ntf(14, 4, None, ret=3)  # REACHMAXSPECTATORS
                    else:
                        self._remove_player_from_room_locked(room, aid)
                        sinfo = {
                            "group_id": 0,
                            "account_id": aid,
                            "nickname": str(account.get("nickname", "Player")),
                            "join_time": int(time.time()),
                        }
                        room["spectators"].append(sinfo)
                        self._acc_room[aid] = rid
                        room_view = build_tcp_custom_room_info(room)
                        peers = [m for m in self._room_member_ids_locked(room) if m != aid]
                        if peers:
                            pushes.append((peers, pack_tcp_ntf(14, 5, room_view)))
                        reply = pack_tcp_ntf(14, 4, room_view)

                elif req_sub == 6:  # LEAVE
                    reply, leave_pushes = self._leave_room_locked(aid)
                    pushes.extend(leave_pushes)

                elif req_sub == 9:  # KICK
                    rid = self._acc_room.get(aid)
                    room = self._rooms.get(rid) if rid else None
                    kick_aid = int(inner.get("kick_account_id", 0) or 0)
                    if not room:
                        reply = pack_tcp_ntf(14, 9, None, ret=5)
                    elif int(room["owner"]) != aid:
                        reply = pack_tcp_ntf(14, 9, None, ret=12)  # NOTOWNER
                    elif kick_aid <= 0 or kick_aid == aid:
                        reply = pack_tcp_ntf(14, 9, None, ret=11)  # CANNOTKICK
                    else:
                        kicked_info = self._remove_player_from_room_locked(room, kick_aid)
                        self._acc_room.pop(kick_aid, None)
                        room_view = build_tcp_custom_room_info(room)
                        kick_pkt = pack_tcp_ntf(14, 10, {
                            "kick_player_info": kicked_info or {"group_id": 0, "account_id": kick_aid, "nickname": "", "join_time": 0},
                            "room_info": room_view,
                        })
                        targets = [m for m in self._room_member_ids_locked(room) if m != aid] + [kick_aid]
                        pushes.append((targets, kick_pkt))
                        reply = kick_pkt

                elif req_sub == 12:  # ROOMINFO
                    rid = int(inner.get("room_id", 0) or 0) or self._acc_room.get(aid)
                    room = self._rooms.get(rid)
                    if not room:
                        reply = pack_tcp_ntf(14, 12, None, ret=1)
                    else:
                        reply = pack_tcp_ntf(14, 5, build_tcp_custom_room_info(room))

                elif req_sub == 13:  # CHANGE
                    rid = int(inner.get("room_id", 0) or 0) or self._acc_room.get(aid)
                    room = self._rooms.get(rid)
                    if not room:
                        reply = pack_tcp_ntf(14, 13, None, ret=1)
                    elif int(room["owner"]) != aid:
                        reply = pack_tcp_ntf(14, 13, None, ret=12)
                    else:
                        for key, rkey in (
                            ("room_name", "name"),
                            ("code", "code"),
                            ("map_id", "map_id"),
                            ("game_mode", "game_mode"),
                            ("group_mode", "group_mode"),
                            ("max_member_num", "max_member_num"),
                            ("max_spectator_num", "max_spectator_num"),
                        ):
                            if key in inner and inner[key] not in (None, ""):
                                room[rkey] = inner[key]
                        room_view = build_tcp_custom_room_info(room)
                        ntf = pack_tcp_ntf(14, 5, room_view)
                        peers = [m for m in self._room_member_ids_locked(room) if m != aid]
                        if peers:
                            pushes.append((peers, ntf))
                        reply = ntf

                elif req_sub == 11:  # START
                    rid = int(inner.get("room_id", 0) or 0) or self._acc_room.get(aid)
                    room = self._rooms.get(rid)
                    if not room:
                        reply = pack_tcp_ntf(14, 11, None, ret=1)  # NOROOM
                    elif int(room["owner"]) != aid:
                        reply = pack_tcp_ntf(14, 11, None, ret=12)  # NOTOWNER
                    else:
                        member_ids = self._room_member_ids_locked(room) or ([aid] if aid else [1])
                        room["status"] = 1
                        _, ntf_by_uid = _allocate_match_suss_ntfs(
                            member_ids,
                            db,
                            map_id=int(room.get("map_id") or 1),
                            game_mode=int(room.get("game_mode") or 1),
                            match_mode=1,
                            cmd=14,
                            sub_cmd=16,
                        )
                        for uid, pkt in ntf_by_uid.items():
                            if uid != aid:
                                pushes.append(([uid], pkt))
                        my_suss = ntf_by_uid.get(aid, b"")
                        reply = pack_tcp_ntf(14, 11, None) + my_suss

                elif req_sub == 15:  # DROPMATCH
                    _clear_user_match(aid)
                    rid = self._acc_room.get(aid)
                    room = self._rooms.get(rid) if rid else None
                    if room and int(room.get("owner", 0)) == aid:
                        room["status"] = 0
                    reply = pack_tcp_ntf(14, 15, None)

                else:
                    reply = pack_tcp_ntf(14, req_sub, None)

            if pushes:
                self._dispatch_pushes(pushes)
            return reply

        if cmd == 15:  # Presence
            req_ids = inner.get("account_ids") or [aid]
            return pack_tcp_ntf(15, 1, build_tcp_presence_list_res(req_ids, db, self.get_online_ids()))

        return pack_tcp_ntf(cmd, req_sub, None)


def pack_ntf_or_matchstats(account: dict, req_sub: int) -> bytes:
    """Pack MatchStats TCP_NtfHolder payload."""
    return pack_tcp_ntf(4, req_sub or 1, build_tcp_match_stats_ntf_data(account))
