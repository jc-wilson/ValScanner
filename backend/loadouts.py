"""Loadout presets and owned-skin choices, without any screen code.

Presets are JSON lists in ``loadouts/<name>.json`` ordered by
``PRESET_WEAPON_ORDER`` -- the same files the old UI reads and writes.
"""
import json
import os

from backend import assets
from core.weapons import PRESET_WEAPON_ORDER, WEAPON_ORDER, preset_to_weapon_skins

CURRENT_LOADOUT = "Current Loadout"


def _first(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def sanitize_preset_name(name):
    cleaned = "".join(c for c in str(name or "").strip() if c.isalnum() or c in (" ", "-", "_")).strip()
    return "" if cleaned == CURRENT_LOADOUT else cleaned


class PresetStore:
    def __init__(self, directory):
        self.directory = directory

    def _path(self, name):
        return os.path.join(self.directory, f"{name}.json")

    def names(self):
        names = [CURRENT_LOADOUT]
        if os.path.isdir(self.directory):
            for filename in sorted(os.listdir(self.directory), key=str.lower):
                if filename.endswith(".json") and filename[:-5] != CURRENT_LOADOUT:
                    names.append(filename[:-5])
        return names

    def read(self, name):
        try:
            with open(self._path(name), "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, (list, dict)) else None
        except (OSError, ValueError):
            return None

    def write(self, name, selected_list):
        os.makedirs(self.directory, exist_ok=True)
        with open(self._path(name), "w", encoding="utf-8") as handle:
            json.dump(list(selected_list), handle)

    def delete(self, name):
        if name == CURRENT_LOADOUT:
            return False
        try:
            os.remove(self._path(name))
            return True
        except OSError:
            return False


def skins_to_preset_list(skins):
    """weapon -> skin dict  ->  list ordered like PRESET_WEAPON_ORDER."""
    return [_first(skins.get(weapon)) for weapon in PRESET_WEAPON_ORDER]


def preset_list_to_skins(preset, uuid_handler, base_skins=None):
    skins = dict(base_skins or {})
    skins.update(preset_to_weapon_skins(preset, uuid_handler))
    return skins


def weapon_tiles(skins, buddies):
    rows = []
    for weapon in WEAPON_ORDER:
        skin_id = _first(skins.get(weapon))
        buddy_id = buddies.get(weapon)
        if isinstance(buddy_id, dict):
            buddy_id = buddy_id.get("CharmID", buddy_id.get("CharmLevelID", ""))
        buddy_id = _first(buddy_id)
        full_name = assets.skin_name(skin_id) if skin_id else ""
        rows.append({
            "weapon": weapon,
            "skinId": str(skin_id or ""),
            "name": assets.clean_skin_name(full_name) or ("Melee" if weapon == "Knife" else f"Standard {weapon}"),
            "fullName": full_name,
            "image": assets.skin_icon(skin_id),
            "buddyImage": assets.buddy_icon(buddy_id),
        })
    return rows


def owned_skin_options(weapon, owned_items, uuid_handler):
    """Owned skins for a weapon, one entry per skin (levels collapsed)."""
    levels = (owned_items or {}).get("Skins", {}).get(weapon, []) or []
    variants_by_weapon = (owned_items or {}).get("Variants", {}) or {}
    owned_variants = [v for values in variants_by_weapon.values() for v in (values or [])]
    options, seen = [], set()
    for level_id in levels:
        skin_id = uuid_handler.level_uuid_to_skin_uuid(level_id)
        name = assets.clean_skin_name(uuid_handler.skin_converter(skin_id) or assets.skin_name(skin_id))
        if not name or name in seen:
            continue
        seen.add(name)
        options.append({
            "id": skin_id,
            "name": name,
            "image": assets.skin_icon(skin_id),
            "variantCount": max(0, len(uuid_handler.variant_finder(skin_id, owned_variants)) - 1),
        })
    options.sort(key=lambda option: option["name"].lower())
    return options


def variant_options(skin_id, owned_items, uuid_handler):
    variants_by_weapon = (owned_items or {}).get("Variants", {}) or {}
    owned_variants = [v for values in variants_by_weapon.values() for v in (values or [])]
    return [
        {"id": variant_id, "name": str(uuid_handler.skin_converter(variant_id) or assets.skin_name(variant_id)).replace("\n", " "), "image": assets.skin_icon(variant_id)}
        for variant_id in uuid_handler.variant_finder(skin_id, owned_variants)
    ]
