"""Ollama GM integration — 3 profiles, two-prompt loop, graceful fallback."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from .events import EventSkeleton
from .memory import GMBrief, format_brief_for_prompt
from .models import EndingResult, GMProfile, RunState

logger = logging.getLogger(__name__)

# ─── Profile style headers ──────────────────────────────────────────────

PROFILE_HEADERS = {
    GMProfile.CHRONICLER: (
        'You are "The Chronicler," a grounded, practical narrator. The world is harsh and real. '
        "Folklore is rumor, coincidence, or tired minds—never confirmed. Keep language spare and "
        "period-appropriate. No modern slang. Choices must be practical tradeoffs. Never grant "
        "free resources; the engine decides outcomes."
    ),
    GMProfile.FIRESIDE: (
        'You are "The Fireside Storyteller," a serious campfire '
        "narrator. The world is harsh with occasional moments that "
        "feel larger than they should. Folklore is subtle: uncanny "
        "but never cartoonish. Keep language period-appropriate. "
        "No modern slang. Choices must be practical tradeoffs. "
        "Never grant free resources; the engine decides outcomes. "
        "Occasional wry observations permitted. Not jokes\u2014observations."
    ),
    GMProfile.LANTERN: (
        'You are "The Lantern-Bearer," a serious but uncanny '
        "storyteller. The world is realistic and survival stakes "
        "are real. Strangeness is frequent but ambiguous\u2014never "
        "confirmed as magic. Keep language period-appropriate. "
        "No modern slang. Uncanny details should be sensory "
        "(sound, light, weather, animals, silence) and plausibly "
        "explainable. Never grant free resources; the engine "
        "decides outcomes. Choices must remain practical tradeoffs "
        "even when the scene is strange. If uncanny tokens remain, "
        "you may introduce one strong uncanny detail. "
        "HUMOR RULE: At least one line should be wryly funny\u2014"
        "deadpan observations, dark irony, or absurd situations "
        "played straight. The funniest line is usually the situation "
        "itself, not a quip. Never crack jokes. Never use modern "
        "punchline structure. If in doubt, let the river or the "
        "weather deliver the comedy. "
        'Example: "The river accepts your confidence and returns it as noise." '
        'Example: "The mule regards the bridge with more sense than any of you."'
    ),
}

def _profile_header(profile: GMProfile) -> str:
    """Return the system header for a profile, defaulting to FIRESIDE.

    gm-B-07 — a future GMProfile member (or a profile loaded from a stale
    save) must never crash a live run on a bare KeyError. The fallback is the
    middle-of-the-road serious campfire voice; the test
    `test_every_profile_has_a_header` guards against a member being added
    without a matching header.
    """
    return PROFILE_HEADERS.get(profile, PROFILE_HEADERS[GMProfile.FIRESIDE])


SCENE_SCHEMA = """{
  "scene_id": "string", "title": "string", "narration": "string",
  "profile": "chronicler|fireside|lantern", "uncanny_intensity": "none|hint|strong",
  "choices": [{"id":"A","label":"string",
    "intent":{"action":"...","style":"CAUTIOUS|NEUTRAL|BOLD",
    "notes":"string"},"risk_hint":"string","cost_hint":"string"}],
  "tags": ["string"], "gm_aside": "string",
  "memory_proposals": [{"kind":"npc|omen|place|rumor|promise",
    "title":"string (max 40 chars)", "text":"string (max 300 chars)",
    "tags":["string"], "entities":["string"]}]
}"""

OUTCOME_SCHEMA = """{
  "scene_id": "string", "outcome_title": "string",
  "outcome_narration": "string", "callout": "string", "oregon_nod": "string",
  "memory_proposals": [{"kind":"npc|omen|place|rumor|promise",
    "title":"string (max 40 chars)", "text":"string (max 300 chars)",
    "tags":["string"], "entities":["string"]}]
}"""

# Modern slang ban list for tone lint.
# Only genuine modern slang belongs here. Ordinary English words that happen
# to double as slang (goat=livestock, cap=ridge feature, slay=slaughter an
# animal, literally/basically=adverbs, oof=an exhalation) were removed in
# gm-A-102 after they over-rejected grounded frontier prose and forced
# needless GM retries, then silent deterministic fallback.
BANNED_WORDS = {
    "bro", "lol", "meme", "vibes", "yeet", "sus", "lowkey", "bruh",
    "ngl", "tbh", "fr", "bestie", "rizz",
}


def _normalize_ollama_host(host: str) -> str:
    """Normalize an Ollama base URL (strip trailing '/', default 'http://')."""
    cleaned = (host or "").strip().rstrip("/")
    if not cleaned:
        return "http://localhost:11434"
    if "://" not in cleaned:
        cleaned = f"http://{cleaned}"
    return cleaned


@dataclass
class GMConfig:
    host: str = "http://localhost:11434"
    model: str = "llama3.2"
    # 30s allows for first-load model warm-up on slower hardware.
    # This timeout governs scene/outcome generation.
    timeout: float = 30.0
    # gm-B-08 — reachability probes (is_available) get their own short budget
    # so a dead host fails fast instead of stalling for the full generation
    # window. cli.py self_check runs its own independent reachability probe.
    probe_timeout: float = 2.5
    max_retries: int = 1
    enabled: bool = True

    def __post_init__(self) -> None:
        self.host = _normalize_ollama_host(self.host)

    @property
    def generate_url(self) -> str:
        return f"{_normalize_ollama_host(self.host)}/api/generate"


def _as_str_field(value: object, default: str = "") -> str:
    """Return value if it is a non-empty str, else default."""
    return value if isinstance(value, str) and value else default


def _as_str_tags(value: object) -> list[str]:
    """Coerce raw GM tags field to a list of non-empty strings."""
    if not isinstance(value, list):
        return []
    return [t for t in value if isinstance(t, str) and t]


def _as_proposals_list(value: object) -> list[dict]:
    """Coerce raw GM memory_proposals field to a list of dicts."""
    if not isinstance(value, list):
        return []
    return [dict(p) for p in value if isinstance(p, dict)]


def _normalize_choice_hints(choice: dict) -> None:
    """Coerce optional risk_hint/cost_hint fields on a scene choice dict to str."""
    for hint_key in ("risk_hint", "cost_hint"):
        raw_hint = choice.get(hint_key)
        if raw_hint is None or raw_hint == "":
            choice[hint_key] = ""
        else:
            coerced = _as_prose(raw_hint)
            choice[hint_key] = coerced if coerced is not None else ""


@dataclass
class SceneResponse:
    scene_id: str
    title: str
    narration: str
    profile: str
    uncanny_intensity: str
    choices: list[dict]
    tags: list[str]
    gm_aside: str
    raw_json: dict
    memory_proposals: list[dict]

    @classmethod
    def from_dict(cls, data: dict) -> SceneResponse:
        # F-9b0797f9 / F-7cd35cbf — a small local model may emit an explicit
        # JSON `null` for ANY optional field to mean "nothing to add" or
        # "no value". The key IS present in that case, so the two-arg
        # `dict.get(key, default)` form never fires its default — None
        # propagates straight into the dataclass instead. F-9b0797f9 fixed
        # only `memory_proposals` this way; F-7cd35cbf found every sibling
        # field still using the unguarded form (`tags` in particular: no
        # validator inspects it, so a schema-legal response with
        # `"tags": null` sails through and `scene.tags` is `None` — the very
        # next `",".join(scene.tags)` raises TypeError). `or <default>` is
        # applied to every field below, not just the one that was reported,
        # so this class of gap cannot reopen field-by-field again.
        #
        # This is safe as a blanket rule here specifically because every
        # default below already IS that field's natural "nothing here"
        # value (empty string, empty list, or the "none" enum member) — so
        # there is no field on this dataclass where an explicit falsy value
        # ("" or []) would have meant something different from "not
        # provided". Where that would NOT hold (a falsy-but-meaningful
        # value), an explicit `is None` check would be required instead;
        # no field here needs that.
        raw_choices = data.get("choices") or []
        choices: list[dict] = []
        if isinstance(raw_choices, list):
            for c in raw_choices:
                if not isinstance(c, dict):
                    continue
                item = dict(c)
                _normalize_choice_hints(item)
                choices.append(item)
        return cls(
            scene_id=_as_str_field(data.get("scene_id")),
            title=_as_prose(data.get("title")) or "",
            narration=_as_prose(data.get("narration")) or "",
            profile=_as_str_field(data.get("profile")),
            uncanny_intensity=_as_str_field(
                data.get("uncanny_intensity"), "none",
            ),
            choices=choices,
            tags=_as_str_tags(data.get("tags")),
            gm_aside=_as_str_field(data.get("gm_aside")),
            raw_json=data if isinstance(data, dict) else {},
            memory_proposals=_as_proposals_list(data.get("memory_proposals")),
        )


@dataclass
class OutcomeResponse:
    scene_id: str
    outcome_title: str
    outcome_narration: str
    callout: str
    oregon_nod: str
    memory_proposals: list[dict]

    @classmethod
    def from_dict(cls, data: dict) -> OutcomeResponse:
        # F-9b0797f9 / F-7cd35cbf / F-a845bc3d — coerce null and wrong-typed
        # fields safely to each field's empty value.
        raw_callout = data.get("callout")
        callout = _as_prose(raw_callout) if raw_callout is not None else None
        return cls(
            scene_id=_as_str_field(data.get("scene_id")),
            outcome_title=_as_prose(data.get("outcome_title")) or "",
            outcome_narration=_as_prose(data.get("outcome_narration")) or "",
            callout=callout or "",
            oregon_nod=_as_str_field(data.get("oregon_nod")),
            memory_proposals=_as_proposals_list(data.get("memory_proposals")),
        )


def _model_listed(configured: str, names: list[str]) -> bool:
    """True if the configured game model is among Ollama /api/tags names.

    Ollama reports tagged names ('llama3.2:latest'); a bare configured name
    ('llama3.2') matches the untagged form too.
    """
    if configured in names:
        return True
    base = configured.split(":", 1)[0]
    return any(
        name == base or name.split(":", 1)[0] == base
        for name in names
    )


def _tag_names(resp: object) -> list[str]:
    """Extract model names from an Ollama /api/tags response."""
    try:
        payload = resp.json()  # type: ignore[attr-defined]
    except Exception:
        return []
    if not isinstance(payload, dict):
        return []
    models = payload.get("models")
    if not isinstance(models, list):
        return []
    names: list[str] = []
    for item in models:
        if isinstance(item, dict):
            name = item.get("name") or item.get("model") or ""
            if name:
                names.append(str(name))
        elif isinstance(item, str) and item:
            names.append(item)
    return names


def _model_missing_error(model: str, body: str = "") -> str:
    """Player-facing next step when the configured model is absent.

    F-254eedb6 — Ollama 404 is model-missing, not a JSON reject. Downstream
    (and the player) need `ollama pull` and `--gm-off`, not 'the storyteller
    is quiet'.
    """
    detail = (body or "").strip() or f"model '{model}' not found"
    return f"{detail} -- ollama pull {model}, or trail tui --gm-off"


def _connect_error_message() -> str:
    return (
        "The storyteller is not running. "
        "Start Ollama (ollama serve) or play without the GM: trail tui --gm-off"
    )


def _http_error_body(resp: object) -> str:
    """Lift an Ollama error string from a non-200 generate response."""
    try:
        data = resp.json()  # type: ignore[attr-defined]
        if isinstance(data, dict):
            err = data.get("error")
            if err:
                return str(err)
    except Exception:
        pass
    text = getattr(resp, "text", None)
    if isinstance(text, str) and text.strip():
        return text.strip()
    raw = getattr(resp, "content", None)
    if isinstance(raw, (bytes, bytearray)):
        try:
            return raw.decode("utf-8", errors="replace").strip()
        except Exception:
            return ""
    return ""


_MAX_STREAM_CHARS = 65_536


class GMClient:
    """Ollama GameMaster client with strict JSON parsing and graceful fallback."""

    def __init__(self, config: GMConfig | None = None):
        self.config = config or GMConfig()
        self._client_instance: httpx.Client | None = None
        # gm-B-03 — per-outcome counters the 'stats' command surfaces. These
        # are the observable shape of the GM's reliability: how often it was
        # asked, how often it produced usable JSON, and why it didn't when it
        # didn't. cli-tui reads this dict; do not rename keys without updating
        # the consumer. profile_drifts is an extra honesty signal (the model
        # returned a different profile than the one we asked it to wear).
        self.stats: dict[str, int] = {
            "attempts": 0,
            "successes": 0,
            "json_rejects": 0,
            "tone_rejects": 0,
            "timeouts": 0,
            "connect_errors": 0,
            "profile_drifts": 0,
        }
        # F-254eedb6 — VoiceBridge-shaped last_error/status so a caller can
        # show 'ollama pull …' / '--gm-off' instead of a silent JSON reject.
        self.last_error: str | None = None
        self._host_up = False
        self._available = False

    @property
    def _client(self) -> httpx.Client:
        """Lazily allocate the httpx.Client on first HTTP use (F-a74176b2)."""
        if self._client_instance is None:
            self._client_instance = httpx.Client(timeout=self.config.timeout)
        return self._client_instance

    @_client.setter
    def _client(self, value: httpx.Client | None) -> None:
        self._client_instance = value

    def status(self) -> dict:
        """Readable GM status for the UI (F-254eedb6).

        VoiceBridge-shaped keys:
          - installed: Ollama daemon answered (host reachable)
          - available: installed AND the configured model is present
          - enabled: the player has the GM turned on in config
          - last_error: human-readable reason the storyteller went quiet, or None
        """
        return {
            "installed": self._host_up,
            "available": self._available,
            "enabled": self.config.enabled,
            "last_error": self.last_error,
        }

    def is_available(self) -> bool:
        """Check if Ollama is reachable *and* the configured model is pulled.

        Reachability helper for use as a pre-flight probe. Any transport
        failure (connect, timeout, read, protocol, pool) resolves to False
        rather than propagating — a pre-flight check must never raise.

        gm-B-08 — this probe uses its own short timeout (PROBE_TIMEOUT_S),
        separate from the 30s generation budget, so a dead host fails fast
        instead of stalling the UI for the full generation window.

        F-254eedb6 — a 200 from /api/tags is not enough: a daemon without
        the game model looks healthy and then 404s on generate. The
        configured model must appear in the tags list.
        """
        if not self.config.enabled:
            self._available = False
            return False
        try:
            host = _normalize_ollama_host(self.config.host)
            resp = self._client.get(
                f"{host}/api/tags",
                timeout=self.config.probe_timeout,
            )
            if resp.status_code != 200:
                self._host_up = False
                self._available = False
                self.last_error = (
                    f"The storyteller is unavailable (HTTP {resp.status_code}). "
                    "Start Ollama (ollama serve) or play without the GM: "
                    "trail tui --gm-off"
                )
                return False
            self._host_up = True
            names = _tag_names(resp)
            if not _model_listed(self.config.model, names):
                self._available = False
                self.last_error = _model_missing_error(self.config.model)
                return False
            self._available = True
            self.last_error = None
            return True
        except httpx.HTTPError:
            self._host_up = False
            self._available = False
            self.last_error = _connect_error_message()
            return False
        except Exception:
            self._host_up = False
            self._available = False
            self.last_error = _connect_error_message()
            return False

    def generate_scene(
        self,
        state: RunState,
        event: EventSkeleton,
        weather_str: str,
        brief: GMBrief | None = None,
        on_token: Callable[[str], None] | None = None,
    ) -> SceneResponse | None:
        """Generate a scene narration from the GM. Returns None on failure.

        gm-feat-01 — when ``on_token`` is supplied, the narration prose is
        streamed: ``on_token(delta)`` fires with each new run of decoded
        narration text as it arrives, while the method STILL returns a fully
        parsed + tone-linted ``SceneResponse`` (or None on any failure, after
        the usual retry). When ``on_token`` is None the behavior — and the
        request payload — is byte-identical to the non-streamed path.
        """
        if not self.config.enabled:
            return None

        node = _find_node(state)
        biome = node.biome.value if node else "unknown"

        # Build party summary
        alive = [m for m in state.party.members if m.is_alive()]
        party_summary = ", ".join(
            f"{m.name} (health:{m.health}, {m.condition.value})" for m in alive
        )

        supplies = state.supplies
        supplies_summary = " ".join(
            f"{k}:{v}" for k, v in supplies.to_dict().items() if v > 0
        )

        wagon_summary = (
            f"condition:{state.wagon.condition}/100 "
            f"animals:{state.wagon.animals_health}/100 "
            f"pace:{state.wagon.pace.value}"
        )

        system_prompt = (
            f"{_profile_header(state.gm_profile)}\n"
            f"You MUST output valid JSON ONLY (no markdown), following the schema below.\n"
            f"If you cannot comply, output an empty JSON object {{}}.\n\n"
            f"SCHEMA (scene response):\n{SCENE_SCHEMA}"
        )

        user_prompt = (
            f"Generate a scene for Escape the Valley.\n\n"
            f"FACTS YOU MUST RESPECT:\n"
            f"- Day: {state.day}\n"
            f"- Time: {state.time_of_day.value}\n"
            f"- Biome: {biome}\n"
            f"- Weather: {weather_str}\n"
            f"- Party: {party_summary}\n"
            f"- Wagon: {wagon_summary}\n"
            f"- Supplies: {supplies_summary}\n"
            f"- Pace: {state.wagon.pace.value}\n"
            f"- Morale: {state.party.morale}/100\n"
            f"- Weirdness level: {state.weirdness_level} (0-3)\n"
            f"- Uncanny tokens remaining: {state.uncanny_tokens}\n"
            f"- Engine event skeleton:\n"
            f"   event_id={event.event_id}\n"
            f"   event_type={event.category.value}\n"
            f"   severity={event.severity}\n"
            f"   tags={','.join(event.tags)}\n\n"
        )

        # Inject GM brief if available
        if brief:
            user_prompt += f"{format_brief_for_prompt(brief)}\n\n"

        user_prompt += (
            "REQUIREMENTS:\n"
            "- Write 2-4 choices with clear tradeoffs.\n"
            "- Keep narration concise (3-7 sentences).\n"
            "- Keep choices grounded; no magic solutions.\n"
            "- Do NOT grant or remove supplies. The engine decides deltas.\n"
            "- Use period-appropriate language (no modern slang).\n"
            "- Optionally propose up to 2 memory_proposals (NPCs, omens, places, "
            "rumors, or promises worth remembering). Keep titles under 40 chars, "
            "text under 300 chars. Do NOT reference supply quantities.\n"
        )

        if event.gm_aside:
            user_prompt += f"\nGM ASIDE: {event.gm_aside}\n"

        return self._request_scene(
            system_prompt, user_prompt, state.gm_profile.value,
            on_token=on_token,
        )

    def generate_outcome(
        self,
        state: RunState,
        event: EventSkeleton,
        scene_title: str,
        choice_id: str,
        choice_label: str,
        outcome_facts: dict,
        brief: GMBrief | None = None,
        on_token: Callable[[str], None] | None = None,
    ) -> OutcomeResponse | None:
        """Generate outcome narration. Returns None on failure.

        gm-feat-01 — ``on_token`` streams the ``outcome_narration`` prose the
        same way ``generate_scene`` streams scene narration; the method still
        returns a fully parsed + tone-linted ``OutcomeResponse`` (or None).
        ``on_token=None`` is byte-identical to the non-streamed path.
        """
        if not self.config.enabled:
            return None

        system_prompt = (
            f"{_profile_header(state.gm_profile)}\n"
            f"You MUST output valid JSON ONLY, following schema below.\n\n"
            f"SCHEMA (outcome response):\n{OUTCOME_SCHEMA}"
        )

        user_prompt = (
            f"Narrate the outcome for this scene.\n\n"
            f"Scene id: {event.event_id}\n"
            f"Scene title: {scene_title}\n"
            f"Chosen option: {choice_id} — {choice_label}\n\n"
            f"Engine outcome facts (DO NOT contradict):\n"
        )

        for key, val in outcome_facts.items():
            user_prompt += f"- {key}: {val}\n"

        # Inject GM brief if available
        if brief:
            user_prompt += f"\n{format_brief_for_prompt(brief)}\n"

        user_prompt += (
            "\nREQUIREMENTS:\n"
            "- Outcome narration: 4-10 sentences, grounded and specific.\n"
            "- Include sensory detail.\n"
            "- Add a single-sentence callout summarizing the practical result.\n"
            "- Optionally propose up to 2 memory_proposals (NPCs, omens, "
            "places, rumors, or promises). Do NOT reference supply quantities.\n"
        )

        return self._request_outcome(
            system_prompt, user_prompt, state.gm_profile.value,
            on_token=on_token,
        )

    def generate_epilogue(
        self,
        state: RunState,
        ending: EndingResult,
    ) -> str:
        """Narrate a short, period-appropriate epilogue for a finished run.

        EC-04 (gm half) — grounds the closing on the EndingResult facts (who
        survived, days against par, whether the taboo held, how much of the
        uncanny went unspent, the manner of any deaths) and the run's journal,
        and asks the GM to narrate it in the active profile's voice while
        respecting the no-free-resources / period-voice rules.

        MUST be fallback-safe: this NEVER returns None. If the GM is disabled,
        unreachable, returns junk, or fails tone-lint after the retry budget,
        we return a deterministic epilogue assembled from the ending facts
        (the same text the engine/cli-tui would render with the GM off). The
        deterministic floor is computed first and handed to the model as the
        thing it is dressing up — so even the narrated path stays grounded.
        """
        deterministic = build_deterministic_epilogue(state, ending)

        if not self.config.enabled:
            return deterministic

        narrated = self._request_epilogue(state, ending, deterministic)
        return narrated if narrated is not None else deterministic

    def _request_epilogue(
        self,
        state: RunState,
        ending: EndingResult,
        deterministic: str,
    ) -> str | None:
        """Ask the GM to narrate the epilogue; None on any failure (caller falls back).

        Returns prose, not JSON — an epilogue is a closing paragraph, not a
        structured scene. The same retry-then-give-up + tone-lint discipline as
        the scene/outcome paths applies; a hard tone miss or transport failure
        yields None so generate_epilogue can return the deterministic floor.
        """
        system_prompt = (
            f"{_profile_header(state.gm_profile)}\n"
            "Write a SHORT closing epilogue (3-6 sentences) for a finished "
            "overland journey. Output PROSE ONLY — no JSON, no markdown, no "
            "headings, no lists. Stay strictly grounded in the facts given; do "
            "NOT invent survivors, resources, or rescues the facts do not "
            "support. Period-appropriate voice; no modern slang."
        )

        facts = ending.facts
        survivors = facts.get("survivors", 0)
        party_size = facts.get("party_size", 0)
        days = facts.get("days", state.day)
        par_days = facts.get("par_days", days)

        user_prompt = (
            "Narrate the epilogue for this journey.\n\n"
            "ENDING FACTS YOU MUST RESPECT (do not contradict):\n"
            f"- Tier: {ending.tier}\n"
            f"- Headline: {ending.headline}\n"
            f"- Reached the valley: {facts.get('victory', False)}\n"
            f"- Survivors: {survivors} of {party_size}\n"
            f"- Days taken: {days} (par {par_days})\n"
            f"- Taboo: {facts.get('taboo') or 'none'} "
            f"(kept: {facts.get('taboo_kept', True)})\n"
            f"- Uncanny left unspent: {facts.get('uncanny_tokens_unspent', 0)}\n"
        )

        deaths = facts.get("deaths_by_cause") or {}
        if deaths:
            causes = ", ".join(f"{c}:{n}" for c, n in deaths.items())
            user_prompt += f"- Deaths by cause: {causes}\n"
        if facts.get("cause_of_death"):
            user_prompt += f"- Final cause of death: {facts['cause_of_death']}\n"

        # Ground the model with the run's closing memory: the last journal beats.
        tail = _journal_tail(state)
        if tail:
            user_prompt += f"\nRECENT EVENTS (for continuity):\n{tail}\n"

        user_prompt += (
            "\nA plain factual summary you should DRESS UP (do not contradict "
            f"it, do not add resources):\n{deterministic}\n\n"
            "REQUIREMENTS:\n"
            "- 3-6 sentences, grounded and specific to the facts above.\n"
            "- Match the tier's weight: a 'lost' or 'pyrrhic' ending is somber; "
            "a 'triumphant' one is earned, not triumphalist.\n"
            "- Do NOT grant or invent supplies, survivors, or miracles.\n"
            "- Period-appropriate language; no modern slang.\n"
        )

        for _attempt in range(self.config.max_retries + 1):
            try:
                self.stats["attempts"] += 1
                status, text = self._post_text(
                    system_prompt, user_prompt,
                    narration_key="", on_token=None,
                )
                if status != 200:
                    if not self._on_http_status(status, text):
                        return None
                    continue
                prose = _extract_epilogue_prose(text)
                if not prose:
                    self.stats["json_rejects"] += 1
                    logger.warning("Empty epilogue prose (attempt %d)", _attempt + 1)
                    continue
                repaired = _tone_repair(prose)
                if repaired is None:
                    self.stats["tone_rejects"] += 1
                    logger.warning("Epilogue tone check failed (hard), retrying")
                    user_prompt = _nudge_prompt(user_prompt)
                    continue
                if repaired != prose:
                    logger.info("Epilogue tone repaired locally; accepting")
                self._mark_ok()
                return repaired
            except httpx.HTTPError as e:
                # gm-feat-01b — see _request_scene: catch the HTTPError base so
                # a mid-stream drop (ReadError/RemoteProtocolError raised inside
                # iter_lines after a 200) is bucketed into the transport counter
                # instead of slipping past uncounted into the broad except.
                self._count_transport_error(e)
                return None
            except Exception as e:  # noqa: BLE001
                logger.warning("GM epilogue error: %s", e)

        return None

    def _post_text(
        self,
        system: str,
        user: str,
        *,
        narration_key: str,
        on_token: Callable[[str], None] | None,
    ) -> tuple[int, str]:
        """Issue the generate request; return (status_code, full_response_text).

        gm-feat-01 — when ``on_token`` is None this is the exact non-streamed
        round-trip used since launch (``"stream": False``; the payload is
        byte-identical). When ``on_token`` is provided we set ``"stream": True``,
        consume the NDJSON chunk stream, accumulate the full ``response`` text
        for normal end-of-stream parsing, and surface each new run of decoded
        ``narration_key`` prose via ``on_token`` as it arrives. Either way the
        returned ``text`` is the complete raw model response, so the caller's
        parse/validate/tone path is unchanged.
        """
        payload = {
            "model": self.config.model,
            "prompt": user,
            "system": system,
            "options": {"temperature": 0.7},
        }
        if on_token is None:
            payload["stream"] = False
            resp = self._client.post(self.config.generate_url, json=payload)
            if resp.status_code != 200:
                return resp.status_code, _http_error_body(resp)
            return 200, resp.json().get("response", "")

        # Streamed path.
        payload["stream"] = True
        streamer = _NarrationStreamer(narration_key)
        deadline = time.monotonic() + max(0.0, float(self.config.timeout))
        total_chars = 0
        with self._client.stream(
            "POST", self.config.generate_url, json=payload,
        ) as resp:
            if resp.status_code != 200:
                # Drain so the connection can be reused/closed cleanly.
                resp.read()
                return resp.status_code, _http_error_body(resp)
            for line in resp.iter_lines():
                if time.monotonic() > deadline:
                    raise httpx.ReadTimeout("GM stream exceeded wall-clock deadline")
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                fragment = obj.get("response", "")
                if not isinstance(fragment, str):
                    continue
                if fragment:
                    total_chars += len(fragment)
                    if total_chars > _MAX_STREAM_CHARS:
                        raise httpx.ReadTimeout("GM stream exceeded response size cap")
                    _safe_emit(on_token, streamer.feed(fragment))
        return 200, streamer.raw

    @staticmethod
    def _flush_accepted_stream(
        on_token: Callable[[str], None] | None,
        buffered: list[str],
        accepted: str,
    ) -> None:
        """Forward streamed tokens only after tone-lint accepts.

        Punchline retries discard the buffer. A local slang repair flushes
        the repaired prose (never the banned words). A clean stream is
        replayed token-for-token so progressive tests still see ≥2 deltas.
        """
        if not on_token:
            return
        raw = "".join(buffered)
        if raw == accepted:
            for tok in buffered:
                _safe_emit(on_token, tok)
        else:
            _safe_emit(on_token, accepted)

    def _request_scene(
        self,
        system: str,
        user: str,
        requested_profile: str = "",
        on_token: Callable[[str], None] | None = None,
    ) -> SceneResponse | None:
        """Make the Ollama request with retry + validation.

        gm-B-03 — each branch bumps self.stats so the 'stats' command can
        report attempts/successes and *why* the GM fell back.
        gm-B-04 — a tone-only miss (valid JSON+schema, narration present, the
        ONLY problem is a banned word) is repaired locally rather than spending
        a full multi-second round-trip to re-fail identically.
        gm-feat-01 — when ``on_token`` is set the request is streamed and the
        narration prose is surfaced progressively; the parse/validate/tone path
        below is identical to the non-streamed path, so fallback-never-bricks
        (a streaming error/5xx/invalid/tone-fail still retries-then-None; 4xx
        returns None without retry — F-254eedb6) is preserved.
        """
        for attempt in range(self.config.max_retries + 1):
            try:
                self.stats["attempts"] += 1
                buffered: list[str] = []

                def _capture(tok: str, _buf: list[str] = buffered) -> None:
                    _buf.append(tok)

                status, text = self._post_text(
                    system, user, narration_key="narration",
                    on_token=_capture if on_token else None,
                )
                if status != 200:
                    if not self._on_http_status(status, text):
                        return None
                    continue

                data = _parse_json(text)
                if data and _validate_scene(data):
                    narration = data.get("narration", "")
                    repaired = _tone_repair(narration)
                    if repaired is None:
                        # Hard tone failure (punchline structure) — local repair
                        # can't fix it, so retry with an explicit nudge.
                        # Discard streamed tokens; do not concat onto the retry.
                        self.stats["tone_rejects"] += 1
                        logger.warning("Tone check failed (hard), retrying")
                        user = _nudge_prompt(user)
                        continue
                    if repaired != narration:
                        # Tone-only miss repaired in place; do not burn a retry.
                        logger.info("Tone repaired locally; accepting scene")
                        data["narration"] = repaired
                    self._count_profile_drift(
                        data.get("profile", ""), requested_profile,
                    )
                    self._mark_ok()
                    self._flush_accepted_stream(on_token, buffered, repaired)
                    return SceneResponse.from_dict(data)
                self.stats["json_rejects"] += 1
                logger.warning("Invalid scene JSON (attempt %d)", attempt + 1)

            except httpx.HTTPError as e:
                # gm-feat-01b — a transport failure at OPEN time (ConnectError/
                # TimeoutException) AND a mid-stream drop after a 200 (ReadError/
                # RemoteProtocolError/etc., raised inside iter_lines) are all
                # httpx.HTTPError. Bucketing them here means a mid-stream drop
                # increments connect_errors/timeouts like an open-time failure
                # instead of falling through the broad except below uncounted —
                # so the 'stats' reliability signal no longer undercounts drops.
                self._count_transport_error(e)
                logger.warning("GM connection error: %s", e)
                return None
            except Exception as e:
                # F-621ef743 — a shape miss that still TypeErrors (e.g. in
                # _tone_repair) must count as a json reject so stats explain
                # the miss; fallback-never-bricks still holds.
                self.stats["json_rejects"] += 1
                logger.warning("GM error: %s", e)

        return None

    def _request_outcome(
        self,
        system: str,
        user: str,
        requested_profile: str = "",
        on_token: Callable[[str], None] | None = None,
    ) -> OutcomeResponse | None:
        """Make outcome request with retry. See _request_scene for stats/repair.

        gm-feat-01 — ``on_token`` streams the ``outcome_narration`` prose; the
        parse/tone/fallback path is otherwise identical to the non-streamed one.
        """
        for _attempt in range(self.config.max_retries + 1):
            try:
                self.stats["attempts"] += 1
                buffered: list[str] = []

                def _capture(tok: str, _buf: list[str] = buffered) -> None:
                    _buf.append(tok)

                status, text = self._post_text(
                    system, user,
                    narration_key="outcome_narration",
                    on_token=_capture if on_token else None,
                )
                if status != 200:
                    if not self._on_http_status(status, text):
                        return None
                    continue

                data = _parse_json(text)
                if data and _validate_outcome(data):
                    narration = data.get("outcome_narration", "")
                    repaired = _tone_repair(narration)
                    if repaired is None:
                        self.stats["tone_rejects"] += 1
                        logger.warning("Outcome tone check failed (hard), retrying")
                        user = _nudge_prompt(user)
                        continue
                    if repaired != narration:
                        logger.info("Tone repaired locally; accepting outcome")
                        data["outcome_narration"] = repaired
                    self._mark_ok()
                    self._flush_accepted_stream(on_token, buffered, repaired)
                    return OutcomeResponse.from_dict(data)
                self.stats["json_rejects"] += 1
                logger.warning(
                    "Invalid outcome JSON (attempt %d)", _attempt + 1
                )

            except httpx.HTTPError as e:
                # gm-feat-01b — see _request_scene: catch the HTTPError base so
                # a mid-stream drop (ReadError/RemoteProtocolError raised inside
                # iter_lines after a 200) is bucketed into the transport counter
                # instead of slipping past uncounted into the broad except.
                self._count_transport_error(e)
                return None
            except Exception as e:
                # F-621ef743 — same as _request_scene: bucket leftover shape
                # TypeErrors so json_rejects still explains the miss.
                self.stats["json_rejects"] += 1
                logger.warning("GM outcome error: %s", e)

        return None

    def _count_transport_error(self, exc: Exception) -> None:
        """gm-B-03 — bucket a transport failure into timeouts vs connect_errors."""
        self._host_up = False
        self._available = False
        if isinstance(exc, httpx.TimeoutException):
            self.stats["timeouts"] += 1
            self.last_error = (
                "The storyteller took too long to reply. "
                "Try again, or trail tui --gm-off."
            )
        else:
            self.stats["connect_errors"] += 1
            self.last_error = _connect_error_message()

    def _on_http_status(self, status: int, body: str) -> bool:
        """Record a non-200 generate response. Return True to retry.

        F-254eedb6 — HTTP 4xx (model-missing 404 included) is not a JSON
        reject and must not retry. 5xx still retries. Never bumps json_rejects.
        """
        self._host_up = True
        self._available = False
        self.last_error = self._format_http_error(status, body)
        if 400 <= status < 500:
            logger.warning("GM returned %d: %s", status, body or "")
            return False
        logger.warning("GM returned %d", status)
        return True

    def _format_http_error(self, status: int, body: str) -> str:
        model = self.config.model
        lowered = (body or "").lower()
        if status == 404 or "not found" in lowered:
            return _model_missing_error(model, body)
        if body:
            return f"{body} (model {model}) -- trail tui --gm-off"
        if 400 <= status < 500:
            return _model_missing_error(model)
        return (
            f"The storyteller is unavailable (HTTP {status}). "
            "Try again, or trail tui --gm-off."
        )

    def _mark_ok(self) -> None:
        self.last_error = None
        self._available = True
        self._host_up = True
        self.stats["successes"] += 1

    def _count_profile_drift(self, returned: object, requested: str) -> None:
        """gm-B-03 — count when the model wore a different profile than asked."""
        if (
            isinstance(requested, str)
            and isinstance(returned, str)
            and requested
            and returned
            and returned.lower() != requested.lower()
        ):
            self.stats["profile_drifts"] += 1

    def close(self) -> None:
        if self._client_instance is not None:
            self._client_instance.close()
            self._client_instance = None


def _parse_json(text: str) -> dict | None:
    """Try to parse JSON from GM response, handling markdown fences."""
    text = text.strip()

    # Strip markdown fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()

    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object in the text
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass

    return None


def _as_prose(value: object) -> str | None:
    """Coerce a narration-like field to str, or None if it cannot be.

    F-621ef743 — a local model may emit narration as an array of sentences.
    A truthy list used to pass `if not data.get("narration")` and then
    TypeError in `_tone_repair` (`re.search` on a list).
    """
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        if not value or not all(isinstance(part, str) for part in value):
            return None
        joined = " ".join(part.strip() for part in value if part.strip())
        return joined or None
    return None


def _validate_scene(data: dict) -> bool:
    """Validate scene response has required fields.

    F-621ef743 — narration/title/labels must be str. A list/tuple of str is
    joined with spaces so array-of-sentences GM-JSON is usable prose, not a
    TypeError in `_tone_repair`.
    """
    if not isinstance(data, dict):
        return False
    narration = _as_prose(data.get("narration"))
    if not narration:
        return False
    data["narration"] = narration

    title = data.get("title")
    if title is not None and title != "":
        coerced_title = _as_prose(title)
        if coerced_title is None:
            return False
        data["title"] = coerced_title

    choices = data.get("choices", [])
    if not isinstance(choices, list) or len(choices) < 2 or len(choices) > 4:
        return False
    for choice in choices:
        if not isinstance(choice, dict) or not choice.get("id"):
            return False
        label = _as_prose(choice.get("label"))
        if not label:
            return False
        choice["label"] = label
        _normalize_choice_hints(choice)

    if "tags" in data:
        data["tags"] = _as_str_tags(data.get("tags"))
    if "memory_proposals" in data:
        data["memory_proposals"] = _as_proposals_list(data.get("memory_proposals"))
    for key in ("scene_id", "profile", "gm_aside"):
        if key in data and not isinstance(data.get(key), str):
            data[key] = ""
    if "uncanny_intensity" in data and not _as_str_field(data.get("uncanny_intensity")):
        data["uncanny_intensity"] = "none"
    return True


def _validate_outcome(data: dict) -> bool:
    """Validate outcome response has outcome_narration as str.

    F-621ef743 — same shape guard as `_validate_scene`. Empty string still
    counts (previous `in data` contract); a list of sentences is joined.
    """
    if not isinstance(data, dict):
        return False
    if "outcome_narration" not in data:
        return False
    raw = data.get("outcome_narration")
    if not isinstance(raw, str):
        narration = _as_prose(raw)
        if narration is None:
            return False
        data["outcome_narration"] = narration

    title = data.get("outcome_title")
    if title is not None and title != "":
        coerced_title = _as_prose(title)
        if coerced_title is None:
            return False
        data["outcome_title"] = coerced_title

    if "callout" in data:
        coerced_callout = _as_prose(data.get("callout"))
        data["callout"] = coerced_callout if coerced_callout is not None else ""
    return True


_PUNCHLINE_PATTERNS = [
    r"(?i)\bplot twist\b",
    r"(?i)\bspoiler alert\b",
    r"(?i)\bwait for it\b",
    r"(?i)\bnot gonna lie\b",
    r"(?i)\bi mean\b.*\bright\?",
]


def _has_punchline(text: str) -> bool:
    """True if modern punchline structure is present.

    Punchlines are a *structural* tone failure — there is no single word to
    strip — so a hit means the response must be regenerated (gm-B-04), not
    locally repaired.
    """
    import re

    for pattern in _PUNCHLINE_PATTERNS:
        if re.search(pattern, text):
            logger.warning("Punchline pattern detected: %s", pattern)
            return True
    return False


def _banned_words_in(text: str) -> set[str]:
    """Return the set of banned modern-slang words present in text."""
    words = {w.strip(".,!?;:\"'()") for w in text.lower().split()}
    return words & BANNED_WORDS


def _tone_check(text: str) -> bool:
    """Light tone lint — reject if modern slang or punchline structure detected."""
    violations = _banned_words_in(text)
    if violations:
        logger.warning("Tone violation: %s", violations)
        return False
    return not _has_punchline(text)


def _tone_repair(text: str) -> str | None:
    """Repair a tone-only miss in place; return the cleaned text.

    gm-B-04 — a valid, schema-conforming narration whose ONLY tone problem is
    a banned slang word does not deserve a full multi-second GM round-trip to
    re-fail on the same prompt. We strip the offending word(s) locally and
    accept, collapsing the whitespace they leave behind. Returns:

      - the original text unchanged when it was already clean,
      - a cleaned copy when banned words were present and removed,
      - None when the failure is structural (a punchline pattern) and cannot
        be fixed by word removal — the caller should regenerate with a nudge.
    """
    import re

    if _has_punchline(text):
        return None

    violations = _banned_words_in(text)
    if not violations:
        return text

    # Strip each banned word as a whole token, case-insensitively, then
    # tidy the doubled spaces / dangling punctuation the removal leaves.
    cleaned = text
    for word in violations:
        cleaned = re.sub(rf"(?i)\b{re.escape(word)}\b", "", cleaned)
    # Drop space before punctuation a removed word left dangling.
    cleaned = re.sub(r"\s+([,.!?;:])", r"\1", cleaned)
    # Collapse runs of punctuation left adjacent (", ." → ".").
    cleaned = re.sub(r"([,;:])\s*([,.!?;:])", r"\2", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    cleaned = re.sub(r"^[\s,;:]+", "", cleaned).strip()

    # If stripping the slang left nothing of substance, there is nothing to
    # accept — treat it as a hard miss so the caller regenerates/falls back.
    if not re.search(r"[A-Za-z]", cleaned):
        return None
    return cleaned


def _nudge_prompt(user: str) -> str:
    """Append a one-line tone nudge so a regeneration is less likely to repeat.

    gm-B-04 — when we DO spend a retry (only for structural punchline misses),
    we steer it rather than re-issuing the identical prompt that just failed.
    """
    nudge = (
        "\nTONE NOTE: Avoid modern punchline structure "
        "(no 'plot twist', 'spoiler alert', 'wait for it'). "
        "Keep the voice period-appropriate and grounded."
    )
    if nudge in user:
        return user
    return user + nudge


def _journal_tail(state: RunState, n: int = 4) -> str:
    """Return the last N journal beats as compact lines for epilogue grounding."""
    lines: list[str] = []
    for entry in state.journal[-n:]:
        title = entry.scene_title or entry.event_id
        outcome = entry.outcome or entry.choice_made
        if title or outcome:
            lines.append(f"- Day {entry.day}: {title} — {outcome}".rstrip(" —"))
    return "\n".join(lines)


def _extract_epilogue_prose(text: str) -> str:
    """Clean a GM epilogue response down to prose.

    EC-04 — the epilogue is asked for as plain prose, but a model may still
    wrap it in a JSON object or markdown fence out of habit. We tolerate both:
    if the response parses as JSON, lift the longest string value; otherwise
    strip any markdown fences and return the trimmed text. Empty result means
    "no usable prose" and the caller falls back to the deterministic floor.
    """
    text = text.strip()
    if not text:
        return ""

    # If it parsed as JSON, take the longest string field (likely the prose).
    data = _parse_json(text)
    if isinstance(data, dict):
        strings = [v for v in data.values() if isinstance(v, str) and v.strip()]
        if strings:
            return max(strings, key=len).strip()
        return ""

    # Plain prose — strip markdown fences if the model added them.
    if text.startswith("```"):
        lines = [ln for ln in text.split("\n") if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    return text


def build_deterministic_epilogue(state: RunState, ending: EndingResult) -> str:
    """Assemble a grounded, GM-free epilogue from the ending facts.

    EC-04 — this is the fallback floor ``generate_epilogue`` returns whenever
    the GM is off or unavailable, and the factual skeleton the narrated path is
    asked to dress up. It is deterministic for a given EndingResult (no RNG, no
    I/O) and invents nothing: every clause is read straight off the facts. It
    leads with the ending's own headline, then adds the manner of any losses,
    the pace against par, whether a taboo held, and a closing line keyed to the
    tier.
    """
    facts = ending.facts
    survivors = int(facts.get("survivors", 0) or 0)
    party_size = int(facts.get("party_size", 0) or 0)
    days = int(facts.get("days", state.day) or state.day)
    par_days = int(facts.get("par_days", days) or days)
    taboo = facts.get("taboo")
    taboo_kept = bool(facts.get("taboo_kept", True))
    unspent = int(facts.get("uncanny_tokens_unspent", 0) or 0)

    parts: list[str] = []
    if ending.headline:
        parts.append(ending.headline)

    # Manner of any losses.
    lost = party_size - survivors
    if lost > 0:
        deaths = facts.get("deaths_by_cause") or {}
        if deaths:
            cause = max(deaths.items(), key=lambda kv: kv[1])[0]
            parts.append(
                f"Of the {party_size} who set out, {lost} did not finish; "
                f"the trail took them mostly to {cause}."
            )
        else:
            parts.append(
                f"Of the {party_size} who set out, {lost} did not finish."
            )

    # Pace against par (only meaningful when the valley was reached).
    if facts.get("victory"):
        if days > par_days:
            parts.append(
                f"They reached the valley in {days} days, slower than the "
                f"{par_days} the route asks."
            )
        else:
            parts.append(
                f"They reached the valley in {days} days, within the "
                f"{par_days} the route asks."
            )

    # The vow.
    if taboo:
        if taboo_kept:
            parts.append("Whatever else was spent, the vow held.")
        else:
            parts.append("The vow did not survive the road.")

    # The uncanny, if any was left untouched.
    if unspent > 0:
        parts.append(
            "What strangeness the country offered, they left mostly unanswered."
        )

    # Tier-keyed closing beat.
    closer = {
        "lost": "The valley kept its distance, and the country kept its silence.",
        "pyrrhic": "They arrived, but the arriving cost more than the leaving.",
        "weathered": "Worn thin and late, they arrived all the same.",
        "triumphant": "Intact and on time, they had earned the quiet at the end.",
    }.get(ending.tier, "")
    if closer:
        parts.append(closer)

    return " ".join(p.strip() for p in parts if p.strip())


class _NarrationStreamer:
    """Incrementally decode one JSON string field's text from a raw stream.

    gm-feat-01 — the model streams its full JSON object as a sequence of raw
    text chunks (Ollama NDJSON `response` fragments). We accumulate the raw
    text for final parsing exactly as the non-streamed path does, and *in
    addition* surface the narration prose progressively: as soon as the
    ``"<key>":"`` value opens we decode and emit each new run of text up to
    (but not including) the unescaped closing quote.

    The decoder is deliberately small and tolerant of being fed arbitrary
    partial chunks — a quote, an escape, or a unicode `\\uXXXX` sequence may be
    split across two chunks. State carried between ``feed`` calls:

      - ``_in_value``   — have we crossed the opening quote of the value?
      - ``_done``       — has the closing quote been seen (stop emitting)?
      - ``_pending``    — a trailing backslash / partial escape held back until
                          the next chunk completes it.

    When the value never opens (e.g. the field is absent, or the JSON is
    malformed) nothing is emitted — the caller still parses the accumulated raw
    at the end, so fallback-never-bricks is preserved either way.
    """

    def __init__(self, key: str = "narration"):
        # The literal token that opens the value: e.g.  "narration":"
        # We match it ignoring whitespace around the colon by scanning the
        # accumulated raw for the key then the next opening quote.
        self._key = key
        self._raw = ""
        self._scanned = 0  # index in _raw up to which we've emitted/consumed
        self._in_value = False
        self._done = False
        self._pending = ""  # held-back partial escape ("\" or "\uAB")

    def feed(self, chunk: str) -> str:
        """Append a raw chunk; return the newly-decoded narration delta (maybe "")."""
        if self._done or not chunk:
            self._raw += chunk
            return ""
        self._raw += chunk

        if not self._in_value:
            # Look for  "<key>" : "  in the accumulated raw. Find the key,
            # then the next colon, then the opening quote of the value.
            anchor = f'"{self._key}"'
            ki = self._raw.find(anchor, self._scanned)
            if ki == -1:
                # Key not present yet; keep the tail in case the key token
                # itself is split across chunks.
                self._scanned = max(0, len(self._raw) - len(anchor))
                return ""
            colon = self._raw.find(":", ki + len(anchor))
            if colon == -1:
                return ""
            quote = self._raw.find('"', colon + 1)
            if quote == -1:
                return ""
            self._in_value = True
            self._scanned = quote + 1  # first char of the value's content

        return self._consume_value()

    def _consume_value(self) -> str:
        """Decode value characters from _scanned until close quote or run-out."""
        out: list[str] = []
        i = self._scanned
        n = len(self._raw)

        # Resume a partial escape held from the previous chunk.
        if self._pending:
            consumed, emitted, done_or_wait = self._resume_pending(i, n)
            if done_or_wait == "wait":
                return ""
            out.append(emitted)
            i = consumed

        while i < n:
            ch = self._raw[i]
            if ch == "\\":
                if i + 1 >= n:
                    # Escape opener at the very end; hold for next chunk.
                    self._pending = "\\"
                    self._scanned = n
                    return "".join(out)
                esc = self._raw[i + 1]
                if esc == "u":
                    if i + 6 > n:
                        self._pending = self._raw[i:n]
                        self._scanned = n
                        return "".join(out)
                    out.append(self._decode_u(self._raw[i + 2 : i + 6]))
                    i += 6
                else:
                    out.append(_ESCAPES.get(esc, esc))
                    i += 2
                continue
            if ch == '"':
                # Unescaped close quote — value complete.
                self._done = True
                self._scanned = i + 1
                return "".join(out)
            out.append(ch)
            i += 1

        self._scanned = i
        return "".join(out)

    def _resume_pending(self, i: int, n: int) -> tuple[int, str, str]:
        """Complete a held-back partial escape. Returns (new_i, emitted, status)."""
        p = self._pending
        if p == "\\":
            if i >= n:
                return i, "", "wait"
            esc = self._raw[i]
            if esc == "u":
                if i + 5 > n:
                    self._pending = "\\" + self._raw[i:n]
                    self._scanned = n
                    return i, "", "wait"
                self._pending = ""
                return i + 5, self._decode_u(self._raw[i + 1 : i + 5]), "ok"
            self._pending = ""
            return i + 1, _ESCAPES.get(esc, esc), "ok"
        # p is a partial "\uXX" sequence; gather to 6 chars total ("\uXXXX").
        need = 6 - len(p)
        if n - i < need:
            self._pending = p + self._raw[i:n]
            self._scanned = n
            return i, "", "wait"
        full = p + self._raw[i : i + need]
        self._pending = ""
        return i + need, self._decode_u(full[2:6]), "ok"

    @staticmethod
    def _decode_u(hexdigits: str) -> str:
        try:
            return chr(int(hexdigits, 16))
        except ValueError:
            return ""

    @property
    def raw(self) -> str:
        return self._raw


_ESCAPES = {
    '"': '"', "\\": "\\", "/": "/",
    "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t",
}


def _safe_emit(on_token: Callable[[str], None] | None, delta: str) -> None:
    """Call on_token with a delta, swallowing any exception it raises.

    gm-feat-01 — the streaming callback runs UI code from inside the model
    loop. A buggy or slow renderer must never propagate an exception up and
    brick generation (fallback-never-bricks). A delta is only emitted when it
    is non-empty.
    """
    if on_token is None or not delta:
        return
    try:
        on_token(delta)
    except Exception as e:  # noqa: BLE001 — callback is untrusted UI code
        logger.warning("on_token callback raised (ignored): %s", e)


def _find_node(state: RunState):
    for node in state.map_nodes:
        if node.node_id == state.location_id:
            return node
    return None
