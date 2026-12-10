"""
Free Fire 1.16.0 Account Storage & Persistence Manager
Stores player profiles, currencies, unlocks, and loadouts locally in JSON format.
Populates all authentic 2018 game items, suits, and collections from catalog.
"""

import os
import csv
import json
import time

DATABASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_FILE = os.path.join(DATABASE_DIR, "players.json")
ITEMS_CSV = os.path.join(DATABASE_DIR, "items.csv")

DEFAULT_PROFILES = {
    "102000004": {  # Adam (Default Male)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000001, 204000001, 205000001],
        "skills": [], "is_selected": True
    },
    "101000001": {  # Eve (Default Female)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000001, 204000001, 205000001],
        "skills": [], "is_selected": False
    },
    "102000005": {  # Andrew (Cop)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000056, 204000043, 205000026],
        "skills": [401], "is_selected": False
    },
    "102000006": {  # Ford (Seaman)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000057, 204000044, 205000027],
        "skills": [301], "is_selected": False
    },
    "101000005": {  # Olivia (Nurse)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000058, 204000045, 205000028],
        "skills": [101], "is_selected": False
    },
    "101000006": {  # Kelly (Runner)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000059, 204000046, 205000029],
        "skills": [201], "is_selected": False
    },
    "101000007": {  # Nikita (Bodyguard)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000090, 204000062, 205000046],
        "skills": [501], "is_selected": False
    },
    "101000008": {  # Misha (Racer Girl)
        "unlocked_level": 1, "skin_color": 1,
        "clothes": [211000000, 203000127, 204000075, 205000055],
        "skills": [601], "is_selected": False
    },
}

def load_all_catalog_item_ids() -> list:
    """Load all valid items from decrypted Item catalog CSV."""
    if not os.path.exists(ITEMS_CSV):
        return []
    result = []
    try:
        with open(ITEMS_CSV, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)
            next(reader)
            for r in reader:
                if len(r) >= 1 and r[0].isdigit():
                    try:
                        result.append(int(r[0]))
                    except ValueError:
                        pass
    except Exception as e:
        print(f"[Database] Error reading catalog items: {e}")
    return result

