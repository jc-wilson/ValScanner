"""Image locations for QML.

Every helper returns a URL string QML can put straight into ``Image.source``:
a ``file:///`` URL for images cached on disk, a valorant-api.com URL when the
image is not cached yet, or ``""`` when there is nothing to show.
"""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

from core.app_state import get_external_path

_MEDIA = "https://media.valorant-api.com"


def _file_url(path):
    return Path(path).resolve().as_uri() if path and os.path.exists(path) else ""


def _safe_name(name):
    return re.sub(r'[\\/*?:"<>|]', "_", str(name))


def _norm(asset_id):
    return str(asset_id or "").strip().lower()


@lru_cache(maxsize=None)
def _load_json(relative_path):
    try:
        with open(get_external_path(relative_path), "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def clear_caches():
    _load_json.cache_clear()
    _agent_index.cache_clear()
    _map_index.cache_clear()
    _skin_index.cache_clear()
    _buddy_index.cache_clear()
    _title_index.cache_clear()


# --- agents ---------------------------------------------------------------

@lru_cache(maxsize=None)
def _agent_index():
    index = {}
    for agent in (_load_json(os.path.join("core", "agent_uuids.json")) or {}).get("data", []):
        if agent.get("isPlayableCharacter") and agent.get("displayName"):
            index[agent["displayName"]] = agent
    return index


def agent_icon(name):
    """Small square agent icon (cached in assets/agents)."""
    if not name or name in ("N/A", "Unknown"):
        return ""
    local = _file_url(get_external_path(os.path.join("assets", "agents", f"{_safe_name(name)}.png")))
    if local:
        return local
    agent = _agent_index().get(name) or {}
    return agent.get("displayIconSmall") or agent.get("displayIcon") or ""


def agent_portrait(name):
    """Large agent art for detail panels (loaded from valorant-api.com)."""
    agent = _agent_index().get(name) or {}
    return agent.get("fullPortrait") or agent.get("displayIcon") or ""


def agent_role(name):
    agent = _agent_index().get(name) or {}
    return ((agent.get("role") or {}).get("displayName")) or ""


def agent_role_icon(name):
    agent = _agent_index().get(name) or {}
    return ((agent.get("role") or {}).get("displayIcon")) or ""


def agent_uuid(name):
    return (_agent_index().get(name) or {}).get("uuid") or ""


# --- player cards and titles ------------------------------------------------

def player_card(card_id):
    """The wide banner a player has equipped (loaded from valorant-api.com)."""
    card_id = _norm(card_id)
    return f"{_MEDIA}/playercards/{card_id}/wideart.png" if len(card_id) == 36 else ""


@lru_cache(maxsize=None)
def _title_index():
    titles = (_load_json(os.path.join("core", "title_uuids.json")) or {}).get("data", [])
    return {_norm(title.get("uuid")): title.get("titleText") or "" for title in titles}


def player_title(title_id):
    return _title_index().get(_norm(title_id), "")


# --- ranks ----------------------------------------------------------------

def rank_icon(rank_name):
    if not rank_name or rank_name in ("N/A", "Unknown"):
        return ""
    name = str(rank_name).strip().capitalize()
    return _file_url(get_external_path(os.path.join("assets", "ranks", f"{_safe_name(name)}.png")))


# --- maps -----------------------------------------------------------------

@lru_cache(maxsize=None)
def _map_index():
    index = {}
    for map_data in (_load_json(os.path.join("core", "map_uuids.json")) or {}).get("data", []):
        for key in (map_data.get("uuid"), map_data.get("mapUrl")):
            if key:
                index[_norm(key)] = map_data
    return index


def map_info(map_identifier):
    """Return ``{"uuid", "name", "image", "splash"}`` for a map UUID or mapUrl."""
    key = _norm(map_identifier)
    if not key:
        return {"uuid": "", "name": "", "image": "", "splash": ""}
    data = _map_index().get(key) or {}
    uuid = _norm(data.get("uuid")) or key
    local = _file_url(get_external_path(os.path.join("assets", "maps", f"{uuid}.png")))
    return {
        "uuid": uuid,
        "name": data.get("displayName") or "",
        "image": local or data.get("listViewIconTall") or "",
        "splash": data.get("listViewIcon") or data.get("splash") or (f"{_MEDIA}/maps/{uuid}/listviewicon.png" if len(uuid) == 36 else ""),
    }


# --- skins and buddies ------------------------------------------------------

@lru_cache(maxsize=None)
def _skin_index():
    """skin / chroma / level UUID -> (display name, remote icon URL, weapon skin UUID)."""
    index = {}
    for skin in (_load_json(os.path.join("core", "skin_uuids.json")) or {}).get("data", []):
        skin_uuid = _norm(skin.get("uuid"))
        base = (skin.get("chromas") or [{}])[0]
        skin_icon = (skin.get("displayIcon") or skin.get("fullRender")
                     or base.get("displayIcon") or base.get("fullRender") or "")
        name = skin.get("displayName") or ""
        if name == "Standard Bulldog":  # its icons are an X placeholder; the render is the real gun
            skin_icon = base.get("fullRender") or skin_icon
        if skin_uuid:
            index[skin_uuid] = (name, skin_icon, skin_uuid)
        for chroma in skin.get("chromas", []) or []:
            chroma_uuid = _norm(chroma.get("uuid"))
            if chroma_uuid:
                chroma_icon = chroma.get("displayIcon") or chroma.get("fullRender") or skin_icon
                if name in ("Standard Warden", "Standard Bulldog") and skin_icon:
                    chroma_icon = skin_icon
                index[chroma_uuid] = (chroma.get("displayName") or name, chroma_icon, skin_uuid)
        for level in skin.get("levels", []) or []:
            level_uuid = _norm(level.get("uuid"))
            if level_uuid and level_uuid not in index:
                index[level_uuid] = (level.get("displayName") or name, skin_icon, skin_uuid)
    return index


@lru_cache(maxsize=None)
def _buddy_index():
    index = {}
    for buddy in (_load_json(os.path.join("core", "buddy_uuids.json")) or {}).get("data", []):
        for level in buddy.get("levels", []) or []:
            level_uuid = _norm(level.get("uuid"))
            if level_uuid:
                index[level_uuid] = (buddy.get("displayName") or "", buddy.get("displayIcon") or "")
    return index


def skin_icon(asset_id):
    asset_id = _norm(asset_id)
    if not asset_id:
        return ""
    local = _file_url(get_external_path(os.path.join("assets", "skins", f"{asset_id}.png")))
    if local:
        return local
    return (_skin_index().get(asset_id) or ("", "", ""))[1]


def skin_name(asset_id):
    entry = _skin_index().get(_norm(asset_id))
    return entry[0] if entry else ""


def clean_skin_name(raw_name):
    """'Reaver Vandal Level 4' -> 'Reaver Vandal'; '... Variant 2 Red' -> base name."""
    name = str(raw_name or "").strip().split("\n")[0].strip()
    for marker in (" Level", " Variant", " ("):
        index = name.find(marker)
        if index > 0:
            name = name[:index].strip()
    return name


def buddy_icon(asset_id):
    asset_id = _norm(asset_id)
    if not asset_id:
        return ""
    local = _file_url(get_external_path(os.path.join("assets", "buddies", f"{asset_id}.png")))
    if local:
        return local
    return (_buddy_index().get(asset_id) or ("", ""))[1]
