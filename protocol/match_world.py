"""Free Fire 1.16.0 Battle Royale Match World, Terrain, Plane, Loot & Native Bot Simulation.

Uses real Waiting Island & Bermuda geometry/spawns extracted from Free Fire.apk
(level4/level5/level6 + decrypted APK config CSVs) into database/world_bermuda.json.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from protocol.match_codecs import (
    AI_TYPE_BOT,
    CMD_RUDP_ADD_PICKUP,
    CMD_RUDP_AI_JOIN,
    CMD_RUDP_BATTLE_START,
    CMD_RUDP_BIND_PRI,
    CMD_RUDP_CHANGE_INVENTORY_ON_HAND,
    CMD_RUDP_DEAD,
    CMD_RUDP_DEL_PICKUP,
    CMD_RUDP_DROP_INVENTORY,
    CMD_RUDP_EQUIPMENT_CHANGED,
    CMD_RUDP_FORCE_SYNC_PLAYER_STATE,
    CMD_RUDP_GETOFF_VEHICLE,
    CMD_RUDP_GETON_VEHICLE,
    CMD_RUDP_INIT_VEHICLE_STATE,
    CMD_RUDP_MATCH_END,
    CMD_RUDP_NOTIFY_AI_INFO,
    CMD_RUDP_OPEN_DOOR,
    CMD_RUDP_PICKUP_INVENTORY,
    CMD_RUDP_PLAYER_JOIN,
    CMD_RUDP_SAFE_ZONE_CHANGE,
    CMD_RUDP_SHOW_DAMAGE,
    CMD_RUDP_START_FIRE,
    CMD_RUDP_START_RELOAD,
    CMD_RUDP_STOP_FIRE,
    CMD_RUDP_STOP_RELOAD,
    CMD_RUDP_SYNC_DYNAMIC_CONTAINER_INFO,
    CMD_RUDP_SYNC_SCENE_INFO,
    CMD_RUDP_TAKE_DAMAGE,
    CMD_RUDP_USE_INVENTORY,
    CMD_RUDP_VAR_SYNC_GRI_DATA,
    CMD_RUDP_VAR_SYNC_PRI_DATA,
    CMD_UDP_PLAYER_STATE_SYNC,
    CMD_UDP_SYNC_AI_MOVE,
    CMD_UDP_SYNC_AI_SKILL,
    CMD_UDP_VEHICLE_STATE_SYNC,
    CMD_RUDP_SYNC_SCENEPICKUP_INFO,
    PHYSX_DEAD,
    PHYSX_DRIVE,
    PHYSX_FALLING,
    PHYSX_HITFLY,
    PHYSX_NORMAL,
    PHYSX_ONBOARD,
    PHYSX_PARACHUTE,
    PHYSX_SKYDIVE,
    PHYSX_SWIMMING,
    PRI_ENTITY_AI_BOT,
    PRI_ENTITY_DOOR,
    PRI_ENTITY_PLAYER,
    PRI_ENTITY_VEHICLE,
    VAR_UINT8,
    VAR_UINT32,
    build_ai_pri_entries,
    build_bot_profile,
    build_door_pri_entries,
    build_player_pri_entries,
    build_s2c_add_pickup_res,
    build_s2c_ai_info,
    build_s2c_ai_join_res,
    build_s2c_bind_pri_res,
    build_s2c_change_inventory_on_hand_res,
    build_s2c_dead_res,
    build_s2c_del_pickup_res,
    build_s2c_drop_inventory_res,
    build_s2c_equipment_changed_res,
    build_s2c_force_sync_player_state_res,
    build_s2c_get_off_vehicle_res,
    build_s2c_get_on_vehicle_res,
    build_s2c_init_vehicle_state_res,
    build_s2c_open_door_res,
    build_s2c_pickup_inventory_res,
    build_s2c_player_join_res,
    build_s2c_safe_zone_changed,
    build_s2c_show_damage_res,
    build_s2c_start_fire_res,
    build_s2c_start_reload_res,
    build_s2c_stop_fire_res,
    build_s2c_stop_reload_res,
    build_s2c_sync_ai_move_res,
    build_s2c_sync_ai_skill_res,
    build_s2c_sync_dynamic_container_info_res,
    build_s2c_sync_scene_info_res,
    build_s2c_sync_scene_pickup_info_res,
    build_s2c_take_damage_res,
    build_s2c_use_inventory_res,
    build_s2c_var_sync_gri_data,
    build_s2c_var_sync_pri_data,
    build_s2c_vehicle_state_res,
    build_vehicle_pri_entries,
    from_pos_mm,
    pack_player_state_raw,
    to_pos_mm,
    _i16,
)


WORLD_JSON_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "database",
    "world_bermuda.json",
)

# Authentic FF 1.16.0 BR loot pool (verified IDs from config__itemtable / weapontable / consumabletable / equipmenttable)
# Format: (data_id, count, weight, pair_ammo_id, pair_ammo_count)
WEAPON_LOOT_POOL: Tuple[Tuple[int, int, int, int, int], ...] = (
    (2, 1, 14, 201, 30),    # M4A1 + AR ammo
    (6, 1, 14, 201, 30),    # AK + AR ammo
    (12, 1, 12, 201, 30),   # SCAR + AR ammo
    (7, 1, 12, 205, 30),    # UMP + SMG ammo
    (8, 1, 14, 205, 30),    # MP5 + SMG ammo
    (15, 1, 10, 205, 25),   # MP40 + SMG ammo
    (13, 1, 10, 205, 25),   # VSS + SMG ammo
    (14, 1, 9, 201, 30),    # Groza + AR ammo
    (11, 1, 8, 201, 30),    # M14 + AR ammo
    (21, 1, 7, 203, 10),    # Kar98k + Sniper ammo
    (18, 1, 8, 201, 20),    # SKS + AR ammo
    (5, 1, 10, 204, 10),    # M1014 + SG ammo
    (20, 1, 9, 204, 8),     # M1873 + SG ammo
    (10, 1, 8, 202, 15),    # G18 + HG ammo
    (3, 1, 8, 202, 15),     # USP + HG ammo
    (9, 1, 7, 202, 12),     # Desert Eagle + HG ammo
)

SUPPLY_LOOT_POOL: Tuple[Tuple[int, int, int], ...] = (
    (102, 1, 22),   # Med Kit (+75 HP)
    (101, 2, 18),   # Bandage
    (201, 30, 18),  # AR Ammo
    (205, 30, 16),  # SMG Ammo
    (204, 10, 10),  # SG Ammo
    (203, 10, 8),   # Sniper Ammo
    (301, 1, 9),    # Vest Lv1
    (302, 1, 7),    # Vest Lv2
    (303, 1, 4),    # Vest Lv3
    (304, 1, 9),    # Helmet Lv1
    (305, 1, 6),    # Helmet Lv2
    (306, 1, 4),    # Helmet Lv3
    (401, 1, 9),    # Backpack Lv1
    (402, 1, 7),    # Backpack Lv2
    (403, 1, 4),    # Backpack Lv3
    (601, 1, 8),    # Frag Grenade
    (603, 1, 6),    # Smoke Grenade
)

# How bots are spawned: "ai" = CMD 103 NetworkAIPawn (authentic Free Fire bot entity, walking animations, no teaming),
# "player" = CMD 101 player pawns.
BOT_SPAWN_MODE = "ai"

BOT_NAMES: Tuple[str, ...] = (
    "Alex_FF", "Kenshin99", "ShadowFox", "Viper_BR", "NovaStrike",
    "Raptor_07", "PhantomX", "ZeroCool", "BlazeKing", "TitanWolf",
    "Cobalt_14", "HawkEye", "SniperAce", "Maverick_", "GhostRider",
    "DeltaSix", "Kobra_ID", "Puma2018", "TangoDown", "LynxFire",
    "StormBreaker", "ApexHunter", "Raven_9", "VortexBR", "Falcon_X",
    "RogueOne", "IronClaw", "Dagger_77", "Cyclone_", "Orion_BR",
)


def _weighted_choice(rng: random.Random, pool: Sequence[tuple], weight_idx: int) -> tuple:
    total = sum(entry[weight_idx] for entry in pool)
    pick = rng.uniform(0.0, total)
    acc = 0.0
    for entry in pool:
        acc += entry[weight_idx]
        if pick <= acc:
            return entry
    return pool[-1]


class BermudaWorldData:
    """Read-only repository of real APK terrain, airlines, loot spots, vehicles, and bot spawns."""

    def __init__(self, json_path: str = WORLD_JSON_PATH):
        self.loaded = False
        self.waiting_spawns: List[List[float]] = [[-40.0, 21.6, -55.0]]
        self.airlines: List[dict] = []
        self.containers: List[dict] = []
        self.mushrooms: List[dict] = []
        self.vehicle_spawns: List[List[float]] = []
        self.bot_spawns: List[List[float]] = []
        self.weapons: Dict[int, dict] = {}
        self.consumables: Dict[int, dict] = {}
        self.equipments: Dict[int, dict] = {}
        self.vehicles_cfg: List[dict] = []
        self.items_cfg: Dict[int, dict] = {}
        self._hx0 = -600.0
        self._hz0 = -1000.0
        self._hstep = 10.0
        self._hnx = 1
        self._hnz = 1
        self._hgrid: List[List[float]] = [[5.0]]

        if os.path.exists(json_path):
            self._load(json_path)

    def _load(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        wi = raw.get("waiting_island", {})
        if wi.get("spawns"):
            self.waiting_spawns = wi["spawns"]

        bm = raw.get("bermuda", {})
        self.airlines = bm.get("airlines") or []
        self.containers = bm.get("containers") or []
        self.mushrooms = bm.get("mushrooms") or []
        self.vehicle_spawns = bm.get("vehicle_spawns") or []
        self.bot_spawns = bm.get("bot_spawns") or []

        hm = bm.get("heightmap") or {}
        if hm.get("grid"):
            self._hx0 = float(hm.get("x0", -600.0))
            self._hz0 = float(hm.get("z0", -1000.0))
            self._hstep = float(hm.get("step", 10.0))
            self._hnx = int(hm.get("nx", 1))
            self._hnz = int(hm.get("nz", 1))
            self._hgrid = hm["grid"]

        cfgs = raw.get("configs", {})
        self.weapons = {int(k): v for k, v in (cfgs.get("weapons") or {}).items()}
        self.consumables = {int(k): v for k, v in (cfgs.get("consumables") or {}).items()}
        self.equipments = {int(k): v for k, v in (cfgs.get("equipments") or {}).items()}
        self.vehicles_cfg = cfgs.get("vehicles") or []
        self.items_cfg = {int(k): v for k, v in (cfgs.get("items") or {}).items()}
        self.loaded = True

    def ground_y(self, x: float, z: float) -> float:
        """Bilinear height lookup on rasterized COL_Terrain_Paradise + Main_Large_Terrain mesh."""
        if self._hnx < 2 or self._hnz < 2:
            return 10.0
        fx = (x - self._hx0) / self._hstep
        fz = (z - self._hz0) / self._hstep
        ix = max(0, min(self._hnx - 2, int(math.floor(fx))))
        iz = max(0, min(self._hnz - 2, int(math.floor(fz))))
        tx = max(0.0, min(1.0, fx - ix))
        tz = max(0.0, min(1.0, fz - iz))
        y00 = self._hgrid[iz][ix]
        y10 = self._hgrid[iz][ix + 1]
        y01 = self._hgrid[iz + 1][ix]
        y11 = self._hgrid[iz + 1][ix + 1]
        return (y00 * (1.0 - tx) + y10 * tx) * (1.0 - tz) + (y01 * (1.0 - tx) + y11 * tx) * tz

    def select_airline(self, match_seed: int) -> dict:
        if not self.airlines:
            return {
                "name": "Default",
                "start": [-81.0, 350.0, 1614.0],
                "end": [527.0, 350.0, -532.0],
                "start_jump": 0.4,
                "end_jump": 0.9,
                "duration": 60.0,
            }
        return self.airlines[int(match_seed) % len(self.airlines)]


WORLD_DATA = BermudaWorldData()


@dataclass
class PickupEntity:
    unique_id: int
    data_id: int
    count: int
    pos_m: Tuple[float, float, float]
    pos_mm: Tuple[int, int, int]
    pickup_type: int = 0
    container_obj_id: int = 0
    container_type: int = 0
    active: bool = True


@dataclass
class BotEntity:
    player_id: int
    rep_id: int
    nickname: str
    pos_m: List[float]
    rot_y_deg: float
    target_m: List[float]
    hp: int = 100
    max_hp: int = 100
    alive: bool = True
    team_index: int = 0
    weapon_id: int = 2
    path_id: int = 1
    next_move_mono: float = 0.0
    next_attack_mono: float = 0.0
    speed_mps: float = 5.4
    profile: dict = field(default_factory=dict)
    latest_raw_state: Optional[bytes] = None


@dataclass
class VehicleEntity:
    vehicle_id: int
    rep_id: int
    data_id: int
    pos_m: Tuple[float, float, float]
    pos_mm: Tuple[int, int, int]
    rot_q: Tuple[int, int, int, int] = (0, 0, 0, 1000)
    hp: int = 400
    max_hp: int = 400
    max_passenger: int = 4
    is_dead: bool = False
    seats: Dict[int, int] = field(default_factory=dict)  # seat_idx -> player_id
    latest_raw_state: Optional[bytes] = None


@dataclass
class HumanPlayerState:
    user_id: int
    player_id: int
    rep_id: int
    nickname: str
    pos_m: List[float]
    physx_state: int = PHYSX_NORMAL
    hp: int = 200
    max_hp: int = 200
    ep: int = 0
    max_ep: int = 100
    kills: int = 0
    alive: bool = True
    weapon_on_hand: int = 0
    armor_reduce: float = 0.0
    inventory: Dict[int, dict] = field(default_factory=dict)  # unique_id -> {data_id, count}
    equips: Dict[int, dict] = field(default_factory=dict)     # slot_id -> {unique_id, data_id}
    vehicle_id: int = 0
    seat_id: int = 0
    sent_pickups: Set[int] = field(default_factory=set)
    next_stream_mono: float = 0.0


EmitFn = Callable[[int, int, bytes, bool], None]  # (player_id_or_0_broadcast, cmd, payload, reliable)


class BattleRoomState:
    """Authoritative FF 1.16.0 match world simulation for one RoomID across Waiting Island & Bermuda."""

    def __init__(
        self,
        room_id: int,
        battle_id: int,
        map_id: int = 1,
        game_mode: int = 1,
        bot_count: int = 49,
        battle_start_delay: float = 35.0,
    ):
        self.room_id = int(room_id)
        self.battle_id = int(battle_id)
        self.map_id = int(map_id)
        self.game_mode = int(game_mode)
        self.rng = random.Random(self.room_id ^ 0x5F3759DF)
        self.match_seed = self.rng.randint(1, 65000)
        self.airline = dict(WORLD_DATA.select_airline(self.match_seed))
        self.airline["duration"] = 55.0
        self.airline["start_jump"] = 0.08
        self.airline["end_jump"] = 0.90

        self.battle_start_delay = float(battle_start_delay)
        self.waiting_start_mono: Optional[float] = None
        self.battle_start_mono: Optional[float] = None
        self.scene_ready_mono: Optional[float] = None
        self._world_sync_done = False
        self.battle_triggered = False

        self.players: Dict[int, HumanPlayerState] = {}
        self.bots: Dict[int, BotEntity] = {}
        self.waiting_bots: List[dict] = []
        self.pickups: Dict[int, PickupEntity] = {}
        self.vehicles: Dict[int, VehicleEntity] = {}
        self.doors: Dict[int, bool] = {}

        self._next_unique_id = 1000
        self._next_container_id = 5000
        self._next_bot_id = 1001
        self._bot_target_count = max(0, min(50, int(bot_count)))
        self._bots_spawned = False
        self._world_populated = False
        self._next_ai_broadcast_idx = 0
        self._safezone_stage = 0
        self._next_safezone_mono = 0.0
        self._match_ended = False

    def get_waiting_bots(self) -> List[dict]:
        """Courtyard bots removed in lobby so 35s timer runs cleanly and no fake bots appear."""
        return []

    def tick_waiting_bots(self, now: float) -> None:
        """No-op: lobby has no fake bots."""
        return

    def reanchor_flight(self, now: float) -> None:
        """Restart the airline clock when the client proves it is live in the battle room."""
        self.battle_start_mono = now
        if self.scene_ready_mono is None:
            self.scene_ready_mono = now
        self._next_safezone_mono = now + 180.0

    def mark_scene_ready(self, now: float) -> bool:
        """Start the airline clock the first time the client is actually in the scene.

        Returns True only on the transition, so the caller sends the world burst once.
        """
        if self.battle_start_mono is not None:
            return False
        self.battle_start_mono = now
        self.scene_ready_mono = now
        # Anchor the first safe-zone stage to the moment the player is actually in the
        # scene, not to JoinMatch (which happens before the map finishes loading).
        self._next_safezone_mono = now + 180.0
        return True

    def battle_elapsed_ms(self, now: Optional[float] = None) -> int:
        now = now if now is not None else time.monotonic()
        if self.battle_start_mono is None:
            return 0
        return max(0, int((now - self.battle_start_mono) * 1000.0)) & 0xFFFFFFFF

    def waiting_remaining_s(self, now: Optional[float] = None) -> int:
        now = now if now is not None else time.monotonic()
        if self.waiting_start_mono is None:
            return int(round(self.battle_start_delay))
        rem = self.battle_start_delay - (now - self.waiting_start_mono)
        return max(0, int(math.ceil(rem)))

    def plane_pos_m(self, now: Optional[float] = None) -> Tuple[float, float, float]:
        elapsed_s = self.battle_elapsed_ms(now) / 1000.0
        dur = max(1.0, float(self.airline.get("duration", 60.0)))
        t = max(0.0, min(1.0, elapsed_s / dur))
        s = self.airline["start"]
        e = self.airline["end"]
        return (
            s[0] + (e[0] - s[0]) * t,
            s[1] + (e[1] - s[1]) * t,
            s[2] + (e[2] - s[2]) * t,
        )

    def ensure_player(self, user_id: int, player_id: int, nickname: str, room_type: int) -> HumanPlayerState:
        now = time.monotonic()
        if room_type == 0:
            if self.waiting_start_mono is None or not self.players or (now - self.waiting_start_mono > self.battle_start_delay):
                self.waiting_start_mono = now
                self.waiting_bots.clear()
            spawns = WORLD_DATA.waiting_spawns
            slot_idx = int(player_id & 0xFFFF)
            sp = spawns[(slot_idx - 1) % len(spawns)]
            init_pos = [float(sp[0]), float(sp[1]), float(sp[2])]
            init_physx = PHYSX_NORMAL
        else:
            # Airline clock stays at None until the first in-scene PlayerState; see mark_scene_ready.
            self._populate_bermuda_world(now)
            p = self.plane_pos_m(now)
            init_pos = [p[0], p[1], p[2]]
            init_physx = PHYSX_ONBOARD

        st = self.players.get(player_id)
        if st is None:
            st = HumanPlayerState(
                user_id=user_id,
                player_id=player_id,
                rep_id=player_id,
                nickname=nickname,
                pos_m=init_pos,
                physx_state=init_physx,
            )
            self.players[player_id] = st
        else:
            st.user_id = user_id
            st.nickname = nickname
            st.pos_m = init_pos
            st.physx_state = init_physx
            st.hp = st.max_hp
            st.alive = True
            st.sent_pickups.clear()
        return st

    def alive_count(self) -> int:
        humans = sum(1 for p in self.players.values() if p.alive)
        bots = sum(1 for b in self.bots.values() if b.alive)
        return max(1, humans + bots)

    def _populate_bermuda_world(self, now: float) -> None:
        if self._world_populated:
            return
        self._world_populated = True

        # 1. Populate loose ground loot across all 1434 container coordinates + towns (CMD 115, container_obj_id=0, container_type=0)
        # Loose ground pickups spawn rotating 3D models with ZERO container model dependency (no 1052 model errors!)
        conts = list(WORLD_DATA.containers)
        self.rng.shuffle(conts)
        for c in conts:
            pos = c["pos"]
            x, y, z = float(pos[0]), float(pos[1]), float(pos[2])
            gy = WORLD_DATA.ground_y(x, z)
            item_y = max(y, gy) + 0.15
            # 60% weapon + ammo pair, 40% supply (medkit/armor/helmet/bag/ammo)
            if self.rng.random() < 0.60:
                wid, wcnt, _, ammo_id, ammo_cnt = _weighted_choice(self.rng, WEAPON_LOOT_POOL, 2)
                uid1 = self._alloc_uid()
                p1 = (x, item_y, z)
                self.pickups[uid1] = PickupEntity(
                    uid1, wid, wcnt, p1, to_pos_mm(p1),
                    pickup_type=0, container_obj_id=0, container_type=0,
                )
                if ammo_id:
                    uid2 = self._alloc_uid()
                    p2 = (x + 0.45, item_y, z + 0.25)
                    self.pickups[uid2] = PickupEntity(
                        uid2, ammo_id, ammo_cnt, p2, to_pos_mm(p2),
                        pickup_type=0, container_obj_id=0, container_type=0,
                    )
            else:
                sid, scnt, _ = _weighted_choice(self.rng, SUPPLY_LOOT_POOL, 2)
                uid = self._alloc_uid()
                p = (x, item_y, z)
                self.pickups[uid] = PickupEntity(
                    uid, sid, scnt, p, to_pos_mm(p),
                    pickup_type=0, container_obj_id=0, container_type=0,
                )

        # 2. Populate real Bermuda Mushrooms (176 real scene spots)
        for m in WORLD_DATA.mushrooms:
            pos = m["pos"]
            kind = int(m.get("kind", 1))
            data_id = 701 if kind <= 1 else (702 if kind == 2 else 703)
            uid = self._alloc_uid()
            p = (float(pos[0]), float(pos[1]), float(pos[2]))
            self.pickups[uid] = PickupEntity(
                uid, data_id, 1, p, to_pos_mm(p),
                pickup_type=0, container_obj_id=0, container_type=0,
            )

        # 3. Populate Vehicles on real APK vehicle spawnpoints (up to 24 vehicles)
        vspawns = list(WORLD_DATA.vehicle_spawns)
        self.rng.shuffle(vspawns)
        veh_cfgs = WORLD_DATA.vehicles_cfg or [{"id": 111, "hp": 350, "max_passenger": 4}]
        for idx, vp in enumerate(vspawns[:24], start=1):
            cfg = veh_cfgs[(idx - 1) % len(veh_cfgs)]
            vx, vy, vz = float(vp[0]), float(vp[1]), float(vp[2])
            gy = WORLD_DATA.ground_y(vx, vz)
            pos_m = (vx, max(vy, gy) + 0.35, vz)
            rep_id = 3000 + idx
            self.vehicles[idx] = VehicleEntity(
                vehicle_id=idx,
                rep_id=rep_id,
                data_id=int(cfg["id"]),
                pos_m=pos_m,
                pos_mm=to_pos_mm(pos_m),
                hp=int(cfg.get("hp", 400)),
                max_hp=int(cfg.get("hp", 400)),
                max_passenger=int(cfg.get("max_passenger", 4)),
            )

        # 4. Populate 49 native NetworkAIPawn bots with distinct team_idx so zero are teammates
        self._spawn_bots(now)
        self._safezone_stage = 0
        self._next_safezone_mono = now + 180.0

    def _spawn_bots(self, now: float) -> None:
        if self._bots_spawned or self._bot_target_count <= 0:
            return
        self._bots_spawned = True
        bsp = list(WORLD_DATA.bot_spawns)
        self.rng.shuffle(bsp)
        names = list(BOT_NAMES)
        self.rng.shuffle(names)
        weapons = [2, 5, 6, 7, 8, 12, 15]

        for i in range(self._bot_target_count):
            team_idx = 2 + i  # Team 2..50, distinct from human (team 1) and each other
            bid = ((team_idx & 0xFF) << 24) | (1001 + i)
            rep_id = bid
            if bsp:
                raw_p = bsp[i % len(bsp)]
                bx, bz = float(raw_p[0]), float(raw_p[2])
                by = max(float(raw_p[1]), WORLD_DATA.ground_y(bx, bz))
            else:
                bx, bz = self.rng.uniform(-250, 750), self.rng.uniform(-450, 550)
                by = WORLD_DATA.ground_y(bx, bz)
            ang = self.rng.uniform(0.0, math.tau)
            tx = max(-400.0, min(1200.0, bx + math.cos(ang) * 18.0))
            tz = max(-700.0, min(800.0, bz + math.sin(ang) * 18.0))
            ty = WORLD_DATA.ground_y(tx, tz)
            bname = names[i % len(names)]
            is_fem = (i % 2 == 0)
            prof = build_bot_profile(bid, bname, is_female=is_fem)
            rot_y = ((math.degrees(ang) + 180.0) % 360.0) - 180.0
            pos_m = [bx, by, bz]
            raw_st = pack_player_state_raw(
                player_id=bid,
                pos_mm=to_pos_mm(pos_m),
                rot_deg=rot_y,
                vel_mps=(0.0, 0.0, 0.0),
                physx_state=PHYSX_NORMAL,
                physx_pose=0,
            )
            self.bots[bid] = BotEntity(
                player_id=bid,
                rep_id=rep_id,
                nickname=bname,
                pos_m=pos_m,
                rot_y_deg=rot_y,
                target_m=[tx, ty, tz],
                team_index=team_idx,
                weapon_id=weapons[i % len(weapons)],
                next_move_mono=now + self.rng.uniform(1.0, 4.0),
                next_attack_mono=now + self.rng.uniform(6.0, 12.0),
                profile=prof,
                latest_raw_state=raw_st,
            )

    def _alloc_uid(self) -> int:
        self._next_unique_id += 1
        return self._next_unique_id

    # ------------------------------------------------------------------
    # Initial Sync Burst Upon JoinMatch
    # ------------------------------------------------------------------

    def emit_battle_initial_sync(self, st: HumanPlayerState, now: float, emit: EmitFn) -> None:
        """Send PRI/GRI, Native Player-model Bots (101/119/500), Vehicles (147/119/500), SafeZone (118) & Loose Ground Loot (115)."""
        pid = st.player_id
        tick_ms = self.battle_elapsed_ms(now)

        # 1. Human PRI (HP=200/200) & BindPRI
        emit(pid, CMD_RUDP_BIND_PRI, build_s2c_bind_pri_res([(st.rep_id, PRI_ENTITY_PLAYER, st.player_id)]), True)
        emit(pid, CMD_RUDP_VAR_SYNC_PRI_DATA, build_s2c_var_sync_pri_data(st.rep_id, build_player_pri_entries(hp=st.hp, max_hp=st.max_hp, cur_ep=st.ep, max_ep=st.max_ep, kill_count=st.kills)), True)

        # 2. Authentic Bots via CMD_RUDP_AI_JOIN (103) + BindPRI (4) + PRI (100/100)
        alive_bots = [b for b in self.bots.values() if b.alive]
        total_alive = len(self.players) + len(alive_bots)
        # Notify HUD of living humans and bots (PlayerCount, BotCount)
        emit(pid, CMD_RUDP_NOTIFY_AI_INFO, build_s2c_ai_info(len(self.players), len(alive_bots)), True)

        tick_count_30hz = int((tick_ms * 30.30303) / 1000.0) & 0xFFFFFFFF
        if BOT_SPAWN_MODE == "player":
            # CMD 103 (NetworkAIPawn) spawns are not created by this client build, while
            # player-model entities (CMD 101) are. Bots join as player pawns with a distinct
            # team each, and no TeamInfo is sent, so they render as enemies.
            for b in alive_bots:
                info = {
                    "user_id": 200000000 + (b.player_id & 0xFFFFFF),
                    "player_id": b.player_id,
                    "nickname": b.nickname,
                    "pos": to_pos_mm(b.pos_m),
                    "rot": (0, _i16(round(((b.rot_y_deg + 180.0) % 360.0 - 180.0) * 100.0)), 0),
                    "is_bot": True,
                    "physx_state": PHYSX_NORMAL,
                    "physx_pose": 0,
                    "equipments": [],
                    "team_index": b.team_index,
                    "item_on_hand": b.weapon_id or 101001,
                    "vehicle_id": 0,
                    "seat_id": 0,
                    "vehicle_data_id": 0,
                    "vehicle_parachute_state": 0,
                }
                emit(pid, CMD_RUDP_PLAYER_JOIN, build_s2c_player_join_res(info, b.profile or {}, tick_count_30hz), True)
        else:
            for b in alive_bots:
                emit(
                    pid,
                    CMD_RUDP_AI_JOIN,
                    build_s2c_ai_join_res(
                        player_id=b.player_id,
                        nickname=b.nickname,
                        pos_mm=to_pos_mm(b.pos_m),
                        rot_x100=(0, _i16(round((((b.rot_y_deg + 180.0) % 360.0) - 180.0) * 100.0)), 0),
                        ai_type=1,  # EAIType_Bot (Architecture B: NetworkAIPawn)
                        physx_state=PHYSX_NORMAL,
                        team_index=b.team_index,
                        tick_count=tick_count_30hz,
                    ),
                    True,
                )

        bind_tag = PRI_ENTITY_PLAYER if BOT_SPAWN_MODE == "player" else PRI_ENTITY_AI_BOT
        bot_bindings = [(b.rep_id, bind_tag, b.player_id) for b in alive_bots]
        for i in range(0, len(bot_bindings), 20):
            emit(pid, CMD_RUDP_BIND_PRI, build_s2c_bind_pri_res(bot_bindings[i : i + 20]), True)
        for b in alive_bots:
            emit(
                pid,
                CMD_RUDP_VAR_SYNC_PRI_DATA,
                build_s2c_var_sync_pri_data(b.rep_id, build_ai_pri_entries(hp=b.hp, max_hp=b.max_hp)),
                True,
            )

        # 2b. Seed each bot's first SyncAIMove (1004) immediately, otherwise a fresh bot has no
        # path until its first waypoint timer fires and stands in its bind pose.
        # Only consumed by native AI pawns; player-model bots are driven by PlayerState (1001).
        for b in (alive_bots if BOT_SPAWN_MODE != "player" else []):
            dist = math.hypot(b.target_m[0] - b.pos_m[0], b.target_m[2] - b.pos_m[2])
            arrival_ms = tick_ms + int((dist / max(0.1, b.speed_mps)) * 1000.0)
            dir_x = int(round(math.sin(math.radians(b.rot_y_deg)) * 100))
            dir_z = int(round(math.cos(math.radians(b.rot_y_deg)) * 100))
            emit(
                pid,
                CMD_UDP_SYNC_AI_MOVE,
                build_s2c_sync_ai_move_res(
                    player_id=b.player_id,
                    physx_state=PHYSX_NORMAL,
                    pos_mm=to_pos_mm(b.pos_m),
                    rot_x100=(0, int(round(b.rot_y_deg * 100)), 0),
                    target_dir_x100=(dir_x, dir_z),
                    speed_x100=int(b.speed_mps * 100),
                    cur_time_ms=tick_ms,
                    path_id=b.path_id,
                    path_nodes=[(to_pos_mm(b.target_m), arrival_ms, 1)],
                ),
                False,
            )

        # 3. Vehicles: InitVehicleState (147) + BindPRI(3) + PRI
        if self.vehicles:
            veh_list = [
                {
                    "vehicle_id": v.vehicle_id,
                    "pos_mm": v.pos_mm,
                    "rot_q": v.rot_q,
                    "is_dead": v.is_dead,
                    "seats": [(p_id, s_idx) for s_idx, p_id in v.seats.items()],
                }
                for v in self.vehicles.values()
            ]
            emit(pid, CMD_RUDP_INIT_VEHICLE_STATE, build_s2c_init_vehicle_state_res(veh_list), True)
            v_bindings = [(v.rep_id, PRI_ENTITY_VEHICLE, v.vehicle_id) for v in self.vehicles.values()]
            emit(pid, CMD_RUDP_BIND_PRI, build_s2c_bind_pri_res(v_bindings), True)
            for v in self.vehicles.values():
                emit(
                    pid,
                    CMD_RUDP_VAR_SYNC_PRI_DATA,
                    build_s2c_var_sync_pri_data(v.rep_id, build_vehicle_pri_entries(v.hp, v.max_hp, v.is_dead)),
                    True,
                )

        # 4. AlivePlayerCount GRI (501)
        emit(pid, CMD_RUDP_VAR_SYNC_GRI_DATA, build_s2c_var_sync_gri_data([(0, VAR_UINT32, self.alive_count())]), True)

        # 5. SafeZone (118) — Stage 0 covers whole Bermuda island (radius 2000m = 200,000 cm)
        # Client evaluates: ratio = (CurrentServerTime * 1000.0 - start_time) / (end_time - start_time)
        # start_time and end_time MUST be in MILLISECONDS!
        # Initial 180s (3 min) delay before safe zone begins shrinking, then 60s shrink duration.
        emit(
            pid,
            CMD_RUDP_SAFE_ZONE_CHANGE,
            build_s2c_safe_zone_changed(
                stage_id=0,
                outer_center_mm=(450000, 150000),
                outer_radius_x100=200000,
                inner_center_mm=(450000, 150000),
                inner_radius_x100=120000,
                time_span_type=0,
                start_time_ms=180000,
                end_time_ms=240000,
            ),
            True,
        )

        # 6. Stream initial loose ground pickups across drop zone / Bermuda center & near player
        st.sent_pickups.clear()
        self.stream_pickups_for_player(st, center_m=(250.0, 20.0, 50.0), radius_m=1200.0, max_batch=250, emit=emit)
        self.stream_pickups_for_player(st, center_m=(st.pos_m[0], st.pos_m[1], st.pos_m[2]), radius_m=800.0, max_batch=150, emit=emit)

    def resync_hud(self, st: HumanPlayerState, emit: EmitFn) -> None:
        """Re-send the count-only HUD state (no entities) so a client that entered the scene
        late still shows the right player/bot/alive counts."""
        alive_bots = [b for b in self.bots.values() if b.alive]
        emit(st.player_id, CMD_RUDP_NOTIFY_AI_INFO, build_s2c_ai_info(len(self.players), len(alive_bots)), True)
        emit(
            st.player_id,
            CMD_RUDP_VAR_SYNC_GRI_DATA,
            build_s2c_var_sync_gri_data([(0, VAR_UINT32, self.alive_count())]),
            True,
        )

    def stream_pickups_for_player(
        self,
        st: HumanPlayerState,
        center_m: Optional[Tuple[float, float, float]] = None,
        radius_m: float = 350.0,
        max_batch: int = 50,
        emit: Optional[EmitFn] = None,
    ) -> None:
        if emit is None:
            return
        cx, _, cz = center_m or st.pos_m
        r2 = radius_m * radius_m
        candidates = []
        for p in self.pickups.values():
            if not p.active or p.unique_id in st.sent_pickups:
                continue
            dx = p.pos_m[0] - cx
            dz = p.pos_m[2] - cz
            d2 = dx * dx + dz * dz
            if d2 <= r2:
                candidates.append((d2, p))
        if not candidates:
            return
        candidates.sort(key=lambda pair: pair[0])
        scene_items = []
        for _, p in candidates[:max_batch]:
            st.sent_pickups.add(p.unique_id)
            scene_items.append((p.unique_id & 0xFFFF, p.data_id & 0xFFFF, p.count & 0xFF, 0, 0))
            emit(
                st.player_id,
                CMD_RUDP_ADD_PICKUP,
                build_s2c_add_pickup_res(
                    p.unique_id, p.data_id, p.count, p.pos_mm,
                    pickup_type=p.pickup_type,
                    container_obj_id=0,
                    container_type=0,
                ),
                True,
            )
        # CMD 145 is the scene pickup list the client builds its loot from; without it the
        # add-pickup stream alone left houses and compounds visually empty.
        if scene_items:
            emit(
                st.player_id,
                CMD_RUDP_SYNC_SCENEPICKUP_INFO,
                build_s2c_sync_scene_pickup_info_res(scene_items),
                True,
            )

    # ------------------------------------------------------------------
    # Simulation Tick (called every ~200ms from UDPMatchServer._tick_loop)
    # ------------------------------------------------------------------

    def tick(self, now: float, emit: EmitFn) -> None:
        if not self.players:
            return
        if self.battle_start_mono is None:
            return

        elapsed_s = self.battle_elapsed_ms(now) / 1000.0
        dur = max(1.0, float(self.airline.get("duration", 55.0)))
        end_jump = float(self.airline.get("end_jump", 0.90))

        # 1. Plane position tracking & forced jump at end_jump (49.5s), plus pickup streaming
        p_pos = self.plane_pos_m(now)
        for st in list(self.players.values()):
            if st.physx_state == PHYSX_ONBOARD:
                st.pos_m = [p_pos[0], p_pos[1], p_pos[2]]
                if elapsed_s >= dur * end_jump:
                    st.physx_state = PHYSX_SKYDIVE
                    emit(
                        0,
                        CMD_RUDP_FORCE_SYNC_PLAYER_STATE,
                        build_s2c_force_sync_player_state_res(st.player_id, to_pos_mm(st.pos_m), (0, -200, 0), PHYSX_SKYDIVE, 0),
                        True,
                    )
            if now >= st.next_stream_mono:
                st.next_stream_mono = now + 0.5
                self.stream_pickups_for_player(st, center_m=(st.pos_m[0], st.pos_m[1], st.pos_m[2]), radius_m=900.0, max_batch=150, emit=emit)

        # 2. Bot patrolling (SyncAIMove 1004) & combat (SyncAISkill 1006 + damage)
        self._tick_bots(now, emit)

        # 3. SafeZone shrinking stage progression after initial 180s delay
        if now >= self._next_safezone_mono and self._safezone_stage < 5:
            self._safezone_stage += 1
            self._next_safezone_mono = now + 90.0
            tick_ms = self.battle_elapsed_ms(now)
            radii = [200000, 120000, 70000, 35000, 15000, 5000]
            outer_r = radii[min(self._safezone_stage - 1, len(radii) - 1)]
            inner_r = radii[min(self._safezone_stage, len(radii) - 1)]
            print(
                f"[Zone] stage={self._safezone_stage} start_ms={tick_ms} "
                f"end_ms={tick_ms + 60000} outer={outer_r} inner={inner_r}"
            )
            emit(
                0,
                CMD_RUDP_SAFE_ZONE_CHANGE,
                build_s2c_safe_zone_changed(
                    stage_id=self._safezone_stage,
                    outer_center_mm=(450000, 150000),
                    outer_radius_x100=outer_r,
                    inner_center_mm=(450000, 150000),
                    inner_radius_x100=inner_r,
                    time_span_type=1,
                    start_time_ms=tick_ms,
                    end_time_ms=tick_ms + 60000,
                ),
                True,
            )

    def _tick_bots(self, now: float, emit: EmitFn) -> None:
        alive_bots = [b for b in self.bots.values() if b.alive]
        if not alive_bots:
            return
        cur_ms = self.battle_elapsed_ms(now)

        # Move and steer all alive bots along terrain
        for b in alive_bots:
            dx = b.target_m[0] - b.pos_m[0]
            dz = b.target_m[2] - b.pos_m[2]
            dist = math.hypot(dx, dz)
            if dist > 0.6:
                step = min(dist, b.speed_mps * 0.20)
                b.pos_m[0] += (dx / dist) * step
                b.pos_m[2] += (dz / dist) * step
                b.pos_m[1] = WORLD_DATA.ground_y(b.pos_m[0], b.pos_m[2])
                b.rot_y_deg = ((math.degrees(math.atan2(dx, dz)) + 180.0) % 360.0) - 180.0
                vx = (dx / dist) * b.speed_mps
                vz = (dz / dist) * b.speed_mps
                # 2 made bots play the punch/attack animation while running, so keep the
                # neutral pose and let the position stream carry the movement.
                bot_pose = 0
            else:
                b.pos_m[1] = WORLD_DATA.ground_y(b.pos_m[0], b.pos_m[2])
                vx = 0.0
                vz = 0.0
                bot_pose = 0  # EPHYSXPOSE_STANDING (idle)

            # Keep the replicated PSyncedPlayerState in step with the simulation. Without
            # this the 0.2s PlayerState stream kept re-sending the bot's spawn pose, which is
            # what made bots look like frozen statues pinned to their spawn point.
            b.latest_raw_state = pack_player_state_raw(
                player_id=b.player_id,
                pos_mm=to_pos_mm(b.pos_m),
                rot_deg=b.rot_y_deg,
                vel_mps=(vx, 0.0, vz),
                physx_state=PHYSX_NORMAL,
                physx_pose=bot_pose,
            )

            # Pick next waypoint periodically or on arrival
            if now >= b.next_move_mono or dist <= 1.0:
                b.next_move_mono = now + self.rng.uniform(3.0, 6.0)
                # Roam toward nearest player or patrol island
                nearest_p = None
                nearest_d = 70.0
                for p in self.players.values():
                    if p.alive and p.physx_state == PHYSX_NORMAL:
                        pd = math.hypot(p.pos_m[0] - b.pos_m[0], p.pos_m[2] - b.pos_m[2])
                        if pd < nearest_d:
                            nearest_d = pd
                            nearest_p = p

                if nearest_p is not None and nearest_d > 12.0:
                    ang = math.atan2(nearest_p.pos_m[2] - b.pos_m[2], nearest_p.pos_m[0] - b.pos_m[0]) + self.rng.uniform(-0.3, 0.3)
                    hop = min(nearest_d - 5.0, self.rng.uniform(15.0, 30.0))
                else:
                    ang = self.rng.uniform(0.0, math.tau)
                    hop = self.rng.uniform(15.0, 35.0)

                tx = max(-380.0, min(1150.0, b.pos_m[0] + math.cos(ang) * hop))
                tz = max(-680.0, min(780.0, b.pos_m[2] + math.sin(ang) * hop))
                ty = WORLD_DATA.ground_y(tx, tz)
                b.target_m = [tx, ty, tz]
                b.path_id += 1
                b.rot_y_deg = ((math.degrees(math.atan2(tx - b.pos_m[0], tz - b.pos_m[2])) + 180.0) % 360.0) - 180.0

                arrival_ms = cur_ms + int((math.hypot(tx - b.pos_m[0], tz - b.pos_m[2]) / b.speed_mps) * 1000.0)
                dir_x = int(round(math.sin(math.radians(b.rot_y_deg)) * 100))
                dir_z = int(round(math.cos(math.radians(b.rot_y_deg)) * 100))
                if BOT_SPAWN_MODE != "player":
                    emit(
                        0,
                        CMD_UDP_SYNC_AI_MOVE,
                        build_s2c_sync_ai_move_res(
                            player_id=b.player_id,
                            physx_state=PHYSX_NORMAL,
                            pos_mm=to_pos_mm(b.pos_m),
                            rot_x100=(0, int(round(b.rot_y_deg * 100)), 0),
                            target_dir_x100=(dir_x, dir_z),
                            speed_x100=int(b.speed_mps * 100),
                            cur_time_ms=cur_ms,
                            path_id=b.path_id,
                            path_nodes=[(to_pos_mm(b.target_m), arrival_ms, 1)],
                        ),
                        False,
                    )

            # Bot combat: shoot if within 40m of human or bot
            if now >= b.next_attack_mono:
                b.next_attack_mono = now + self.rng.uniform(2.5, 5.0)
                target_human = None
                best_d = 40.0
                for p in self.players.values():
                    if self._human_vulnerable(p):
                        pd = math.hypot(p.pos_m[0] - b.pos_m[0], p.pos_m[2] - b.pos_m[2])
                        if pd < best_d:
                            best_d = pd
                            target_human = p

                if target_human is not None:
                    b.rot_y_deg = ((math.degrees(math.atan2(target_human.pos_m[0] - b.pos_m[0], target_human.pos_m[2] - b.pos_m[2])) + 180.0) % 360.0) - 180.0
                    emit(0, CMD_RUDP_START_FIRE, build_s2c_start_fire_res(b.player_id, 1), True)
                    # Gentle bot aim (deal small damage so player can fight)
                    if self.rng.random() < 0.35:
                        raw_dmg = self.rng.randint(5, 10)
                        dmg = max(2, int(round(raw_dmg * (1.0 - target_human.armor_reduce))))
                        self._apply_damage_to_human(target_human, dmg, b.player_id, b.weapon_id, 1, emit)
                else:
                    for other_b in alive_bots:
                        if other_b.player_id != b.player_id and other_b.alive:
                            bd = math.hypot(other_b.pos_m[0] - b.pos_m[0], other_b.pos_m[2] - b.pos_m[2])
                            if bd < 25.0:
                                b.rot_y_deg = ((math.degrees(math.atan2(other_b.pos_m[0] - b.pos_m[0], other_b.pos_m[2] - b.pos_m[2])) + 180.0) % 360.0) - 180.0
                                other_b.hp = max(0, other_b.hp - self.rng.randint(15, 25))
                                emit(0, CMD_RUDP_START_FIRE, build_s2c_start_fire_res(b.player_id, 1), True)
                                emit(0, CMD_RUDP_VAR_SYNC_PRI_DATA, build_s2c_var_sync_pri_data(other_b.rep_id, build_ai_pri_entries(hp=other_b.hp, max_hp=other_b.max_hp)), True)
                                if other_b.hp <= 0:
                                    self._kill_bot(other_b, b.player_id, b.weapon_id, 2, emit)
                                break

    def on_player_state(self, st: HumanPlayerState, parsed: dict) -> None:
        incoming_physx = int(parsed.get("physx_state", 0))
        x, y, z = from_pos_mm(parsed["pos"])

        # When player is on the plane, ignore uninitialized client packets (0, 0, 0)
        # Only exit PHYSX_ONBOARD if player has transitioned to skydiving/parachuting/falling
        if st.physx_state == PHYSX_ONBOARD:
            if incoming_physx in (PHYSX_SKYDIVE, PHYSX_PARACHUTE, PHYSX_FALLING):
                st.physx_state = incoming_physx
                st.pos_m = [x, y, z]
            return

        # Terrain safety clamp: prevent falling through the map into the void. Applied for any
        # non-airborne state, because the client's physx byte is not reliably decoded yet.
        gy = WORLD_DATA.ground_y(x, z)
        if incoming_physx not in (PHYSX_ONBOARD, PHYSX_PARACHUTE, PHYSX_SKYDIVE) and y < gy - 1.5:
            y = gy
        st.pos_m = [x, max(y, gy - 0.5), z]
        st.physx_state = incoming_physx

    def on_force_sync_req(self, st: HumanPlayerState, now: float, emit: EmitFn) -> None:
        """Client presses Eject/Jump off AirTransporter (cmd=146)."""
        if st.physx_state == PHYSX_ONBOARD:
            p = self.plane_pos_m(now)
            st.pos_m = [p[0], p[1] - 2.0, p[2]]
            st.physx_state = PHYSX_SKYDIVE
        emit(
            0,
            CMD_RUDP_FORCE_SYNC_PLAYER_STATE,
            build_s2c_force_sync_player_state_res(
                st.player_id,
                to_pos_mm(st.pos_m),
                (0, -150, 0),
                st.physx_state,
                0,
            ),
            True,
        )

    def on_pickup_req(self, st: HumanPlayerState, unique_id: int, emit: EmitFn) -> None:
        item = self.pickups.get(unique_id)
        if not item or not item.active:
            return
        item.active = False

        # Instant-use Mushrooms (701=+50 EP, 702=+75 EP, 703=+100 EP)
        if item.data_id in (701, 702, 703):
            ep_gain = 50 if item.data_id == 701 else (75 if item.data_id == 702 else 100)
            st.ep = min(st.max_ep, st.ep + ep_gain)
            st.hp = min(st.max_hp, st.hp + 15)
            emit(0, CMD_RUDP_DEL_PICKUP, build_s2c_del_pickup_res(unique_id, item.data_id, item.count), True)
            emit(
                0,
                CMD_RUDP_VAR_SYNC_PRI_DATA,
                build_s2c_var_sync_pri_data(st.rep_id, build_player_pri_entries(hp=st.hp, max_hp=st.max_hp, cur_ep=st.ep, max_ep=st.max_ep, kill_count=st.kills)),
                True,
            )
            return

        # Armor Repair Kit (704)
        if item.data_id == 704:
            emit(0, CMD_RUDP_DEL_PICKUP, build_s2c_del_pickup_res(unique_id, item.data_id, item.count), True)
            return

        inv = st.inventory.get(unique_id)
        if inv:
            inv["count"] += item.count
        else:
            st.inventory[unique_id] = {"data_id": item.data_id, "count": item.count}

        emit(0, CMD_RUDP_DEL_PICKUP, build_s2c_del_pickup_res(unique_id, item.data_id, item.count), True)
        emit(
            0,
            CMD_RUDP_PICKUP_INVENTORY,
            build_s2c_pickup_inventory_res(st.player_id, unique_id, item.data_id, st.inventory[unique_id]["count"], 0),
            True,
        )

    def on_drop_req(self, st: HumanPlayerState, unique_id: int, count: int, emit: EmitFn) -> None:
        inv = st.inventory.get(unique_id)
        if not inv or count <= 0:
            return
        drop_cnt = min(count, inv["count"])
        inv["count"] -= drop_cnt
        if inv["count"] <= 0:
            st.inventory.pop(unique_id, None)
        emit(st.player_id, CMD_RUDP_DROP_INVENTORY, build_s2c_drop_inventory_res(unique_id, drop_cnt, 0), True)

        new_uid = self._alloc_uid()
        drop_pos = (st.pos_m[0] + 0.5, WORLD_DATA.ground_y(st.pos_m[0], st.pos_m[2]) + 0.05, st.pos_m[2])
        p = PickupEntity(new_uid, inv["data_id"], drop_cnt, drop_pos, to_pos_mm(drop_pos))
        self.pickups[new_uid] = p
        emit(0, CMD_RUDP_ADD_PICKUP, build_s2c_add_pickup_res(p.unique_id, p.data_id, p.count, p.pos_mm), True)

    def on_use_req(self, st: HumanPlayerState, unique_id: int, count: int, param: int, emit: EmitFn) -> None:
        inv = st.inventory.get(unique_id)
        if not inv or inv["count"] <= 0:
            return
        data_id = inv["data_id"]
        cons = WORLD_DATA.consumables.get(data_id)
        if cons:
            heal = int(cons.get("health", 75))
            en = int(cons.get("energy", 0))
            st.hp = min(st.max_hp, st.hp + max(15, heal))
            st.ep = min(st.max_ep, st.ep + en)
        else:
            st.hp = min(st.max_hp, st.hp + 75)
        inv["count"] = max(0, inv["count"] - max(1, count))
        if inv["count"] == 0:
            st.inventory.pop(unique_id, None)
        emit(0, CMD_RUDP_USE_INVENTORY, build_s2c_use_inventory_res(unique_id, max(1, count), param), True)
        emit(
            0,
            CMD_RUDP_VAR_SYNC_PRI_DATA,
            build_s2c_var_sync_pri_data(st.rep_id, build_player_pri_entries(hp=st.hp, max_hp=st.max_hp, cur_ep=st.ep, max_ep=st.max_ep, kill_count=st.kills)),
            True,
        )

    def on_equip_req(self, st: HumanPlayerState, slot_id: int, unique_id: int, emit: EmitFn) -> None:
        inv = st.inventory.get(unique_id)
        data_id = inv["data_id"] if inv else 0
        old = st.equips.get(slot_id)
        old_uid = old["unique_id"] if old else 0
        st.equips[slot_id] = {"unique_id": unique_id, "data_id": data_id}
        # Recompute armor reduction from itemtable -> equipmenttable
        red = 0.0
        for eq in st.equips.values():
            ic = WORLD_DATA.items_cfg.get(eq["data_id"])
            if ic and ic.get("refid"):
                ec = WORLD_DATA.equipments.get(ic["refid"])
                if ec:
                    red = max(red, ec.get("dmg_red_pct", 0) / 100.0)
        st.armor_reduce = min(0.55, red)
        emit(
            0,
            CMD_RUDP_EQUIPMENT_CHANGED,
            build_s2c_equipment_changed_res(st.player_id, slot_id, old_uid, unique_id, data_id, 100),
            True,
        )

    def on_change_hand_req(self, st: HumanPlayerState, player_id: int, unique_id: int, emit: EmitFn) -> None:
        st.weapon_on_hand = unique_id
        emit(0, CMD_RUDP_CHANGE_INVENTORY_ON_HAND, build_s2c_change_inventory_on_hand_res(st.player_id, unique_id), True)

    def on_take_damage_req(self, st: HumanPlayerState, parsed: dict, emit: EmitFn) -> None:
        target_id = int(parsed["target_id"])
        weapon_id = int(parsed["weapon_id"])
        hit_part = int(parsed["hit_part"])
        wcfg = WORLD_DATA.weapons.get(weapon_id)
        base_dmg = int(wcfg["damage"]) if wcfg else int(parsed["damage"] or 28)
        if hit_part == 1:  # headshot multiplier
            dmg = int(round(base_dmg * 1.5))
        else:
            dmg = max(1, int(parsed["damage"] or base_dmg))

        # 1. Target is a Native Bot
        bot = self.bots.get(target_id)
        if bot and bot.alive:
            bot.hp = max(0, bot.hp - dmg)
            emit(st.player_id, CMD_RUDP_SHOW_DAMAGE, build_s2c_show_damage_res(st.player_id, bot.player_id, dmg, hit_part, weapon_id), True)
            emit(0, CMD_RUDP_VAR_SYNC_PRI_DATA, build_s2c_var_sync_pri_data(bot.rep_id, build_ai_pri_entries(hp=bot.hp, max_hp=bot.max_hp)), True)
            if bot.hp <= 0:
                self._kill_bot(bot, st.player_id, weapon_id, hit_part, emit)
            return

        # 2. Target is another Human Player
        tgt = self.players.get(target_id)
        if tgt and tgt.alive:
            dmg_eff = max(1, int(round(dmg * (1.0 - tgt.armor_reduce))))
            emit(st.player_id, CMD_RUDP_SHOW_DAMAGE, build_s2c_show_damage_res(st.player_id, tgt.player_id, dmg_eff, hit_part, weapon_id), True)
            self._apply_damage_to_human(tgt, dmg_eff, st.player_id, weapon_id, hit_part, emit)

    def _human_vulnerable(self, p: HumanPlayerState) -> bool:
        """False while the player is on the plane, in freefall, or clearly above terrain.

        Bots used to shoot passengers through the plane hull, which is what produced a death
        effect hanging in the sky right after the jump and an "eliminated for no reason" run.
        """
        if not p.alive:
            return False
        if p.physx_state in (PHYSX_ONBOARD, PHYSX_SKYDIVE):
            return False
        try:
            ground = WORLD_DATA.ground_y(p.pos_m[0], p.pos_m[2])
        except Exception:
            ground = 0.0
        return (p.pos_m[1] - ground) <= 15.0

    def _apply_damage_to_human(
        self, tgt: HumanPlayerState, dmg: int, damager_id: int, weapon_id: int, hit_part: int, emit: EmitFn
    ) -> None:
        if not self._human_vulnerable(tgt):
            return
        tgt.hp = max(0, tgt.hp - dmg)
        emit(tgt.player_id, CMD_RUDP_TAKE_DAMAGE, build_s2c_take_damage_res(damager_id, dmg, weapon_id), True)
        emit(
            0,
            CMD_RUDP_VAR_SYNC_PRI_DATA,
            build_s2c_var_sync_pri_data(tgt.rep_id, build_player_pri_entries(hp=tgt.hp, max_hp=tgt.max_hp, cur_ep=tgt.ep, max_ep=tgt.max_ep, kill_count=tgt.kills)),
            True,
        )
        if tgt.hp <= 0:
            tgt.alive = False
            tgt.physx_state = PHYSX_DEAD
            killer = self.players.get(damager_id)
            if killer:
                killer.kills += 1
                emit(
                    0,
                    CMD_RUDP_VAR_SYNC_PRI_DATA,
                    build_s2c_var_sync_pri_data(killer.rep_id, build_player_pri_entries(hp=killer.hp, max_hp=killer.max_hp, cur_ep=killer.ep, max_ep=killer.max_ep, kill_count=killer.kills)),
                    True,
                )
            emit(0, CMD_RUDP_DEAD, build_s2c_dead_res(tgt.player_id, damager_id, weapon_id, hit_part, [], to_pos_mm(tgt.pos_m)), True)
            self._sync_alive_count(emit)

    def _kill_bot(self, bot: BotEntity, killer_id: int, weapon_id: int, hit_part: int, emit: EmitFn) -> None:
        bot.alive = False
        killer = self.players.get(killer_id)
        if killer:
            killer.kills += 1
            emit(
                0,
                CMD_RUDP_VAR_SYNC_PRI_DATA,
                build_s2c_var_sync_pri_data(killer.rep_id, build_player_pri_entries(hp=killer.hp, max_hp=killer.max_hp, cur_ep=killer.ep, max_ep=killer.max_ep, kill_count=killer.kills)),
                True,
            )

        # Spawn death loot box + drops
        self._next_container_id += 1
        cont_id = self._next_container_id
        drop_pos_mm = to_pos_mm(bot.pos_m)
        u1, u2 = self._alloc_uid(), self._alloc_uid()
        drops = [
            (u1, bot.weapon_id, 1, cont_id, 1),
            (u2, 102, 2, cont_id, 1),
        ]
        self.pickups[u1] = PickupEntity(u1, bot.weapon_id, 1, tuple(bot.pos_m), drop_pos_mm)
        self.pickups[u2] = PickupEntity(u2, 102, 2, (bot.pos_m[0] + 0.3, bot.pos_m[1], bot.pos_m[2]), drop_pos_mm)
        emit(0, CMD_RUDP_SYNC_DYNAMIC_CONTAINER_INFO, build_s2c_sync_dynamic_container_info_res([(cont_id, drop_pos_mm, 1, killer_id)]), True)
        emit(0, CMD_RUDP_DEAD, build_s2c_dead_res(bot.player_id, killer_id, weapon_id, hit_part, drops, drop_pos_mm, observe_id=killer_id), True)
        self._sync_alive_count(emit)

    def _sync_alive_count(self, emit: EmitFn) -> None:
        alive = self.alive_count()
        emit(0, CMD_RUDP_VAR_SYNC_GRI_DATA, build_s2c_var_sync_gri_data([(0, VAR_UINT32, alive)]), True)
        if alive <= 1 and len(self.bots) > 0 and not self._match_ended:
            self._match_ended = True
            emit(0, CMD_RUDP_MATCH_END, b"", True)

    def on_open_door_req(self, obj_id: int, is_open: bool, emit: EmitFn) -> None:
        self.doors[obj_id] = is_open
        emit(0, CMD_RUDP_OPEN_DOOR, build_s2c_open_door_res(obj_id, is_open), True)

    def on_get_on_vehicle(self, st: HumanPlayerState, vehicle_id: int, as_driver: bool, emit: EmitFn) -> None:
        v = self.vehicles.get(vehicle_id)
        if not v or v.is_dead:
            return
        seat = 0 if (as_driver and 0 not in v.seats) else next((i for i in range(v.max_passenger) if i not in v.seats), -1)
        if seat < 0:
            return
        v.seats[seat] = st.player_id
        st.vehicle_id = vehicle_id
        st.seat_id = seat
        st.physx_state = PHYSX_DRIVE if seat == 0 else PHYSX_NORMAL
        emit(0, CMD_RUDP_GETON_VEHICLE, build_s2c_get_on_vehicle_res(vehicle_id, st.player_id, seat), True)

    def on_get_off_vehicle(self, st: HumanPlayerState, vehicle_id: int, pos_mm: Tuple[int, int, int], emit: EmitFn) -> None:
        v = self.vehicles.get(vehicle_id or st.vehicle_id)
        if v and st.seat_id in v.seats and v.seats[st.seat_id] == st.player_id:
            v.seats.pop(st.seat_id, None)
        st.vehicle_id = 0
        st.seat_id = 0
        st.physx_state = PHYSX_NORMAL
        x, y, z = from_pos_mm(pos_mm)
        st.pos_m = [x, max(y, WORLD_DATA.ground_y(x, z)), z]
        emit(0, CMD_RUDP_GETOFF_VEHICLE, build_s2c_get_off_vehicle_res(vehicle_id, st.player_id), True)

    def on_vehicle_state(self, st: HumanPlayerState, parsed: dict, now: float, emit: EmitFn) -> None:
        v = self.vehicles.get(parsed["vehicle_id"])
        if v:
            v.pos_mm = parsed["pos_mm"]
            v.pos_m = from_pos_mm(parsed["pos_mm"])
            v.rot_q = parsed["rot_q"]
            v.latest_raw_state = parsed["raw_state"]
            st.pos_m = list(v.pos_m)
        others = [x.latest_raw_state for x in self.vehicles.values() if x.vehicle_id != parsed["vehicle_id"] and x.latest_raw_state]
        if others:
            emit(st.player_id, CMD_UDP_VEHICLE_STATE_SYNC, build_s2c_vehicle_state_res(others, self.battle_elapsed_ms(now)), False)


class MatchWorldManager:
    """Thread-safe container keeping active BattleRoomState objects across room transitions."""

    def __init__(self, battle_start_delay: float = 35.0):
        self.battle_start_delay = float(battle_start_delay)
        self.rooms: Dict[int, BattleRoomState] = {}

    def get_or_create_room(self, room_id: int, battle_id: int, map_id: int = 1, game_mode: int = 1) -> BattleRoomState:
        rec = self.rooms.get(room_id)
        if rec is None:
            rec = BattleRoomState(
                room_id=room_id,
                battle_id=battle_id,
                map_id=map_id,
                game_mode=game_mode,
                battle_start_delay=self.battle_start_delay,
            )
            self.rooms[room_id] = rec
        return rec

    def drop_room(self, room_id: int) -> None:
        self.rooms.pop(room_id, None)