class PlayerDatabase:
    def __init__(self, filepath: str = DATABASE_FILE):
        self.filepath = filepath
        self.players = {}
        self.next_account_id = 100000001
        self.load()

    @staticmethod
    def _clone_profile(prof: dict) -> dict:
        cloned = dict(prof)
        cloned["clothes"] = list(prof.get("clothes", []))
        cloned["skills"] = list(prof.get("skills", []))
        if "equiped_skills" in prof and isinstance(prof["equiped_skills"], list):
            cloned["equiped_skills"] = [dict(s) for s in prof["equiped_skills"]]
        return cloned

    @staticmethod
    def _normalize_avatar_id(avatar_id: int) -> int:
        aid = int(avatar_id)
        if aid in (0, 1):
            return 101000001
        if aid == 2:
            return 102000004
        return aid

    # 2018 avatarprofile.csv level -> (RewardType, RewardId): 4=Skill, 1=Item
    _AVATAR_LEVEL_REWARDS = {
        101000005: {1: (4, 101), 2: (4, 102), 3: (4, 103), 4: (4, 104), 5: (1, 700000009), 6: (4, 105), 7: (1, 901000013)},
        101000006: {1: (4, 201), 2: (4, 202), 3: (4, 203), 4: (4, 204), 5: (1, 700000010), 6: (4, 205), 7: (1, 901000012)},
        102000005: {1: (4, 401), 2: (4, 402), 3: (4, 403), 4: (4, 404), 5: (1, 700000007), 6: (4, 405), 7: (1, 901000011)},
        102000006: {1: (4, 301), 2: (4, 302), 3: (4, 303), 4: (4, 304), 5: (1, 700000008), 6: (4, 305), 7: (1, 901000014)},
        101000007: {1: (4, 501), 2: (4, 502), 3: (4, 503), 4: (4, 504), 5: (1, 700000012), 6: (4, 505), 7: (1, 901000015)},
        101000008: {1: (4, 601), 2: (4, 602), 3: (4, 603), 4: (4, 604), 5: (1, 700000018), 6: (4, 605), 7: (1, 901000016)},
    }

    def load(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.players = data.get("players", {})
                    self.next_account_id = data.get("next_account_id", 100000001)
                    if self.players:
                        # Sync next_account_id above existing IDs so new accounts never collide
                        max_id = max([int(k) for k in self.players.keys() if str(k).isdigit()] + [100000000])
                        dirty = False
                        synced_next = max(int(self.next_account_id or 100000001), max_id + 1)
                        if self.next_account_id != synced_next:
                            self.next_account_id = synced_next
                            dirty = True
                        # Ensure all catalog items are in owned_items and 2018 defaults are valid
                        all_items = set(load_all_catalog_item_ids())
                        for p in self.players.values():
                            owned = set(p.get("owned_items", []))
                            if all_items - owned:
                                p["owned_items"] = sorted(list(owned | all_items))
                                dirty = True
                            # collectionheadpic.csv IsOpen=0 for 902000001..902000003; open starts at 902000004
                            hp = int(p.get("head_pic", 902000004))
                            if hp <= 902000003 or hp < 902000000:
                                p["head_pic"] = 902000004
                                dirty = True
                            if int(p.get("banner_id", 0)) <= 0:
                                p["banner_id"] = 901000001
                                dirty = True
                            if not isinstance(p.get("slots"), list) or len(p.get("slots", [])) != 2:
                                p["slots"] = [903000001, 904000001]
                                dirty = True
                            if "loadouts" not in p or not isinstance(p.get("loadouts"), list):
                                p["loadouts"] = [500000001]
                                dirty = True
                            if not p.get("skills"):
                                p["skills"] = [101, 201, 301, 401, 501, 601]
                                dirty = True
                            # Ensure all 8 default profiles exist and active avatar is consistent
                            act_id = self._normalize_avatar_id(p.get("active_avatar_id", 102000004))
                            if str(act_id) not in DEFAULT_PROFILES:
                                act_id = 102000004
                            if p.get("active_avatar_id") != act_id:
                                p["active_avatar_id"] = act_id
                                dirty = True
                            profs = p.setdefault("profiles", {})
                            for def_aid, def_val in DEFAULT_PROFILES.items():
                                if def_aid not in profs:
                                    profs[def_aid] = self._clone_profile(def_val)
                                    dirty = True
                                elif not profs[def_aid].get("clothes"):
                                    profs[def_aid]["clothes"] = list(def_val["clothes"])
                                    dirty = True
                            for aid_str, pdata in profs.items():
                                try:
                                    want_sel = (int(aid_str) == act_id)
                                    if pdata.get("is_selected") != want_sel:
                                        pdata["is_selected"] = want_sel
                                        dirty = True
                                except ValueError:
                                    pass
                        if dirty:
                            self.save()
                        return
            except Exception as e:
                print(f"[Database] Error reading database: {e}")
        self._init_default()

    def save(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump({
                    "next_account_id": self.next_account_id,
                    "players": self.players
                }, f, indent=2)
        except Exception as e:
            print(f"[Database] Error saving database: {e}")

    def _init_default(self):
        self.players = {}
        self.create_account(
            account_id=100000001,
            nickname="SMOKEY-DEV",
            open_id="guest_default"
        )
        self.next_account_id = max(int(self.next_account_id or 100000001), 100000002)
        self.save()

    def create_account(self, account_id: int = None, nickname: str = "", open_id: str = "") -> dict:
        if account_id is None:
            while str(self.next_account_id) in self.players:
                self.next_account_id += 1
            account_id = self.next_account_id
            self.next_account_id += 1
        elif int(account_id) >= int(self.next_account_id or 100000001):
            self.next_account_id = int(account_id) + 1

        if not nickname:
            nickname = "SMOKEY-DEV" if int(account_id) == 100000001 else f"Survivor_{int(account_id) % 10000}"

        now = int(time.time())
        catalog_items = load_all_catalog_item_ids()
        
        # Deep copy profiles
        profiles = {k: self._clone_profile(v) for k, v in DEFAULT_PROFILES.items()}

        account = {
            "account_id": account_id,
            "open_id": open_id,
            "nickname": nickname,
            "level": 25,
            "exp": 60000,
            "coins": 999999,
            "gems": 999999,
            "region": "IND",
            "created_at": now - 86400 * 30,
            "active_avatar_id": 102000004,  # Adam (0x06145f44)
            "clan_id": 0,
            "rank": 1,
            "ranking_points": 1200,
            "max_rank": 1,
            "banner_id": 901000001,
            "head_pic": 902000004,
            "loadouts": [500000001],
            "slots": [903000001, 904000001],
            "owned_items": catalog_items,
            "skills": [101, 201, 301, 401, 501, 601],
            "profiles": profiles
        }
        self.players[str(account_id)] = account
        return account

    def get_or_create(self, open_id: str = "") -> dict:
        with self._get_lock():
            clean_oid = str(open_id or "").strip()
            if not clean_oid or clean_oid in ("guest_default", "100000001"):
                for acc in self.players.values():
                    if acc.get("open_id") in ("guest_default", "100000001") or str(acc.get("account_id")) == "100000001":
                        return acc
                clean_oid = clean_oid or "guest_default"

            for acc in self.players.values():
                if acc.get("open_id") == clean_oid:
                    return acc

            acc = self.create_account(open_id=clean_oid)
            self.save()
            return acc

    def get_by_id(self, account_id: int, fallback_default: bool = True):
        with self._get_lock():
            acc = self.players.get(str(account_id))
            if acc is not None:
                return acc
            if not fallback_default:
                return None
            if self.players:
                return next(iter(self.players.values()))
            acc = self.create_account(account_id=account_id)
            self.save()
            return acc

    def update_nickname(self, account_id: int, new_nickname: str):
        acc = self.get_by_id(account_id)
        acc["nickname"] = new_nickname
        self.save()
        return acc

    def select_avatar(self, account_id: int, avatar_id: int):
        acc = self.get_by_id(account_id)
        avatar_id = int(avatar_id)
        if avatar_id in (1, 0): avatar_id = 101000001
        elif avatar_id == 2: avatar_id = 102000004
        acc["active_avatar_id"] = avatar_id
        for aid_str, pdata in acc.get("profiles", {}).items():
            try:
                aid = int(aid_str)
                pdata["is_selected"] = (aid == avatar_id)
            except ValueError:
                pass
        self.save()
        return acc

    def _ensure_profile(self, acc: dict, avatar_id: int) -> str:
        aid = self._normalize_avatar_id(avatar_id)
        av_key = str(aid)
        if av_key not in acc.setdefault("profiles", {}):
            def_prof = DEFAULT_PROFILES.get(av_key, {
                "unlocked_level": 1, "skin_color": 1,
                "clothes": [211000000, 203000001, 204000001, 205000001],
                "skills": [], "is_selected": False
            })
            acc["profiles"][av_key] = self._clone_profile(def_prof)
        return av_key

    def _sync_selected_avatar(self, acc: dict, active_id: int):
        act_id = self._normalize_avatar_id(active_id)
        acc["active_avatar_id"] = act_id
        for aid_str, pdata in acc.get("profiles", {}).items():
            try:
                pdata["is_selected"] = (int(aid_str) == act_id)
            except ValueError:
                pass

    def update_clothes(self, account_id: int, avatar_id: int, clothes: list, skin_color: int):
        acc = self.get_by_id(account_id)
        av_key = self._ensure_profile(acc, avatar_id)
        if clothes:
            acc["profiles"][av_key]["clothes"] = [int(c) for c in clothes if int(c) > 0]
        if skin_color > 0:
            acc["profiles"][av_key]["skin_color"] = int(skin_color)
        self._sync_selected_avatar(acc, int(av_key))
        self.save()
        return acc

    def equip_skill(self, account_id: int, avatar_id: int, slot_id: int, skill_id: int):
        acc = self.get_by_id(account_id)
        av_key = self._ensure_profile(acc, avatar_id)
        prof = acc["profiles"][av_key]

        # Build slot -> skill map from existing equiped_skills or legacy skills list
        slot_map = {}
        if isinstance(prof.get("equiped_skills"), list):
            for entry in prof["equiped_skills"]:
                if isinstance(entry, dict) and int(entry.get("skill_id", 0)) > 0:
                    slot_map[int(entry.get("slot_id", 0))] = int(entry["skill_id"])
        else:
            for idx, sid in enumerate(prof.get("skills", [])):
                if int(sid) > 0:
                    slot_map[idx] = int(sid)

        sid_int = int(skill_id)
        slot_int = int(slot_id)
        if sid_int > 0:
            slot_map[slot_int] = sid_int
            acct_skills = acc.setdefault("skills", [])
            if sid_int not in acct_skills:
                acct_skills.append(sid_int)
        else:
            slot_map.pop(slot_int, None)

        ordered = sorted(slot_map.items(), key=lambda kv: kv[0])
        prof["equiped_skills"] = [{"slot_id": k, "skill_id": v} for k, v in ordered]
        prof["skills"] = [v for _, v in ordered]
        self.save()
        return acc

    def unlock_profile(self, account_id: int, avatar_id: int, unlock_level: int = 1):
        acc = self.get_by_id(account_id)
        av_key = self._ensure_profile(acc, avatar_id)
        aid = int(av_key)
        prof = acc["profiles"][av_key]
        cur_lvl = int(prof.get("unlocked_level", 1))
        target_lvl = max(cur_lvl, int(unlock_level) if int(unlock_level) > 0 else cur_lvl + 1)
        prof["unlocked_level"] = min(target_lvl, 7)

        award_items = []
        lvl_rewards = self._AVATAR_LEVEL_REWARDS.get(aid, {})
        for lvl in range(1, prof["unlocked_level"] + 1):
            reward = lvl_rewards.get(lvl)
            if not reward:
                continue
            rtype, rid = reward
            if rtype == 4:  # Skill
                acct_skills = acc.setdefault("skills", [])
                if rid not in acct_skills:
                    acct_skills.append(rid)
            elif rtype == 1:  # Item
                owned = acc.setdefault("owned_items", [])
                if rid not in owned:
                    owned.append(rid)
                award_items.append(rid)

        self.save()
        return acc, award_items

    def select_banner(self, account_id: int, banner_id: int):
        acc = self.get_by_id(account_id)
        if int(banner_id) > 0:
            acc["banner_id"] = int(banner_id)
            self.save()
        return acc

    def select_head_pic(self, account_id: int, head_pic: int):
        acc = self.get_by_id(account_id)
        if int(head_pic) > 0:
            acc["head_pic"] = int(head_pic)
            self.save()
        return acc

    def select_slots(self, account_id: int, slots: list):
        acc = self.get_by_id(account_id)
        clean = [int(s) for s in (slots or []) if int(s) > 0]
        if clean:
            acc["slots"] = clean
            self.save()
        return acc

    def select_loadouts(self, account_id: int, loadouts: list):
        acc = self.get_by_id(account_id)
        acc["loadouts"] = [int(x) for x in (loadouts or []) if int(x) > 0]
        self.save()
        return acc

    def _get_lock(self):
        import threading
        lock = getattr(self, "_lock", None)
        if lock is None:
            lock = threading.RLock()
            self._lock = lock
        return lock

    def grant_items(self, account_id: int, items: list):
        """Grant list of (item_id, count) tuples cleanly and persist."""
        with self._get_lock():
            acc = self.get_by_id(account_id)
            owned = acc.setdefault("owned_items", [])
            counts = acc.setdefault("item_counts", {})
            for raw_id, raw_cnt in items:
                iid = int(raw_id)
                cnt = max(1, int(raw_cnt))
                if iid <= 0:
                    continue
                if iid not in owned:
                    owned.append(iid)
                cur = int(counts.get(str(iid), 0))
                counts[str(iid)] = cur + cnt
            self.save()
            return acc

    def purchase_store_item(self, account_id: int, store_item_id: int, cnt: int = 1, currency_type: int = 1):
        """Buy an item from the 2018 store catalog using coins (1) or gems (2)."""
        qty = max(1, int(cnt or 1))
        catalog = get_store_catalog()
        by_store_id = {entry["store_id"]: entry for entry in catalog}
        by_item_id = {entry["item_id"]: entry for entry in catalog}
        entry = by_store_id.get(int(store_item_id)) or by_item_id.get(int(store_item_id))
        if entry:
            target_item_id = int(entry["item_id"])
            unit_coins = int(entry.get("coins_price", 0))
            unit_gems = int(entry.get("gems_price", 0))
        else:
            target_item_id = int(store_item_id) if int(store_item_id) >= 100000000 else 500000001
            unit_coins = 500
            unit_gems = 50

        with self._get_lock():
            acc = self.get_by_id(account_id)
            coins_delta = 0
            gems_delta = 0
            if int(currency_type) == 2:
                cost = max(1, unit_gems) * qty
                cur_gems = int(acc.get("gems", 0))
                if cur_gems >= cost:
                    acc["gems"] = cur_gems - cost
                    gems_delta = cost
            else:
                cost = max(1, unit_coins) * qty
                cur_coins = int(acc.get("coins", 0))
                if cur_coins >= cost:
                    acc["coins"] = cur_coins - cost
                    coins_delta = cost

            self.grant_items(account_id, [(target_item_id, qty)])
            acc = self.get_by_id(account_id)
            return acc, target_item_id, qty, coins_delta, gems_delta

    def open_bundle(self, account_id: int, bundle_item_id: int):
        """Open a 2018 bundle (700xxxxxx) into its outfit/item contents."""
        bid = int(bundle_item_id)
        drop_ids = list(BUNDLE_CONTENTS.get(bid, (203000060, 204000043, 205000035)))
        with self._get_lock():
            acc = self.get_by_id(account_id)
            counts = acc.setdefault("item_counts", {})
            cur_cnt = int(counts.get(str(bid), 1 if bid in acc.get("owned_items", []) else 0))
            if cur_cnt > 0:
                counts[str(bid)] = max(0, cur_cnt - 1)
            self.grant_items(account_id, [(iid, 1) for iid in drop_ids])
            acc = self.get_by_id(account_id)
            return acc, drop_ids, [bid]

    def open_treasure_box(self, account_id: int, treasure_id: int, box_type: int = 1):
        """Open a Luck Royale chest (treasure_id 1=Gem, 2=Gold) or vault box (400xxxxxx)."""
        import random
        tid = int(treasure_id)
        btype = int(box_type or 1)
        draws = 10 if (btype == 10 or (btype == 2 and tid in (1, 2))) else 1
        meta = load_item_catalog_meta()
        pool_clothes = [iid for iid, m in meta.items() if m["type"] == "2"]
        pool_bundles = [iid for iid, m in meta.items() if m["type"] == "7"]
        pool_frags = [iid for iid, m in meta.items() if m["type"] == "8"]
        pool_loadouts = [iid for iid, m in meta.items() if m["type"] == "5"]
        fallback_pool = pool_clothes or [203000005, 204000043, 205000026]

        with self._get_lock():
            acc = self.get_by_id(account_id)
            counts = acc.setdefault("item_counts", {})
            bonus_coins = 0
            left_box_num = 0

            if tid == 1:  # Gem Royale
                cost = 1000 if draws == 10 else 100
                cur = int(acc.get("gems", 0))
                if cur >= cost:
                    acc["gems"] = cur - cost
                combined = pool_bundles + pool_clothes[:60] + pool_frags
                dropped = [random.choice(combined or fallback_pool) for _ in range(draws)]
            elif tid == 2:  # Gold Royale
                cost = 5000 if draws == 10 else 500
                cur = int(acc.get("coins", 0))
                if cur >= cost:
                    acc["coins"] = cur - cost
                combined = pool_clothes + pool_frags + pool_loadouts
                dropped = [random.choice(combined or fallback_pool) for _ in range(draws)]
                bonus_coins = 100 * draws
                acc["coins"] = int(acc.get("coins", 0)) + bonus_coins
            else:
                # Vault treasure box (400000001..400000010)
                cur_cnt = int(counts.get(str(tid), 1 if tid in acc.get("owned_items", []) else 0))
                used = min(draws, max(1, cur_cnt))
                left_box_num = max(0, cur_cnt - used)
                counts[str(tid)] = left_box_num
                specific = TREASURE_BOX_POOLS.get(tid)
                pool = specific or (pool_bundles + pool_clothes[:80] + pool_loadouts)
                dropped = [random.choice(pool or fallback_pool) for _ in range(draws)]

            self.grant_items(account_id, [(iid, 1) for iid in dropped])
            acc = self.get_by_id(account_id)
            return acc, dropped, bonus_coins, left_box_num


_ITEM_META_CACHE = None


def load_item_catalog_meta():
    """Load database/items.csv metadata keyed by integer item_id."""
    global _ITEM_META_CACHE
    if _ITEM_META_CACHE is not None:
        return _ITEM_META_CACHE
    import csv
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "items.csv")
    meta = {}
    if os.path.exists(csv_path):
        try:
            with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
                reader = csv.reader(f)
                next(reader, None)
                next(reader, None)
                for row in reader:
                    if not row or not row[0].strip().isdigit():
                        continue
                    iid = int(row[0].strip())
                    meta[iid] = {
                        "id": iid,
                        "type": (row[1].strip() if len(row) > 1 else ""),
                        "collection_type": (row[2].strip() if len(row) > 2 else ""),
                        "sex": (row[3].strip() if len(row) > 3 else "0"),
                        "name": (row[4].strip() if len(row) > 4 else ""),
                        "desc": (row[5].strip() if len(row) > 5 else ""),
                        "is_unique": (row[9].strip() == "1" if len(row) > 9 else True),
                    }
        except Exception:
            pass
    _ITEM_META_CACHE = meta
    return meta


BUNDLE_CONTENTS = {
    700000001: (203000060, 205000035),
    700000002: (203000097, 204000043, 205000026),
    700000003: (203000056, 204000043, 205000026),
    700000004: (203000058, 204000045, 205000028),
    700000005: (203000059, 204000046, 205000029),
    700000006: (203000057, 204000044, 205000027),
    700000007: (203000062, 204000048, 205000031),
    700000008: (203000063, 204000049, 205000032),
    700000009: (203000064, 204000050, 205000033),
    700000010: (203000065, 204000051, 205000034),
    700000011: (203000090, 204000062, 205000046),
    700000012: (203000091, 204000063, 205000047),
    700000013: (203000099, 204000045, 205000028),
    700000014: (203000097, 204000043, 205000026),
    700000015: (203000069, 204000055, 205000041, 211000002),
    700000016: (203000073, 204000059, 205000045, 211000001),
    700000017: (203000127, 204000075, 205000055),
    700000018: (211000012, 203000128, 204000076, 205000056),
    700000019: (211000007, 203000129, 204000077, 205000057),
    700000020: (211000008, 203000130, 204000078, 205000058),
    700000021: (203000131, 204000079, 205000059),
    700000022: (203000132, 204000080, 205000060),
    700000023: (203000069, 204000055, 205000041),
    700000024: (203000073, 204000059, 205000045),
    700000025: (211000011, 203000135, 204000083, 205000063),
    700000026: (203000136, 204000084, 205000064),
    700000027: (203000137, 204000085, 205000059),
    700000028: (203000138, 204000086, 205000060),
}

TREASURE_BOX_POOLS = {
    400000005: (209000002, 209000003, 209000004, 209000014, 209000015),
    400000007: (700000019, 700000020, 211000007, 203000129, 203000130),
    400000008: (700000021, 700000022, 203000131, 203000132, 204000079),
    400000009: (700000023, 700000024, 203000069, 203000073, 203000092),
}

_STORE_CATALOG_CACHE = None


def get_store_catalog():
    """Build deterministic StoreDesc list from 2018 database/items.csv."""
    global _STORE_CATALOG_CACHE
    if _STORE_CATALOG_CACHE is not None:
        return _STORE_CATALOG_CACHE
    meta = load_item_catalog_meta()
    catalog = []
    store_id = 1
    ordered_ids = []
    for t_code, limit in (("7", 28), ("4", 10), ("5", 3), ("1", 14), ("2", 120), ("9", 43)):
        matches = [iid for iid, m in sorted(meta.items()) if m["type"] == t_code]
        ordered_ids.extend(matches[:limit])

    for iid in ordered_ids:
        m = meta[iid]
        itype = m["type"]
        if itype == "7":
            coins_price, gems_price, tag_type = 0, 499, 2
        elif itype == "4":
            coins_price, gems_price, tag_type = 500, 25, 3
        elif itype == "5":
            coins_price, gems_price, tag_type = 300, 15, 0
        elif itype == "1":
            coins_price, gems_price, tag_type = 8000, 499, 2
        elif itype == "9":
            coins_price, gems_price, tag_type = 1500, 150, 0
        else:
            coins_price, gems_price, tag_type = 1000, 99, 0

        catalog.append({
            "store_id": store_id,
            "item_id": iid,
            "name": m["name"] or f"ITEM_{iid}",
            "desc": m["desc"] or m["name"] or f"ITEM_{iid}",
            "coins_price": coins_price,
            "gems_price": gems_price,
            "tag_type": tag_type,
            "tag_value": 0,
            "limited_purchase_times": 0,
            "purchase_times": 0,
            "is_new": (itype in ("4", "7")),
        })
        store_id += 1

    _STORE_CATALOG_CACHE = catalog
    return catalog
