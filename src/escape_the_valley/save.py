"""Save/load system — JSON serialization of full game state."""

from __future__ import annotations

import copy
import json
import logging
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .backpack_models import (
    BackpackState,
    ParcelRecord,
    PermitRecord,
    SentParcelRecord,
    SettlementRecord,
)
from .models import (
    Biome,
    Condition,
    GMProfile,
    JournalEntry,
    MapNode,
    MemoryCard,
    Pace,
    PartyMember,
    PartyState,
    RunState,
    SeededRNG,
    SuppliesState,
    TimeOfDay,
    Trait,
    TwistModifier,
    WagonState,
)
from .resources import DEFAULT_SUPPLIES, RESOURCE_CATALOG

log = logging.getLogger(__name__)

SAVE_DIR = ".trail"
SAVE_FILE = "run.json"
# Wallet/issuer seeds live in a local, gitignored sidecar — never in run.json
# (ledger-001 / ENG-A-04). .trail/ is already gitignored per the save format.
SECRETS_FILE = "secrets.json"

# ENG-B-04: save-format version. Bump when _state_to_dict changes shape in a way
# old loaders can't read. A save with a future version loads as "incompatible".
SAVE_VERSION = 1


@dataclass
class LoadResult:
    """Structured outcome of a load attempt (ENG-B-04).

    Exactly one of state / reason is meaningful:
      * ok=True  → state is a RunState, reason="".
      * ok=False → state is None, reason is a stable machine-readable code:
            "no_save"      — no save file present
            "corrupt"      — file unreadable / not valid JSON / wrong shape
            "incompatible" — readable but from a newer SAVE_VERSION
    """

    ok: bool
    state: RunState | None = None
    reason: str = ""


def _enum_to_str(obj):
    """Custom serializer for enums."""
    if hasattr(obj, "value"):
        return obj.value
    raise TypeError(f"Not serializable: {type(obj)}")


def save_game(state: RunState, base_path: Path | None = None) -> Path:
    """Save the current game state to disk.

    The write is atomic and concurrency-tolerant: the JSON is written to a
    temp file in the SAME directory as run.json, then os.replace()'d over it.
    os.replace() is atomic on both POSIX and Windows, so run.json is only ever
    seen as the previous complete file or the new complete file — never a
    half-written one, even if the process is killed mid-save. This removes the
    partial-write corruption risk independent of any UI-thread serialization.
    """
    base = base_path or Path(".")
    save_dir = base / SAVE_DIR
    save_dir.mkdir(parents=True, exist_ok=True)
    save_path = save_dir / SAVE_FILE

    data = _state_to_dict(state, include_pending_event=True)
    payload = json.dumps(data, indent=2, default=_enum_to_str)
    _atomic_write_text(save_path, payload)

    # Secrets go to a local-only sidecar, keyed by run_id (ledger-001/ENG-A-04).
    _write_secrets_sidecar(save_dir, state)
    return save_path


def _atomic_write_text(target: Path, text: str) -> None:
    """Write text to ``target`` atomically.

    Writes to a uniquely-named temp file in the SAME directory (so os.replace()
    stays on one filesystem and is truly atomic), flushes + fsyncs to durably
    land the bytes, then os.replace()'s the temp over ``target``. On any failure
    the temp file is removed so no leftover ``*.tmp`` is left behind.
    """
    target_dir = target.parent
    fd, tmp_name = tempfile.mkstemp(
        dir=target_dir, prefix=f"{target.name}.", suffix=".tmp"
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        # Never leave a half-written temp file behind (incl. on KeyboardInterrupt).
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


def _write_secrets_sidecar(save_dir: Path, state: RunState) -> None:
    """Persist wallet/issuer seeds to .trail/secrets.json, keyed by run_id.

    The file is local-only and lives under the already-gitignored .trail/ dir.
    Other runs' secrets in the same file are preserved.
    """
    bp = state.backpack
    secrets_path = save_dir / SECRETS_FILE

    # Load any existing sidecar so we don't clobber other runs' secrets.
    store: dict = {}
    if secrets_path.exists():
        corrupt = False
        try:
            loaded = json.loads(secrets_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                store = loaded
            else:
                corrupt = True
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            corrupt = True

        if corrupt:
            log.warning(
                "%s is unreadable or malformed; quarantining before rewrite",
                SECRETS_FILE,
            )
            quarantined = _backup_corrupt_save(secrets_path)
            if quarantined is not None:
                try:
                    quarantined.chmod(0o600)
                except OSError:
                    pass
            store = {}

    if bp.wallet_secret or bp.issuer_secret:
        store[state.run_id] = {
            "wallet_secret": bp.wallet_secret,
            "issuer_secret": bp.issuer_secret,
        }
    else:
        # Nothing to persist for this run — drop any stale entry.
        store.pop(state.run_id, None)

    _atomic_write_text(secrets_path, json.dumps(store, indent=2))
    # Restrictive intent — local-only file (best-effort; no-op on Windows ACLs).
    try:
        secrets_path.chmod(0o600)
    except OSError:
        pass


def _read_secrets_sidecar(save_dir: Path, run_id: str) -> dict:
    """Read wallet/issuer seeds for run_id from .trail/secrets.json.

    Returns an empty dict if the sidecar or entry is absent/unreadable.
    """
    secrets_path = save_dir / SECRETS_FILE
    try:
        if not secrets_path.exists():
            return {}
        store = json.loads(secrets_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return {}
    if not isinstance(store, dict):
        return {}
    entry = store.get(run_id, {})
    return entry if isinstance(entry, dict) else {}


def _backup_corrupt_save(save_path: Path) -> Path | None:
    """TCD-B-03: rename a corrupt run.json to run.json.corrupt-<timestamp> so the
    next autosave can't overwrite (and destroy) the evidence.

    Returns the backup path, or None if the rename failed (best-effort — a
    failure here must not raise into the load path).
    """
    if not save_path.exists():
        return None
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    # Two corrupt loads in the same microsecond would collide on the timestamp
    # alone, and Path.rename() silently overwrites the target — destroying the
    # earlier backup. Append a counter and pick the first name that's free so
    # every corrupt save is preserved.
    backup = save_path.with_name(f"{save_path.name}.corrupt-{ts}")
    if backup.exists():
        counter = 1
        while True:
            backup = save_path.with_name(f"{save_path.name}.corrupt-{ts}-{counter}")
            if not backup.exists():
                break
            counter += 1
    try:
        save_path.rename(backup)
        log.warning("corrupt save backed up to %s", backup.name)
        return backup
    except OSError as e:
        log.warning("could not back up corrupt save %s: %s", save_path, e)
        return None


def load_game_result(base_path: Path | None = None) -> LoadResult:
    """Load a saved game, returning a structured LoadResult (ENG-B-04).

    On a corrupt save the original run.json is renamed to
    run.json.corrupt-<timestamp> BEFORE returning so the next save cannot
    overwrite it (TCD-B-03). A save from a newer SAVE_VERSION is reported as
    "incompatible" and left in place (it may be loadable by a newer build).
    """
    base = base_path or Path(".")
    save_dir = base / SAVE_DIR
    save_path = save_dir / SAVE_FILE

    if not save_path.exists():
        return LoadResult(ok=False, reason="no_save")

    try:
        data = json.loads(save_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as e:
        log.warning("save file unreadable (%s); backing up as corrupt", e)
        _backup_corrupt_save(save_path)
        return LoadResult(ok=False, reason="corrupt")

    # Shape check before reconstruct — a non-dict (e.g. a JSON list/scalar) is
    # corrupt, not a game state.
    if not isinstance(data, dict):
        log.warning("save file has wrong top-level shape; backing up as corrupt")
        _backup_corrupt_save(save_path)
        return LoadResult(ok=False, reason="corrupt")

    # ENG-B-04: version branch. A save from a newer build is "incompatible"
    # rather than "corrupt" — distinct, actionable reason for the caller.
    version = data.get("save_version", 0)
    if isinstance(version, int) and version > SAVE_VERSION:
        log.warning(
            "save_version %s is newer than supported %s (incompatible)",
            version, SAVE_VERSION,
        )
        return LoadResult(ok=False, reason="incompatible")

    try:
        state = _dict_to_state(data)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        log.warning("save could not be reconstructed (%s); backing up as corrupt", e)
        _backup_corrupt_save(save_path)
        return LoadResult(ok=False, reason="corrupt")

    # Re-populate wallet/issuer seeds from the local sidecar (ENG-A-04). If the
    # sidecar is absent, the backpack keeps empty secrets — re-derivable/
    # re-enableable; do not crash.
    secrets = _read_secrets_sidecar(save_dir, state.run_id)
    if secrets:
        state.backpack.wallet_secret = secrets.get("wallet_secret", "")
        state.backpack.issuer_secret = secrets.get("issuer_secret", "")

    return LoadResult(ok=True, state=state)


def load_game(base_path: Path | None = None) -> RunState | None:
    """Load a saved game state from disk, or None if absent/corrupt/incompatible.

    Thin back-compat wrapper over load_game_result() — callers that only need
    the state keep the original RunState | None contract. Callers that need to
    distinguish "no save" / "corrupt" / "incompatible" should use
    load_game_result() directly.
    """
    return load_game_result(base_path).state


def has_save(base_path: Path | None = None) -> bool:
    """Check if a save file exists."""
    base = base_path or Path(".")
    return (base / SAVE_DIR / SAVE_FILE).exists()


def _state_to_dict(
    state: RunState,
    *,
    include_pending_event: bool = False,
) -> dict:
    """Convert RunState to serializable dict.

    ``include_pending_event`` defaults to False so callers computing the
    canonical per-step state hash (including the ab628aa 200-seed oracle on
    GamePhase.EVENT steps) remain invariant; ``save_game()`` passes True so
    active pending events round-trip cleanly to disk while remaining omitted
    whenever ``state.pending_event`` is None.
    """
    data = {
        # ENG-B-04: format version, read+branched on load.
        "save_version": SAVE_VERSION,
        "run_id": state.run_id,
        "seed": state.seed,
        "day": state.day,
        "time_of_day": state.time_of_day.value,
        "location_id": state.location_id,
        "destination_id": state.destination_id,
        "distance_remaining": state.distance_remaining,
        "total_distance": state.total_distance,
        "distance_traveled": state.distance_traveled,
        "mode": state.mode,
        "weirdness_level": state.weirdness_level,
        "uncanny_tokens": state.uncanny_tokens,
        "gm_profile": state.gm_profile.value,
        "twists": [t.value for t in state.twists],
        "game_over": state.game_over,
        "victory": state.victory,
        "cause_of_death": state.cause_of_death,
        "rng_counter": state.rng_counter,
        # Full Mersenne-Twister state — authoritative RNG position (ENG-A-01).
        # getstate() returns (version, tuple-of-ints, gauss_next); JSON encodes
        # the inner tuple as a list and setstate() re-tuples it on load.
        "rng_state": state.rng_state,
        "recent_event_tags": state.recent_event_tags,
        "party": {
            "members": [
                {
                    "name": m.name,
                    "health": m.health,
                    "condition": m.condition.value,
                    "traits": [t.value for t in m.traits],
                    "death_cause": m.death_cause,
                }
                for m in state.party.members
            ],
            "morale": state.party.morale,
        },
        "wagon": {
            "condition": state.wagon.condition,
            "animals_health": state.wagon.animals_health,
            "capacity": state.wagon.capacity,
            "pace": state.wagon.pace.value,
        },
        "supplies": state.supplies.to_dict(),
        "journal": [
            {
                "day": e.day,
                "location": e.location,
                "event_id": e.event_id,
                "scene_title": e.scene_title,
                "narration": e.narration,
                "choice_made": e.choice_made,
                "outcome": e.outcome,
                "deltas": e.deltas,
                "tags": e.tags,
            }
            for e in state.journal
        ],
        "map_nodes": [
            {
                "node_id": n.node_id,
                "name": n.name,
                "biome": n.biome.value,
                "hazard": n.hazard,
                "water_available": n.water_available,
                "temperature": n.temperature,
                "is_town": n.is_town,
                "connections": n.connections,
                "distance_to": n.distance_to,
                "cache_supplies": n.cache_supplies,
            }
            for n in state.map_nodes
        ],
        "memory_cards": [
            {
                "id": c.id,
                "kind": c.kind,
                "title": c.title,
                "text": c.text,
                "tags": c.tags,
                "day_created": c.day_created,
                "day_last_seen": c.day_last_seen,
                "entities": c.entities,
                "salience": c.salience,
                "cooldown_until": c.cooldown_until,
                "source": c.source,
            }
            for c in state.memory_cards
        ],
        "resource_crises_seen": state.resource_crises_seen,
        "doctrine": state.doctrine,
        "taboo": state.taboo,
        "rationing_steps": state.rationing_steps,
        "escape_valve_cooldown": state.escape_valve_cooldown,
        "last_action": state.last_action,
        "maintained_turns_remaining": state.maintained_turns_remaining,
        "last_spoilage_day": state.last_spoilage_day,
        "backpack": _backpack_to_dict(state.backpack),
        "callout_level": state.callout_level,
    }
    if include_pending_event and state.pending_event is not None:
        data["pending_event"] = copy.deepcopy(state.pending_event)
    return data


def _dict_to_state(data: dict) -> RunState:
    """Reconstruct RunState from saved dict.

    ENG-B-04: branch on save_version. Version 0 (legacy / pre-versioning) and
    version 1 share the same field-by-field reconstruction below — the .get()
    defaults already provide forward/backward compatibility for added keys.
    A future incompatible bump would dispatch to a dedicated reader here.
    """
    save_version = data.get("save_version", 0)
    if save_version > SAVE_VERSION:
        # Defense in depth — load_game_result() screens this first, but a direct
        # _dict_to_state() caller must not silently misread a newer format.
        raise ValueError(
            f"save_version {save_version} newer than supported {SAVE_VERSION}"
        )

    party_data = data["party"]
    members = [
        PartyMember(
            name=m["name"],
            health=m["health"],
            condition=Condition(m["condition"]),
            traits=[Trait(t) for t in (m["traits"] or [])],
            death_cause=m.get("death_cause") or "",
        )
        for m in party_data["members"]
    ]

    wagon_data = data["wagon"]
    supplies_data = data["supplies"]
    map_data = data.get("map_nodes") or []
    journal_data = data.get("journal") or []

    # F-e86c2e71: destination_id is loaded with NO referential check against
    # map_data, on purpose -- considered and deliberately rejected, not an
    # oversight. The finding's own suggested fix was to validate here and
    # route an unresolvable value through _backup_corrupt_save() (like the
    # save_version/KeyError/TypeError/ValueError paths above already do).
    # That was rejected because it would fight the engine-side fix this same
    # finding requires (step_engine.py._arrive_at_next_node /
    # engine.py._arrive_at_next_node): the mandated recovery there is to fail
    # safe by repointing destination_id at the party's OWN location_id, not
    # to clear it -- so it always re-resolves to a real map_nodes entry (the
    # node itself) on the very next load. A hand-tampered destination_id
    # that has *not* yet been touched by that recovery is the only shape
    # this check could ever actually catch, and it is caught anyway: loading
    # it produces a RunState the engine can no longer be tricked by (dest
    # resolution fails safe, it can never manufacture a false VICTORY,
    # covered by tests/test_save.py::TestDanglingDestinationIdRoundTrip's
    # save/load round trips), so rejecting it here would only add a
    # strictly worse outcome -- the whole
    # run quarantined as "corrupt" and, per cli.py's load_game() collapsing
    # "corrupt" and "no_save" to the same message, presented to the player
    # as "No saved game found" with no in-app recovery -- for a save the
    # engine already knows how to play through safely. Closing the write
    # site is the engine's job now, not the loader's.
    return RunState(
        run_id=data["run_id"],
        seed=data["seed"],
        day=data["day"],
        time_of_day=TimeOfDay(data.get("time_of_day", "morning")),
        location_id=data["location_id"],
        destination_id=data.get("destination_id") or "",
        distance_remaining=data["distance_remaining"],
        total_distance=data.get("total_distance", 0),
        distance_traveled=data.get("distance_traveled", 0),
        mode=data.get("mode", "offline"),
        weirdness_level=data.get("weirdness_level", 2),
        uncanny_tokens=data.get("uncanny_tokens", 2),
        gm_profile=GMProfile(data.get("gm_profile", "fireside")),
        twists=[TwistModifier(t) for t in (data.get("twists") or [])],
        game_over=data.get("game_over", False),
        victory=data.get("victory", False),
        cause_of_death=data.get("cause_of_death") or "",
        rng_counter=data.get("rng_counter", 0),
        # Legacy saves predate rng_state → None triggers counter-replay fallback
        # in the engine (no regression: those runs were already non-deterministic).
        # F-76bab66d: a parseable-but-malformed rng_state must not survive into
        # engine construction (SeededRNG.setstate would raise). Same fallback.
        rng_state=_coerce_rng_state(data.get("rng_state")),
        recent_event_tags=data.get("recent_event_tags") or [],
        party=PartyState(members=members, morale=party_data.get("morale", 70)),
        wagon=WagonState(
            condition=wagon_data["condition"],
            animals_health=wagon_data.get("animals_health", 90),
            capacity=wagon_data.get("capacity", 200),
            pace=Pace(wagon_data.get("pace", "steady")),
        ),
        supplies=_load_supplies(supplies_data),
        journal=[
            JournalEntry(
                day=e["day"],
                location=e["location"],
                event_id=e["event_id"],
                scene_title=e.get("scene_title") or "",
                narration=e.get("narration") or "",
                choice_made=e.get("choice_made") or "",
                outcome=e.get("outcome") or "",
                deltas=e.get("deltas") or {},
                tags=e.get("tags") or [],
            )
            for e in journal_data
        ],
        map_nodes=[
            MapNode(
                node_id=n["node_id"],
                name=n["name"],
                biome=Biome(n["biome"]),
                hazard=n["hazard"],
                water_available=n.get("water_available", True),
                temperature=n.get("temperature", 15),
                is_town=n.get("is_town", False),
                connections=n.get("connections") or [],
                distance_to=n.get("distance_to") or {},
                cache_supplies=n.get("cache_supplies"),
            )
            for n in map_data
        ],
        memory_cards=[
            MemoryCard(
                id=mc["id"],
                kind=mc["kind"],
                title=mc["title"],
                text=mc["text"],
                tags=mc.get("tags") or [],
                day_created=mc.get("day_created", 1),
                day_last_seen=mc.get("day_last_seen", 1),
                entities=mc.get("entities") or [],
                salience=mc.get("salience", 0.5),
                cooldown_until=mc.get("cooldown_until", 0),
                source=mc.get("source", "engine"),
            )
            for mc in (data.get("memory_cards") or [])
        ],
        resource_crises_seen=data.get("resource_crises_seen") or [],
        doctrine=data.get("doctrine") or "",
        taboo=data.get("taboo") or "",
        rationing_steps=data.get("rationing_steps", 0),
        escape_valve_cooldown=data.get("escape_valve_cooldown", 0),
        last_action=data.get("last_action") or "",
        maintained_turns_remaining=data.get(
            "maintained_turns_remaining", 0,
        ),
        # Legacy saves predate this guard -> 0 ("never fired"), same as a
        # fresh run. Worst case for an old in-flight save is one extra
        # spoilage roll on the very next qualifying day, not a regression.
        last_spoilage_day=data.get("last_spoilage_day", 0),
        backpack=_load_backpack(data.get("backpack", {})),
        callout_level=data.get("callout_level") or "verbose",
        pending_event=_load_pending_event(data.get("pending_event")),
    )


def _load_pending_event(raw) -> dict | None:
    """Normalize an optional pending_event snapshot on load."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        log.warning("dropping malformed pending_event (%s)", type(raw).__name__)
        return None
    event_id = raw.get("event_id")
    if not isinstance(event_id, str) or not event_id:
        log.warning("dropping pending_event without valid event_id")
        return None
    raw_choices = raw.get("choices")
    if not isinstance(raw_choices, list):
        log.warning("dropping pending_event with non-list choices")
        return None
    choices = []
    for item in raw_choices:
        if not isinstance(item, dict):
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not cid:
            continue
        choices.append({
            "id": cid,
            "label": str(item.get("label") or "?"),
            "risk_hint": str(item.get("risk_hint") or ""),
            "cost_hint": str(item.get("cost_hint") or ""),
        })
    if not choices:
        return None
    result: dict = {
        "event_id": event_id,
        "title": str(raw.get("title") or ""),
        "narration": str(raw.get("narration") or ""),
        "choices": choices,
    }
    scene = raw.get("scene")
    if isinstance(scene, dict):
        result["scene"] = copy.deepcopy(scene)
    cb_ids = raw.get("brief_callback_ids")
    if isinstance(cb_ids, list):
        clean_ids = [x for x in cb_ids if isinstance(x, str) and x]
        if clean_ids:
            result["brief_callback_ids"] = clean_ids
    return result


def _coerce_rng_state(raw) -> object | None:
    """Return a restorable rng_state, or None to trigger counter-replay.

    F-76bab66d: load_game_result only catches KeyError/TypeError/ValueError
    inside _dict_to_state, which used to store rng_state verbatim. A
    well-shaped JSON save with rng_state=[1,2,3] / 'nope' then crashed
    StepEngine/GameEngine on setstate. Degrade to the same None fallback
    legacy saves already use; do not quarantine the file as corrupt.
    """
    if raw is None:
        return None
    try:
        SeededRNG(0).setstate(raw)
    except (TypeError, ValueError):
        log.warning(
            "malformed rng_state; falling back to counter-replay"
        )
        return None
    return raw


def _load_supplies(data: dict) -> SuppliesState:
    """Load supplies with backward compat — old saves have only 5 keys.

    F-cfcd07e0: overlay saved values through SuppliesState.set (floor 0)
    and drop keys not in RESOURCE_CATALOG. Dict.update onto defaults
    bypassed the only clamp, so hostile/legacy negatives (food=-5) and
    phantom stacks (gold) could load.
    """
    supplies = SuppliesState(items=dict(DEFAULT_SUPPLIES))
    if not isinstance(data, dict):
        return supplies
    for key, val in data.items():
        if key not in RESOURCE_CATALOG:
            log.warning(
                "dropping unknown supply key %r on load "
                "(not in RESOURCE_CATALOG)",
                key,
            )
            continue
        try:
            supplies.set(key, int(val))
        except (TypeError, ValueError):
            log.warning(
                "dropping non-integer supply %r=%r on load", key, val,
            )
    return supplies


def _backpack_to_dict(bp: BackpackState) -> dict:
    """Serialize BackpackState to dict.

    Secrets (wallet_secret / issuer_secret) are intentionally OMITTED here —
    they are persisted to a local, gitignored sidecar (.trail/secrets.json)
    by save_game(), never to run.json (ledger-001 / ENG-A-04).
    """
    data = {
        "enabled": bp.enabled,
        "wallet_address": bp.wallet_address,
        "issuer_address": bp.issuer_address,
        "trust_lines_ready": bp.trust_lines_ready,
        "last_settled_supplies": bp.last_settled_supplies,
        "last_settlement_day": bp.last_settlement_day,
        "settlements": [
            {
                "day": s.day,
                "location": s.location,
                "deltas": s.deltas,
                "txids": s.txids,
                "status": s.status,
                "memo": s.memo,
                "timestamp": s.timestamp,
            }
            for s in bp.settlements
        ],
        "pending_settlements": [
            {
                "day": s.day,
                "location": s.location,
                "deltas": s.deltas,
                "txids": s.txids,
                "status": s.status,
                "memo": s.memo,
                "timestamp": s.timestamp,
            }
            for s in bp.pending_settlements
        ],
        "parcels": [
            {
                "parcel_id": p.parcel_id,
                "sender": p.sender,
                "contents": p.contents,
                "txid": p.txid,
                "accepted": p.accepted,
                "day_received": p.day_received,
            }
            for p in bp.parcels
        ],
        "sent_parcels": [
            {
                "recipient": sp.recipient,
                "supply": sp.supply,
                "amount": sp.amount,
                "txid": sp.txid,
                "day_sent": sp.day_sent,
                "memo": sp.memo,
            }
            for sp in bp.sent_parcels
        ],
        "permits": [
            {
                "permit_id": p.permit_id,
                "txid": p.txid,
                "used": p.used,
                "day_earned": p.day_earned,
                "day_used": p.day_used,
            }
            for p in bp.permits
        ],
        "nudge_shown": bp.nudge_shown,
        "nudge_dismissed": bp.nudge_dismissed,
    }
    # Preserve byte-for-byte state hash on default/healthy runs (only emit when non-empty/True).
    if bp.minted_initial:
        data["minted_initial"] = dict(bp.minted_initial)
    if bp.last_settle_failed:
        data["last_settle_failed"] = True
    return data


def _load_backpack(data: dict) -> BackpackState:
    """Load BackpackState with full backward compat."""
    if not data:
        return BackpackState()
    if not isinstance(data, dict):
        raise TypeError(f"backpack must be a dict, got {type(data).__name__}")

    raw_minted = data.get("minted_initial")
    minted_initial: dict[str, int] = {}
    if isinstance(raw_minted, dict):
        for k, v in raw_minted.items():
            if isinstance(k, str):
                try:
                    minted_initial[k] = int(v)
                except (TypeError, ValueError):
                    continue

    return BackpackState(
        enabled=data.get("enabled", False),
        wallet_address=data.get("wallet_address") or "",
        wallet_secret=data.get("wallet_secret") or "",
        issuer_address=data.get("issuer_address") or "",
        issuer_secret=data.get("issuer_secret") or "",
        trust_lines_ready=data.get("trust_lines_ready", False),
        last_settled_supplies=data.get("last_settled_supplies") or {},
        last_settlement_day=data.get("last_settlement_day", 0),
        minted_initial=minted_initial,
        settlements=[
            SettlementRecord(
                day=s.get("day", 0),
                location=s.get("location") or "",
                deltas=s.get("deltas") or {},
                txids=s.get("txids") or [],
                status=s.get("status", "pending"),
                memo=s.get("memo") or "",
                timestamp=s.get("timestamp") or "",
            )
            for s in (data.get("settlements") or [])
        ],
        pending_settlements=[
            SettlementRecord(
                day=s.get("day", 0),
                location=s.get("location") or "",
                deltas=s.get("deltas") or {},
                txids=s.get("txids") or [],
                status=s.get("status", "pending"),
                memo=s.get("memo") or "",
                timestamp=s.get("timestamp") or "",
            )
            for s in (data.get("pending_settlements") or [])
        ],
        parcels=[
            ParcelRecord(
                parcel_id=p.get("parcel_id") or "",
                sender=p.get("sender") or "",
                contents=p.get("contents") or {},
                txid=p.get("txid") or "",
                accepted=p.get("accepted", False),
                day_received=p.get("day_received", 0),
            )
            for p in (data.get("parcels") or [])
        ],
        sent_parcels=[
            SentParcelRecord(
                recipient=sp.get("recipient") or "",
                supply=sp.get("supply") or "",
                amount=sp.get("amount", 0),
                txid=sp.get("txid") or "",
                day_sent=sp.get("day_sent", 0),
                memo=sp.get("memo") or "",
            )
            for sp in (data.get("sent_parcels") or [])
        ],
        permits=[
            PermitRecord(
                permit_id=p.get("permit_id") or "",
                txid=p.get("txid") or "",
                used=p.get("used", False),
                day_earned=p.get("day_earned", 0),
                day_used=p.get("day_used", 0),
            )
            for p in (data.get("permits") or [])
        ],
        nudge_shown=data.get("nudge_shown", False),
        nudge_dismissed=data.get("nudge_dismissed", False),
        last_settle_failed=bool(data.get("last_settle_failed", False)),
    )
