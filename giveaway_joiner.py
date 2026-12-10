# Giveaway Joiner V1.0 - Universal Giveaway Detection and Auto-Join System
# by Mime | N0_.q3

# --- V1.0 (redesign) ---
# - New CUI interface: hero header with live status pill, stat tile grid,
#   styled activity feed, section headers and command list. Settings still use
#   Nighty's native inputs, toggles and buttons. Detection and joining logic are
#   unchanged from 1.4.0.
# - Webhook logs are now Discord Components V2 messages: accent-coloured
#   container, account/bot thumbnail, icon-labelled detail lines and a
#   "Jump to giveaway" link button. Falls back to a classic embed if Discord
#   rejects the V2 payload.
# - Update notice: once per load, reads SCRIPT_VERSION from the main branch of
#   github.com/xmimiez/Nighty-Giveaway-Joiner and shows a Later / Open
#   repository dialog when a newer version exists. Nothing is downloaded or run.
# - No emojis anywhere in the UI, logs or commands.
# - Local data now lives in json/GIVEAWAY_JOINER. An existing json/gw_joiner
#   folder (settings, tokens, stats, history, FlareSolverr) is moved there
#   automatically on first load.

# --- 1.4.0 ---
# - New dashboard: live status, Start/Stop and Scan buttons, stat tiles and a
#   recent-activity feed. Accounts and bots are pick-and-remove lists (tap
#   Remove twice to confirm). Built only from Nighty's own controls (custom
#   CUI elements don't render on the mobile app) and laid out as one stacked
#   column with full-width buttons so nothing overflows on phones.
# - Detection rewritten to cut false positives: a message must have a real way
#   to join (join/enter button, react-to-enter, giveaway link) AND giveaway
#   structure (end time, winner count, the word giveaway, or a drop). Link
#   previews, finished giveaways, winner announcements, level-ups and mod logs
#   are rejected. Debug mode logs the score and signals for every decision.
# - No more "speculative" reactions with whatever emoji is on a message, and no
#   more clicking vote/claim buttons on non-drops.
# - Win detection needs an actual @mention of the account next to a win phrase
#   (short usernames used to match random words). Prize comes from the joined
#   giveaway when the win message replies to it.
# - Finished giveaways ("Ended at", "has ended", disabled buttons, past end
#   timestamps) are recognised.
# - Webhook logs redesigned: fields instead of a wall of text, account as author,
#   bot avatar, clickable title, live <t:R> end times, compact "not a giveaway?"
#   hint, rate-limit retry, and a "Send test" button.
# - Fixed: tokens could be written into giveaway_history.json (shared default
#   dict); history is cleaned on load and the main token is no longer saved.
# - Fixed: delay inputs were saved as text, breaking joins after editing them.
# - JSON files are written atomically.

# --- 1.3.5.1 ---
# - Added FlareSolverr manual install button, This is for when the automatic installer gives you an error
# - Added Carl-bot to the known bots list now detecet correctly the prize
# - Added new Command [p]embedgw <message_id> to send a gw embed to your webhook (for debug)

# --- Improvements ---
# - Now the script has its own folder inside scripts/json/gw_joiner
# - Bot ID, Channel ID and Server ID added to embed logs
# - Scan cooldown: skips Auto-Scan if last completed scan was less than 1h ago
# - Scan resume: incomplete scans resume from where they left off on next trigger
# - Added FlareSolverr auto-launch on install
# - Added Welcome embeds detection to lower the confidence of false positives
# - Added new DEFAULT_BLACKLISTED_BOTS and DEFAULT_BLACKLISTED_BOT_NAMES
# - General Improvements

# --- Fixes --- 
# - Fixed AttributeError 'int' object has no attribute 'value' in embed.flags check
# - Fixed gw add command reading components instead of button_labels
# - All false positives for the Dyno Bot have been corrected (If it does not detect gws or continues to have false positives, please report)
# - Fixed flaresolverr freezing the bot when it is installing

# --- Note ---
# - If you find any bugs with the new Bot Discovery system or Advanced Humanization, please report them.
# - If you find any bug please report.
# - If your bot doesn't detect it, report it.

@nightyScript(
    name="Giveaway Joiner",
    author="Mime | N0_.q3",
    description="Universal multi-token giveaway detection and auto-join system with blacklist filtering and analytics",
    usage="UI OR [p]gw add <message_id>"
)

def giveaway_Joiner():
    import os
    import json
    import asyncio
    import aiohttp
    import random
    import time
    import copy
    from datetime import datetime, timezone
    import traceback
    import re
    import discord
    import zipfile
    import io
    import threading
    import uuid
    import inspect
    from discord.http import Route


    def _create_task(coro):
        try:
            return asyncio.get_running_loop().create_task(coro)
        except RuntimeError:
            pass
        loop = getattr(bot, "loop", None)
        if loop is not None and hasattr(loop, "create_task"):
            try:
                if hasattr(loop, "is_running") and loop.is_running():
                    return asyncio.run_coroutine_threadsafe(coro, loop)
                return loop.create_task(coro)
            except Exception:
                pass
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                return asyncio.run_coroutine_threadsafe(coro, loop)
            return loop.create_task(coro)
        except Exception:
            return None

    import subprocess
    import webbrowser, shutil
    global DEFAULT_FP_PATTERNS
    global DEFAULT_BLACKLISTED_BOTS
    global DEFAULT_BLACKLISTED_BOT_NAMES

    SCRIPT_VERSION = "1.0"
    __version__ = SCRIPT_VERSION
    __author__ = "Mime | N0_.q3"
    PROJECT_URL = "https://github.com/xmimiez/Nighty-Giveaway-Joiner"
    VERSION_SOURCE = "https://raw.githubusercontent.com/xmimiez/Nighty-Giveaway-Joiner/main/giveaway_joiner.py"

    def gw_run_threadsafe(coro):
        """Schedule a coroutine on Nighty's loop from any thread."""
        loop = getattr(bot, "loop", None)
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        try:
            if running is not None and (loop is None or running is loop):
                return running.create_task(coro)
            if loop is not None:
                return asyncio.run_coroutine_threadsafe(coro, loop)
        except Exception as e:
            print(f"[GW Joiner] Could not schedule task: {e}", type_="ERROR")
        try:
            coro.close()
        except Exception:
            pass
        return None

    # --- Button helpers (shared by detection and clicking so both agree) ---
    GW_JOIN_WORDS_RE = re.compile(
        r"(?<![a-z])(join|enter|entrar|participate|participar|participer|partecipa|partecipare|"
        r"teilnehmen|katıl|katılmak|unirse|rejoindre|enter giveaway|click to enter)(?![a-z])",
        re.IGNORECASE,
    )
    GW_NON_JOIN_LABEL_RE = re.compile(
        r"(?<![a-z])(participants?|entrants|entries|list|summary|resumen|leave|salir|end|ended|cancel|"
        r"delete|reroll|edit|info|rules|requirements?|view|stats|leaderboard|verify|help|ticket|close|"
        r"vote|poll)(?![a-z])",
        re.IGNORECASE,
    )
    GW_NON_JOIN_ID_RE = re.compile(
        r"(?:^|[_\-:.|])(participants?|entries|list|summary|leave|end|ended|cancel|delete|reroll|edit|info|"
        r"vote|poll|stats)(?:$|[_\-:.|])",
        re.IGNORECASE,
    )
    GW_CLAIM_WORDS_RE = re.compile(r"(?<![a-z])(claim|grab|catch|collect|pick ?up)(?![a-z])", re.IGNORECASE)
    GW_JOIN_EMOJIS = ("\U0001F389", "\U0001F381", "\U0001F38A", "\U0001F973")

    def gw_collect_buttons(components, _depth=0):
        """Normalised button dicts from discord.py components or raw API dicts (any nesting)."""
        out = []
        if not components or _depth > 6:
            return out
        for comp in components:
            if comp is None:
                continue
            if isinstance(comp, dict):
                if comp.get("type") == 2:
                    emoji = comp.get("emoji")
                    emoji_name = emoji.get("name") if isinstance(emoji, dict) else (emoji or "")
                    out.append({
                        "label": str(comp.get("label") or ""),
                        "emoji": str(emoji_name or ""),
                        "custom_id": str(comp.get("custom_id") or ""),
                        "disabled": bool(comp.get("disabled", False)),
                        "url": str(comp.get("url") or ""),
                    })
                else:
                    kids = list(comp.get("components") or [])
                    if comp.get("accessory"):
                        kids.append(comp["accessory"])
                    out.extend(gw_collect_buttons(kids, _depth + 1))
                continue
            if hasattr(comp, "style") and hasattr(comp, "label") and not hasattr(comp, "options"):
                emoji = getattr(comp, "emoji", None)
                out.append({
                    "label": str(getattr(comp, "label", "") or ""),
                    "emoji": str(getattr(emoji, "name", None) or emoji or ""),
                    "custom_id": str(getattr(comp, "custom_id", "") or ""),
                    "disabled": bool(getattr(comp, "disabled", False)),
                    "url": str(getattr(comp, "url", "") or ""),
                })
                continue
            kids = list(getattr(comp, "children", None) or getattr(comp, "components", None) or [])
            accessory = getattr(comp, "accessory", None)
            if accessory is not None:
                kids.append(accessory)
            out.extend(gw_collect_buttons(kids, _depth + 1))
        return out

    def gw_join_button_score(btn, allow_claim=False, ignore_disabled=False):
        """>=2 means "this is a join button". Link buttons and management buttons score -1."""
        if not btn.get("custom_id") or btn.get("url"):
            return -1
        if btn.get("disabled") and not ignore_disabled:
            return -1
        label = btn.get("label", "").strip()
        custom_id = btn.get("custom_id", "")
        emoji = btn.get("emoji", "")
        label_join = bool(GW_JOIN_WORDS_RE.search(label))
        if GW_NON_JOIN_LABEL_RE.search(label) and not label_join:
            return -1
        if GW_NON_JOIN_ID_RE.search(custom_id) and not label_join:
            return -1
        score = 0
        if label_join:
            score = 3
        is_count_label = not label or re.fullmatch(r"[\s(#)\d,.]*", label) is not None
        if any(e in emoji or e in label for e in GW_JOIN_EMOJIS):
            score = max(score, 3 if is_count_label else 2)
        low_id = custom_id.lower()
        if any(k in low_id for k in ("giveaway", "enter", "join", "gw_", "gw-", "participate")):
            score = max(score, 2) + (1 if label_join else 0)
        if allow_claim and GW_CLAIM_WORDS_RE.search(label):
            score = max(score, 2)
        return score

    def gw_find_join_button(components, allow_claim=False):
        """Best enabled join button as (button, score), or (None, 0)."""
        best, best_score = None, 0
        for btn in gw_collect_buttons(components):
            score = gw_join_button_score(btn, allow_claim=allow_claim)
            if score > best_score:
                best, best_score = btn, score
        if best_score < 2:
            return None, 0
        return best, best_score

    def gw_fmt_num(value):
        try:
            n = float(value or 0)
        except (TypeError, ValueError):
            return str(value)
        if n >= 1_000_000:
            return f"{n / 1_000_000:.{0 if n >= 10_000_000 else 1}f}M"
        if n >= 10_000:
            return f"{n / 1000:.{0 if n >= 100_000 else 1}f}k"
        return f"{int(n):,}"

    def gw_plain(text, limit=None):
        """Strip Discord markdown/mentions for compact UI text."""
        text = str(text or "")
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        text = re.sub(r"<a?:(\w+):\d+>", r":\1:", text)
        text = re.sub(r"[*_`~|>#]", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if limit and len(text) > limit:
            text = text[: limit - 1].rstrip() + "…"
        return text

    def gw_comp_type(comp):
        ctype = comp.get("type") if isinstance(comp, dict) else getattr(comp, "type", None)
        return getattr(ctype, "value", ctype)

    def gw_cv2_texts(components, _depth=0):
        """Text display contents, in order, from Components V2 trees (discord.py components or raw API dicts)."""
        out = []
        if not components or _depth > 6:
            return out
        for comp in components:
            if comp is None:
                continue
            if gw_comp_type(comp) == 10:
                content = comp.get("content") if isinstance(comp, dict) else getattr(comp, "content", None)
                if content:
                    out.append(str(content))
                continue
            if isinstance(comp, dict):
                kids = comp.get("components") or []
            else:
                kids = getattr(comp, "children", None) or getattr(comp, "components", None) or []
            out.extend(gw_cv2_texts(kids, _depth + 1))
        return out

    def gw_button_rows(components, _depth=0):
        """Children of every action row at any depth, plus section accessory buttons (discord.py components)."""
        rows = []
        if not components or _depth > 6:
            return rows
        for comp in components:
            if comp is None or isinstance(comp, dict):
                continue
            kids = list(getattr(comp, "children", None) or [])
            if gw_comp_type(comp) == 1:
                rows.append(kids)
                continue
            accessory = getattr(comp, "accessory", None)
            if accessory is not None and gw_comp_type(accessory) == 2:
                rows.append([accessory])
            rows.extend(gw_button_rows(kids, _depth + 1))
        return rows

    def gw_cv2_embed(message, raw_components=None):
        """Embed-shaped view of a Components V2 message: first heading becomes the title, the rest the description."""
        components = raw_components if raw_components is not None else getattr(message, "components", None)
        lines = "\n".join(gw_cv2_texts(components)).split("\n")
        while lines and not lines[0].strip():
            lines.pop(0)
        if not lines:
            return None
        title = ""
        head = re.match(r"^\s*#{1,3}\s+(.+?)\s*$", lines[0])
        if head:
            title = head.group(1)
            lines.pop(0)
        description = re.sub(r"(?m)^\s*-#\s+", "", "\n".join(lines)).strip()
        return discord.Embed(title=title[:256] or None, description=description[:4000] or None)

    def gw_message_embeds(message, raw_components=None):
        """The message's embeds, or a single synthetic embed when it is a Components V2 message."""
        embeds = list(getattr(message, "embeds", None) or [])
        if embeds:
            return embeds
        synthetic = gw_cv2_embed(message, raw_components)
        return [synthetic] if synthetic else []

    # --- Client Class ---
    class GiveawayAltClient(discord.Client):
        def __init__(self, manager, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.manager = manager

        async def on_message(self, message):
            try:
                if self.manager:
                    await self.manager.process_message(message, self)
            except Exception as e:
                if self.manager:
                    self.manager.log(f"Critical error in client {self.user.name}: {e}", "ERROR")

        async def on_message_edit(self, before, after):
            try:
                if self.manager:
                    await self.manager.process_message_edit(before, after, self)
            except Exception as e:
                pass

    # --- Manager Class ---
    class GiveawayJoinerManager:
        
        def __init__(self, ui_elements, main_bot_client):
            self.ui = ui_elements
            self.bot = main_bot_client
            self.main_bot_id = main_bot_client.user.id
            self.pending_ticket_claims = {}
            self.running_clients = {}
            self.tokens = {}
            self.config = {}
            self.stats = {}
            self.history = {}
            self.bot_cache = {}
            self.pending_joins = {}
            self.cached_fp_patterns = []
            self.probed_messages_cache = {}
            self.input_debounce_task = None
            self.stat_saver_task = None
            self.join_worker_task = None
            self.auto_scan_task = None
            self.server_save_task = None
            self.processing_giveaways = set()
            self.is_ready = None
            self.session = None
            self.history_lock = None
            self.stats_lock = None
            self.log_lock = threading.Lock()
            self._shutting_down = False
            self.startup_complete = False
            self.is_scanning = False
            self._starting = False
            self._dash_push_pending = False
            self.join_queue = None
            self.bot._gw_active_clients = self.running_clients

            # --- Paths ---
            self.scripts_path = getScriptsPath()
            self.data_dir = os.path.join(self.scripts_path, "json", "GIVEAWAY_JOINER")
            self.legacy_data_dir = os.path.join(self.scripts_path, "json", "gw_joiner")
            self.logs_dir = os.path.join(self.scripts_path, "logs")
            
            self.config_path = os.path.join(self.data_dir, "giveaway_config.json")
            self.stats_path = os.path.join(self.data_dir, "giveaway_stats.json")
            self.history_path = os.path.join(self.data_dir, "giveaway_history.json")
            self.fp_patterns_path = os.path.join(self.data_dir, "giveaway_fp_patterns.json")
            self.log_path = os.path.join(self.logs_dir, "giveaway.log")
            
            self.tokens_path = os.path.join(self.data_dir, "giveaway_tokens.json")
            self.bot_cache_path = os.path.join(self.data_dir, "giveaway_bots_cache.json")
            self.ticket_claims_path = os.path.join(self.data_dir, "giveaway_ticket_claims.json")
            self.pending_joins_path = os.path.join(self.data_dir, "giveaway_pending.json")

            self.flaresolverr_dir = os.path.normpath(os.path.join(self.data_dir, "flaresolverr"))
            self.flaresolverr_exe = os.path.normpath(os.path.join(self.flaresolverr_dir, "flaresolverr.exe"))

            self.default_config_gw = {
                "enabled": False,
                "monitored_bots": ["824119071556763668", "429457053791158281", "720351927581278219", "1245727635536085032", "270904126974590976", "155149108183695360", "159985870458322944", "1236347275052187688", "1363505774378225775", "368521195940741122", "563434444321587202", "530082442967646230", "294882584201003009"],
                "blacklist_keywords": ["ban", "kick", "mute", "timeout"],
                "join_delay_min": 2,
                "join_delay_max": 8,
                "ignore_drop_delay": False,
                "webhook_url": "",
                "webhook_enabled": False,
                "webhook_mention_user": False,
                "webhook_mention_captcha": False,
                "webhook_mention_manual": False,
                "webhook_mention_ticket": False,
                "webhook_mention_requirements": False,
                "webhook_mention_token_fail": True,
                "webhook_disable_fail_join": False,
                "detection_keywords": ["giveaway", "sorteo", "sorteos", "\U0001F389", "\U0001F381", "gift", "premio", "raffle", "çekiliş", "concours", "dropped", "drop", "claim", "hediye", "concours", "cadeau", "gewinnspiel", "verlosung", "sorteio", "estrazione", "participar", "pulsa el botón", "cuenta atrás", "winners", "ganadores"],
                "require_button": True,
                "auto_detect_wins": True,
                "log_level": "INFO",
                "debug_mode": False,
                "component_target_user": "",
                "excluded_servers": [],
                "excluded_channels": [],
                "ticket_panel_detection_enabled": True,
                "prize_claim_enabled": True,
                "auto_claim_ticket_enabled": True,
                "auto_claim_dm_enabled": False,
                "ticket_wait_timeout": 3600,
                "auto_claim_send_message": False,
                "auto_claim_message": "Hello, I won the Giveaway",
                "auto_solve_captchas": False,
                "enable_alts_for_claiming": False,
                "flaresolverr_url": "http://localhost:8191",
                "flaresolverr_installed": False,
                "force_raw_fetch_bots": ["530082442967646230"],
                "auto_discover_bots": False,
                "blacklisted_bot_ids": [],
                "advanced_humanization": False,
                "humanization_timeout_minutes": 10
            }
        
            self.prize_patterns = [
                re.compile(r"prize:?\s*\*\*(.+?)\*\*", re.IGNORECASE),
                re.compile(r"premio:?\s*\*\*(.+?)\*\*", re.IGNORECASE),
                re.compile(r"prize:?\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"premio:?\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\U0001F381\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\U0001F3C6\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\U0001F48E\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\u2B50\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\U0001F4B0\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\U0001F9E7\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\u2728\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"\U0001F388\s*(.+?)(?:\n|$)", re.IGNORECASE)
            ]
            
            self.time_patterns = [
                re.compile(r"\d+[smhd]", re.IGNORECASE),
                re.compile(r"\d+\s*(second|minute|hour|day)", re.IGNORECASE),
                re.compile(r"\d+\s*(segundo|minuto|hora|día)", re.IGNORECASE),
                re.compile(r"<t:\d+:[RFfDdTt]>", re.IGNORECASE),
                re.compile(r"ends?:?\s*<t:\d+", re.IGNORECASE),
                re.compile(r"termina:?\s*<t:\d+", re.IGNORECASE),
                re.compile(r"finaliza:?\s*<t:\d+", re.IGNORECASE)
            ]
            
            self.win_prize_patterns = [
                re.compile(r"won\s+(?:the\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"ganaste\s+(?:el\s+|la\s+)?(.+?)(?:\n|$|!M\.|,)", re.IGNORECASE),
                re.compile(r"ha\s+ganado\s+(?:el\s+|la\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"prize[:\s]+(?:the\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"premio[:\s]+(?:el\s+|la\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"çekilişin ödülü[:\s]+(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"prix[:\s]+(?:le\s+|la\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"lot[:\s]+(?:le\s+|la\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE),
                re.compile(r"récompense[:\s]+(?:le\s+|la\s+)?(.+?)(?:\n|$|!|\.|,)", re.IGNORECASE)
            ]
            
            self.hosted_patterns = [
                re.compile(r"hosted by:?\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"organizado por:?\s*(.+?)(?:\n|$)", re.IGNORECASE),
                re.compile(r"host:?\s*(.+?)(?:\n|$)", re.IGNORECASE)
            ]
            
            self.mention_regex = re.compile(r'<[@#&!]\d+>')
            self.emoji_regex = re.compile(r'<:\w+:\d+>')
            self.channel_mention_regex = re.compile(r"<#\d+>")

            self.KNOWN_BOT_IDS = {
                "DYNO": "155149108183695360",
                "GIVEAWAY_BOAT": "530082442967646230",
                "GIVEAWAY_BOT": "294882584201003009",
                "INVITE_TRACKER": "720351927581278219",
                "Nekotina": "429457053791158281",
                "CARL_BOT": "235148962103951360",
            }

        def _migrate_json_files_gw(self):
            import shutil
            old_base = os.path.join(self.scripts_path, "json")
            files_to_migrate = [
                "giveaway_config.json", "giveaway_stats.json", "giveaway_history.json",
                "giveaway_fp_patterns.json", "giveaway_tokens.json", "giveaway_bots_cache.json",
                "giveaway_ticket_claims.json", "giveaway_pending.json",
            ]
            migrated = []
            for fname in files_to_migrate:
                old_path = os.path.join(old_base, fname)
                new_path = os.path.join(self.data_dir, fname)
                if os.path.exists(old_path) and not os.path.exists(new_path):
                    try:
                        shutil.move(old_path, new_path)
                        migrated.append(fname)
                    except Exception as e:
                        print(f"[GW Joiner] Migration failed for {fname}: {e}")
            if migrated:
                print(f"[GW Joiner] Migrated {len(migrated)} JSON file(s) to json/GIVEAWAY_JOINER/: {', '.join(migrated)}")

        def _migrate_data_dir_gw(self):
            """V1.0 keeps local data in json/GIVEAWAY_JOINER (was json/gw_joiner)."""
            import shutil
            old_dir = self.legacy_data_dir
            if not os.path.isdir(old_dir):
                return
            if not os.path.exists(self.data_dir):
                try:
                    os.rename(old_dir, self.data_dir)
                    print("[GW Joiner] Moved local data from json/gw_joiner to json/GIVEAWAY_JOINER.", type_="SUCCESS")
                    return
                except OSError as e:
                    # Usually FlareSolverr running from inside the folder
                    print(f"[GW Joiner] Moving json/gw_joiner file by file ({e}).", type_="INFO")
            os.makedirs(self.data_dir, exist_ok=True)
            moved = []
            for name in os.listdir(old_dir):
                if name == "flaresolverr":
                    continue  # handled by _migrate_flaresolverr_gw, which stops it first
                src, dst = os.path.join(old_dir, name), os.path.join(self.data_dir, name)
                if os.path.exists(dst):
                    continue
                try:
                    shutil.move(src, dst)
                    moved.append(name)
                except Exception as e:
                    print(f"[GW Joiner] Migration failed for {name}: {e}", type_="ERROR")
            if moved:
                print(f"[GW Joiner] Moved {len(moved)} item(s) to json/GIVEAWAY_JOINER: {', '.join(moved)}", type_="SUCCESS")
            try:
                os.rmdir(old_dir)  # only succeeds once it is empty
            except OSError:
                pass

        async def _migrate_flaresolverr_gw(self):
            new_flare = self.flaresolverr_dir
            if os.path.exists(new_flare):
                return
            candidates = [
                os.path.join(self.legacy_data_dir, "flaresolverr"),
                os.path.join(self.scripts_path, "json", "flaresolverr"),
            ]
            old_flare = next((p for p in candidates if os.path.exists(p)), None)
            if not old_flare:
                return
            try:
                result = await asyncio.get_running_loop().run_in_executor(None, lambda: subprocess.run(
                    ["tasklist", "/FI", "IMAGENAME eq flaresolverr.exe", "/FO", "CSV", "/NH"],
                    capture_output=True, text=True
                ))
                if "flaresolverr.exe" in result.stdout.lower():
                    await asyncio.get_running_loop().run_in_executor(None, lambda: subprocess.run(
                        ["taskkill", "/F", "/IM", "flaresolverr.exe"], capture_output=True
                    ))
                    await asyncio.sleep(1.5)
            except Exception as e:
                print(f"[GW Joiner] Could not stop FlareSolverr: {e}")
            try:
                await asyncio.get_running_loop().run_in_executor(None, lambda: shutil.move(old_flare, new_flare))
                new_exe = os.path.join(new_flare, "flaresolverr.exe")
                # Point the "start with Windows" shortcut at the new location
                if os.path.exists(self.get_startup_bat_path()) and os.path.exists(new_exe):
                    self.create_startup_shortcut(new_exe, new_flare)
                try:
                    os.rmdir(self.legacy_data_dir)  # gone once flaresolverr was its last item
                except OSError:
                    pass
                if os.path.exists(new_exe):
                    await asyncio.get_running_loop().run_in_executor(None, lambda: subprocess.Popen(
                        [new_exe], cwd=new_flare, creationflags=subprocess.CREATE_NO_WINDOW
                    ))
            except Exception as e:
                print(f"[GW Joiner] Migration failed for flaresolverr/: {e}")

        async def async_init_gw(self):
            self.history_lock = asyncio.Lock()
            self.stats_lock = asyncio.Lock()
            self.join_queue = asyncio.Queue()
            self.is_ready = asyncio.Event()
            self.session = aiohttp.ClientSession()
            await asyncio.get_running_loop().run_in_executor(None, self._migrate_data_dir_gw)
            await asyncio.get_running_loop().run_in_executor(None, lambda: os.makedirs(self.data_dir, exist_ok=True))
            await asyncio.get_running_loop().run_in_executor(None, lambda: os.makedirs(self.logs_dir, exist_ok=True))
            await asyncio.get_running_loop().run_in_executor(None, self._migrate_json_files_gw)
            _create_task(self._migrate_flaresolverr_gw())
            await self.clear_giveaway_log()
            
            await self.load_config_gw()
            await self.load_stats()
            await self.load_history()
            await self.load_tokens()
            await self.load_bot_cache()
            await self.load_fp_patterns(force_reload=True)
            await self.load_pending_ticket_claims()
            self.pending_joins = await self.load_pending_joins()

            main_username = self.bot.user.name
            main_avatar = self.bot.user.avatar.url if self.bot.user.avatar else "https://cdn.discordapp.com/embed/avatars/0.png"

            if main_username not in self.tokens:
                self.tokens[main_username] = {
                    "token": self.bot.http.token, 
                    "valid": True, 
                    "date_added": "N/A (Main)",
                    "avatar_url": main_avatar,
                    "is_main": True
                }
            
            self.log(f"Giveaway Joiner V{__version__} initialized (UI Phase).", "SUCCESS")
            self.populate_ui_with_data()
            self.populate_bot_table_from_cache()
            _create_task(self.start_tasks())
            
            self.is_ready.set()
        
        async def resume_interrupted_joins(self):
            if not self.pending_joins: return
            
            if not self.config.get("enabled", False):
                self.log(f"Joiner is disabled. {len(self.pending_joins)} pending joins will resume when enabled.", "DEBUG")
                return
            
            self.log(f"Found {len(self.pending_joins)} pending joins. Waiting for clients...", "INFO")
            await asyncio.sleep(15)
            
            resumed_count = 0
            to_remove = []
            
            for join_key, data in list(self.pending_joins.items()):
                try:
                    client_id = int(data.get("client_id", 0))
                    message_id = int(data.get("message_id", 0))
                    channel_id = int(data.get("channel_id", 0))
                    
                    client = None
                    if client_id == self.bot.user.id:
                        client = self.bot
                    else:
                        for _, c_data in self.running_clients.items():
                            c = c_data.get("client")
                            if c and c.user.id == client_id:
                                client = c
                                break
                    
                    if not client or not client.is_ready():
                        continue 
                        
                    try:
                        channel = client.get_channel(channel_id)
                        if not channel: channel = await client.fetch_channel(channel_id)
                        message = await channel.fetch_message(message_id)
                    except:
                        to_remove.append(join_key)
                        continue

                    target_wait_ts = data.get("target_wait_ts", 0)
                    now_ts = datetime.now().timestamp()
                    remaining_seconds = target_wait_ts - now_ts
                    
                    override_timeout_mins = max(0.01, remaining_seconds / 60)
                    if remaining_seconds <= 0:
                        override_timeout_mins = 0
                    
                    self.log(f"Resuming join for {data.get('prize', 'Giveaway')} | Remaining Wait: {override_timeout_mins:.1f}m | Account: {client.user.name}", "INFO")

                    embed = next(iter(gw_message_embeds(message)), None)
                    
                    task_data = {
                        "message": message, "client": client, "embed": embed, "prize": data.get("prize", "Unknown"),
                        "delay": 0, "method": "button", "is_raw": False, "data_obj": None,
                        "from_scan": False, "is_drop": False, "end_ts": data.get("end_ts"),
                        "override_humanization_timeout": override_timeout_mins
                    }
                    
                    self.processing_giveaways.add((message.id, client.user.id))
                    self.join_queue.put_nowait(task_data)
                    resumed_count += 1

                except Exception as e:
                    self.log(f"Error resuming join {join_key}: {e}", "DEBUG")
                    to_remove.append(join_key)
            
            for k in to_remove:
                if k in self.pending_joins: del self.pending_joins[k]
            if to_remove: await self.save_pending_joins()
        
        async def start_tasks(self):            
            self.log("Starting tasks (client login, cache verify)", "DEBUG")

            if self.session is None or self.session.closed:
                self.log("Session was closed or missing. Re-creating shared HTTP session.", "WARNING")
                self.session = aiohttp.ClientSession()
            await self.sync_token_data()
            if self.config.get("enabled", False):
                await self.start_all_clients()
                _create_task(self.resume_interrupted_joins())
                
            # --- AUTO SCAN TRIGGER ---
            if self.config.get("enabled", False) and self.config.get("scan_on_start", False):
                self.log("Auto-Scan enabled. Scheduling scan in 10 seconds...", "INFO")
                async def delayed_auto_scan():
                    try:
                        await asyncio.sleep(10)
                        
                        last_completed = self.stats.get("last_scan_completed_at", 0)
                        elapsed_since_last = time.time() - last_completed
                        if elapsed_since_last < 3600:
                            remaining_secs = int(3600 - elapsed_since_last)
                            mins, secs = divmod(remaining_secs, 60)
                            self.log(f"Auto-Scan: Skipped — last completed scan was {int(elapsed_since_last // 60)}m ago. Next available in {mins}m {secs}s.", "WARNING")
                            return

                        # Calculate stats for webhook
                        is_main_in_list = any(d.get("client") and getattr(d.get("client"), "user", None) and d["client"].user.id == self.main_bot_id for d in self.running_clients.values())
                        total_accounts = len(self.running_clients) if is_main_in_list else 1 + len(self.running_clients)

                        all_guilds = set(g.id for g in self.bot.guilds)
                        for _, data in self.running_clients.items():
                            cli = data.get("client")
                            if cli and cli.is_ready():
                                all_guilds.update(g.id for g in cli.guilds)
                        total_servers = len(all_guilds)
                        
                        # Send webhook notification
                        _create_task(self.send_unified_webhook(
                            title="Auto-Scan Starting",
                            description=(f"**Accounts:** {total_accounts}\n"
                                        f"**Servers:** {total_servers}\n\n"
                                        f"Scanning for missed active giveaways across all servers...\n\n"
                                        f"*You will be notified when the scan completes.*"),
                            color=0x3498DB,
                            footer_text=f"Giveaway Joiner V{__version__} • Auto-Scan"
                        ))
                        
                        await self.scan_old_giveaways()
                    except asyncio.CancelledError:
                        self.log("Auto-Scan cancelled.", "DEBUG")
                        raise

                if self.auto_scan_task and not self.auto_scan_task.done():
                    self.auto_scan_task.cancel()
                self.auto_scan_task = _create_task(delayed_auto_scan())
            
            _create_task(self.verify_bot_cache())
            if self.stat_saver_task and not self.stat_saver_task.done():
                self.stat_saver_task.cancel()
            self.stat_saver_task = _create_task(self.periodic_stat_saver())
            
            if self.join_worker_task and not self.join_worker_task.done():
                self.join_worker_task.cancel()
            self.join_worker_task = _create_task(self.join_worker())
            
            self.log("Background tasks are running.", "DEBUG")

        # --- DATA MANAGEMENT ---
        @staticmethod
        def _safe_field_val(field, default=""):
            """Safely extract .value from an embed field, handling unexpected types."""
            try:
                if hasattr(field, 'value'):
                    return field.value if field.value is not None else default
                return str(field) if field is not None else default
            except Exception:
                return default

        @staticmethod
        def _safe_field_name(field, default=""):
            """Safely extract .name from an embed field, handling unexpected types."""
            try:
                if hasattr(field, 'name'):
                    return field.name if field.name is not None else default
                return str(field) if field is not None else default
            except Exception:
                return default

        def json_serializer_gw(self, obj):
            if hasattr(obj, 'value'): return obj.value
            if isinstance(obj, datetime): return obj.isoformat()
            try: return str(obj)
            except Exception: return f"[Non-serializable: {type(obj).__name__}]"

        async def load_json_gw(self, file_path, default_data=None):
            # Always hand back a fresh copy: a shared mutable default made the
            # history and token dicts the same object, which wrote tokens into
            # giveaway_history.json.
            fallback = copy.deepcopy(default_data) if default_data is not None else {}
            if not os.path.exists(file_path):
                return fallback
            try:
                def _sync_load():
                    with open(file_path, "r", encoding="utf-8") as f:
                        return json.load(f)
                data = await asyncio.get_running_loop().run_in_executor(None, _sync_load)
                return data if data is not None else fallback
            except (json.JSONDecodeError, IOError) as e:
                self.log(f"[ERROR] Could not read file {file_path}: {e}", "ERROR")
                return fallback

        async def save_json_gw(self, file_path, data):
            try:
                def _sync_save():
                    temp_path = f"{file_path}.{os.getpid()}.{threading.get_ident()}.tmp"
                    try:
                        with open(temp_path, "w", encoding="utf-8") as f:
                            json.dump(data, f, indent=4, default=self.json_serializer_gw)
                        os.replace(temp_path, file_path)
                    finally:
                        if os.path.exists(temp_path):
                            try:
                                os.remove(temp_path)
                            except OSError:
                                pass
                await asyncio.get_running_loop().run_in_executor(None, _sync_save)
            except (IOError, OSError, TypeError) as e:
                self.log(f"[ERROR] Could not write to file {file_path}: {e}", "ERROR")

        # --- Scan Old Giveways ---
        async def scan_old_giveaways(self):
            if self.is_scanning:
                self.log("Auto-Scan: Already running. Skipping duplicate launch.", "WARNING")
                return
            self.is_scanning = True
            self.push_dashboard()
            try:
                await self._scan_old_giveaways_inner()
            finally:
                self.is_scanning = False
                self.push_dashboard()

        async def _scan_old_giveaways_inner(self):
            # --- Resume check: if a previous scan didn't complete, resume it ---
            done_guild_ids = set(self.stats.get("scan_progress_done_guild_ids", []))
            is_resuming = bool(done_guild_ids)
            if is_resuming:
                self.log(f"Auto-Scan: Resuming incomplete scan ({len(done_guild_ids)} guilds already processed, skipping them).", "INFO")
            else:
                self.stats["scan_progress_done_guild_ids"] = []

            start_time = time.time()
            self.log("Auto-Scan: Starting Giveaway Scan...", "INFO")

            # Wait for startup to complete if needed
            if not self.startup_complete:
                self.log("Auto-Scan: Waiting for startup to complete...", "INFO")
                for _ in range(20):
                    if self.startup_complete: break
                    await asyncio.sleep(0.5)
                if not self.startup_complete:
                    self.log("Auto-Scan skipped: Startup incomplete.", "WARNING")
                    self.is_scanning = False
                    return
            
            # --- Wait for all clients to be ready ---
            if self.running_clients:
                check_interval = 2
                stall_timeout = 16
                last_progress_time = time.time()
                last_ready_count = 0
                
                while True:
                    total_clients = len(self.running_clients)
                    ready_clients = 0
                    not_ready = []
                    
                    for username, data in self.running_clients.items():
                        c = data.get("client")
                        if c and c.is_ready():
                            ready_clients += 1
                        else:
                            not_ready.append(username)
                    
                    if ready_clients >= total_clients:
                        self.log(f"Auto-Scan: All {total_clients} clients are ready.", "INFO")
                        break
                    
                    if ready_clients > last_ready_count:
                        last_progress_time = time.time()
                        last_ready_count = ready_clients
                    
                    stalled_for = time.time() - last_progress_time
                    if stalled_for >= stall_timeout:
                        self.log(f"Auto-Scan: No new clients ready for {stall_timeout}s. Proceeding with {ready_clients}/{total_clients} ready clients. (Not ready: {', '.join(not_ready[:5])})", "WARNING")
                        break
                    
                    self.log(f"Auto-Scan: Waiting for clients... ({ready_clients}/{total_clients} ready, pending: {', '.join(not_ready[:5])})", "INFO")
                    
                    if hasattr(self.bot, '_giveaway_joiner_tab'):
                        self.bot._giveaway_joiner_tab.toast(type="INFO", title="Waiting for clients...", description=f"{ready_clients}/{total_clients} accounts ready")
                    
                    await asyncio.sleep(check_interval)
            
            if hasattr(self.bot, '_giveaway_joiner_tab'):
                self.bot._giveaway_joiner_tab.toast(type="INFO", title="Auto-Scan Started", description="Scanning for missed active giveaways...")
            
            target_keywords = ["giveaway", "giveaways", "sorteo", "sorteos", 
                                "event", "drop", "promo", "gift", "announcement", "announcements",
                                "révéler", "sorteio", "piyango", "lotteria", "annuncio",
                                "reklamcılık", "publicité",
                                "\U0001F4E3", "\U0001F4E2", "\U0001F514", "\U0001F389", "\U0001F381",
                                "winner", "winners", "ganador", "ganadores", "wins", "premio", "prize"]
            scanned_channels = 0
            joined_from_scan = 0
            
            # Aggregate guilds from all clients (Main + Alts)
            all_guilds_map = {} # guild_id -> {guild_obj, client}
            
            # 1. Add main bot guilds
            for g in self.bot.guilds:
                all_guilds_map[g.id] = {"guild": g, "client": self.bot}
            
            # 2. Add alt bot guilds
            for token, client_data in self.running_clients.items():
                c = client_data.get("client")
                if not c: continue
                try:
                    for g in c.guilds:
                        if g.id not in all_guilds_map:
                            all_guilds_map[g.id] = {"guild": g, "client": c}
                except: pass
            
            total_guilds = len(all_guilds_map)
            self.log(f"Scan: Identified {total_guilds} unique guilds across {len(self.running_clients) + 1} clients.", "INFO")

            # Group guilds by client
            guilds_per_client = {}
            for data in all_guilds_map.values():
                client = data["client"]
                if client not in guilds_per_client:
                    guilds_per_client[client] = []
                guilds_per_client[client].append(data["guild"])

            # Filter out already-processed guilds when resuming
            if is_resuming:
                skipped_count = 0
                filtered_per_client = {}
                for c, guilds in guilds_per_client.items():
                    remaining = [g for g in guilds if g.id not in done_guild_ids]
                    skipped_count += len(guilds) - len(remaining)
                    if remaining:
                        filtered_per_client[c] = remaining
                guilds_per_client = filtered_per_client
                self.log(f"Auto-Scan: Skipping {skipped_count} already-scanned guilds. {sum(len(v) for v in guilds_per_client.values())} remaining.", "INFO")

            # save progress counter for periodic disk flush
            _guilds_done_since_save = 0

            # Worker
            async def client_scan_worker(worker_client, worker_guilds):
                nonlocal scanned_channels, joined_from_scan, _guilds_done_since_save
                client_name = worker_client.user.name
                
                try:
                    self.log(f"Scan Worker ({client_name}): Started. Assigned {len(worker_guilds)} servers.", "DEBUG")
                    
                    for i, guild in enumerate(worker_guilds):
                        if not self.config.get("enabled", False):
                            self.log("Scan: Script disabled, aborting scan.", "INFO")
                            break

                        if str(guild.id) in self.config.get("excluded_servers", []):
                            continue

                        # Filter relevant channels
                        relevant_channels = []
                        try:
                            for channel in guild.text_channels:
                                if str(channel.id) in self.config.get("excluded_channels", []): continue
                                
                                # Check keywords in name or topic
                                name_match = any(k in channel.name.lower() for k in target_keywords)
                                topic_match = channel.topic and any(k in channel.topic.lower() for k in target_keywords)
                                
                                if name_match or topic_match:
                                    relevant_channels.append(channel)
                        except Exception as e:
                            self.log(f"Scan: Error filtering channels for guild {guild.name} | Server ID: {guild.id} | ({i+1}/{total_guilds}) | Account: {client_name} | Error: {e}", "DEBUG")
                            continue

                        if not relevant_channels:
                            self.log(f"Scan: No relevant channels found for guild {guild.name} | Server ID: {guild.id} | ({i+1}/{total_guilds}) | Account: {client_name}", "DEBUG")
                            continue

                        self.log(f"Scan: Scanning {len(relevant_channels)} channels in {guild.name} ({i+1}/{len(worker_guilds)}) | Account: {client_name}", "DEBUG")

                        for channel in relevant_channels:
                            try:
                                scanned_channels += 1
                                last_scan_ts = self.stats.get("channel_scan_timestamps", {}).get(str(channel.id), 0)
                                
                                messages_to_process = []
                                try:
                                    async for message in channel.history(limit=50):
                                        if message.created_at.timestamp() <= last_scan_ts:
                                            break
                                        messages_to_process.append(message)
                                except (discord.Forbidden, discord.HTTPException): pass
                                except Exception as e: self.log(f"Scan Error fetching history for {channel.name}: {e}", "DEBUG")

                                # Update scan timestamp
                                if "channel_scan_timestamps" not in self.stats: self.stats["channel_scan_timestamps"] = {}
                                self.stats["channel_scan_timestamps"][str(channel.id)] = datetime.utcnow().timestamp()

                                for message in reversed(messages_to_process):
                                    if message.author.bot:
                                        if message.embeds:
                                            try:
                                                embed = message.embeds[0]
                                                gw_info = self.extract_giveaway_info(embed, message)
                                                if gw_info.get("end_time") and "Less than" not in gw_info["end_time"]:
                                                    pass 
                                            except: pass

                                        # Process with the worker client
                                        if await self.process_message(message, worker_client, from_scan=True):
                                            joined_from_scan += 1

                                        # Broadcast to other clients if they are in the same guild
                                        for other_token, other_data in self.running_clients.items():
                                            other_client = other_data.get("client")
                                            if not other_client or not other_client.user:
                                                continue
                                            if not worker_client.user or other_client.user.id == worker_client.user.id:
                                                continue

                                            if other_client.get_guild(guild.id):
                                                if await self.process_message(message, other_client, from_scan=True):
                                                    joined_from_scan += 1

                                        if self.bot.user and worker_client.user and self.bot.user.id != worker_client.user.id:
                                             if self.bot.get_guild(guild.id):
                                                  if await self.process_message(message, self.bot, from_scan=True):
                                                      joined_from_scan += 1

                                        await asyncio.sleep(0.025)
                                
                                await asyncio.sleep(0.25)
                            except Exception as e:
                                self.log(f"Scan Error in {channel.name}: {e}", "DEBUG")

                        # Mark guild as done so a resume can skip it
                        self.stats.setdefault("scan_progress_done_guild_ids", [])
                        self.stats["scan_progress_done_guild_ids"].append(guild.id)
                        _guilds_done_since_save += 1
                        if _guilds_done_since_save >= 10:
                            _guilds_done_since_save = 0
                            _create_task(self.save_stats())

                except Exception as e:
                    self.log(f"Scan Worker ({client_name}) failed: {e}", "ERROR")

            # Launch all workers in parallel
            tasks = []
            for client, guilds in guilds_per_client.items():
                if guilds:
                    tasks.append(client_scan_worker(client, guilds))
            
            if tasks:
                self.log(f"Scan: Launching {len(tasks)} parallel workers...", "INFO")
                await asyncio.gather(*tasks)
            else:
                self.log("Scan: No guilds found to scan.", "INFO")
            
            elapsed_time = time.time() - start_time
            minutes, seconds = divmod(elapsed_time, 60)
            time_str = f"{int(minutes)}m {int(seconds)}s"
            
            summary_msg = f"Completed. Scanned {scanned_channels} channels. Found {joined_from_scan} giveaways."
            self.log(f"Scan: {summary_msg} Took: {time_str}", "INFO")

            # Mark scan as fully completed — clear resume progress and save cooldown timestamp
            self.stats["last_scan_completed_at"] = time.time()
            self.stats.pop("scan_progress_done_guild_ids", None)
            await self.save_stats()
            self.is_scanning = False

            if hasattr(self.bot, '_giveaway_joiner_tab'):
                self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Scan Completed", description=f"{summary_msg} ({time_str})")

            # Send unified webhook with scan stats
            desc = (f"**Channels Scanned:** {scanned_channels}\n"
                    f"**Guilds Scanned:** {total_guilds}\n"
                    f"**Giveaways Found:** {joined_from_scan}\n"
                    f"**Time Taken:** {time_str}")

            _create_task(self.send_unified_webhook(
                title="Auto-Scan Completed",
                description=desc,
                color=0x00FF00,
                footer_text=f"Giveaway Joiner V{__version__} • Scan Stats"
            ))

        async def load_history(self):
            raw = await self.load_json_gw(self.history_path)
            if not isinstance(raw, dict):
                raw = {}
            # Drop anything that is not a giveaway/win record (older versions could
            # write account data, including tokens, into this file).
            cleaned = {}
            removed = 0
            for key, entry in raw.items():
                if (
                    isinstance(entry, dict)
                    and "token" not in entry
                    and (entry.get("message_id") or entry.get("type") == "win_message")
                ):
                    cleaned[key] = entry
                else:
                    removed += 1
            self.history = cleaned
            if removed:
                self.log(f"History cleanup: removed {removed} invalid entr{'y' if removed == 1 else 'ies'} (stray account data).", "WARNING")
                await self.save_json_gw(self.history_path, copy.deepcopy(self.history))

        async def save_history(self):
            MAX_HISTORY = 2000
            async with self.history_lock:
                if len(self.history) <= MAX_HISTORY:
                    data_snapshot = copy.deepcopy(self.history)
                else:
                    # 1. Sort by message_id to determine recency
                    all_items = sorted(
                        self.history.values(),
                        key=lambda x: int(x.get("message_id", 0))
                    )

                    # 2. Protect the last message per channel from pruning
                    latest_per_channel = {}
                    for item in all_items:
                        c_id = item.get("channel_id")
                        m_id = item.get("message_id")
                        if c_id and m_id:
                            latest_per_channel[c_id] = m_id
                    protected_ids = set(latest_per_channel.values())

                    # 3. Keep the N most recent + channel markers
                    recent_ids = set(
                        item.get("message_id")
                        for item in all_items[-MAX_HISTORY:]
                        if item.get("message_id")
                    )
                    ids_to_keep = recent_ids.union(protected_ids)

                    new_history = {k: v for k, v in self.history.items() if k in ids_to_keep}
                    deleted_count = len(self.history) - len(new_history)
                    if deleted_count > 0:
                        self.log(f"History Cleanup: Removed {deleted_count} items. Kept {len(protected_ids)} channel markers.", "DEBUG")
                    self.history = new_history
                    data_snapshot = copy.deepcopy(self.history)

            await self.save_json_gw(self.history_path, data_snapshot)
        
        async def load_stats(self):
            default_stats = {
                "total_detected": 0, "total_joined": 0, "total_won": 0, 
                "total_filtered": 0, "total_captchas": 0, "total_scanned": 0, 
                "session_start": datetime.now().isoformat(), 
                "last_giveaway": None, "bot_stats": {}, "daily_stats": {},
                "channel_scan_timestamps": {}
            }
            self.stats = default_stats 

            if not os.path.exists(self.stats_path):
                return

            try:
                def _read():
                    with open(self.stats_path, "r", encoding="utf-8") as f:
                        return f.read().strip()
                content = await asyncio.get_running_loop().run_in_executor(None, _read)

                if not content: return

                try:
                    self.stats = json.loads(content)
                except json.JSONDecodeError:

                    try:
                        self.log("JSON corrupted detected. Using raw decoder...", "WARNING")
                        decoder = json.JSONDecoder()
                        self.stats, _ = decoder.raw_decode(content)
                        
                        self.log("JSON recovered successfully. Saving correction...", "SUCCESS")
                        await self.save_stats()
                        
                    except Exception as e:
                        self.log(f"JSON file is too corrupted (unrecoverable): {e}", "ERROR")
                        try:
                            def _rename(): os.rename(self.stats_path, self.stats_path + ".corrupted")
                            await asyncio.get_running_loop().run_in_executor(None, _rename)
                        except: pass

            except Exception as e:
                self.log(f"Error loading stats: {e}", "ERROR")

            for key, val in default_stats.items():
                if key not in self.stats:
                    self.stats[key] = val
        
        async def periodic_stat_saver(self):
            self.log("Starting periodic saving of statistics (60s)...", "DEBUG")
            while True:
                try:
                    await asyncio.sleep(60) 
                    await self.save_stats()
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    self.log(f"Error in periodic statistics saving: {e}", "ERROR")

        async def save_stats(self):
            async with self.stats_lock:
                data_snapshot = copy.deepcopy(self.stats)
                await self.save_json_gw(self.stats_path, data_snapshot)

        async def load_config_gw(self):
            config = await self.load_json_gw(self.config_path, self.default_config_gw)
            was_modified = False

            for key, value in self.default_config_gw.items():
                if key not in config: 
                    config[key] = value
                    was_modified = True
            
            lists_to_clean = ["monitored_bots", "excluded_channels", "excluded_servers"]
            
            for list_key in lists_to_clean:
                if list_key in config and isinstance(config[list_key], list):
                    original_list = config[list_key]
                    cleaned_list = list(set(original_list))
                    
                    if len(cleaned_list) != len(original_list):
                        self.log(f"Found duplicates in '{list_key}'. Cleaning {len(original_list)} -> {len(cleaned_list)}...", "WARNING")
                        config[list_key] = cleaned_list
                        was_modified = True

            default_blacklisted = set(DEFAULT_BLACKLISTED_BOTS)
            current_blacklisted = set(config.get("blacklisted_bot_ids", []))
            missing_blacklisted = default_blacklisted - current_blacklisted
            if missing_blacklisted:
                config["blacklisted_bot_ids"] = list(current_blacklisted | default_blacklisted)
                self.log(f"Added {len(missing_blacklisted)} hardcoded bot(s) to blacklist.", "DEBUG")
                was_modified = True

            default_blacklisted_names = set(n.lower() for n in DEFAULT_BLACKLISTED_BOT_NAMES)
            current_blacklisted_names = set(n.lower() for n in config.get("blacklisted_bot_names", []))
            missing_names = default_blacklisted_names - current_blacklisted_names
            if missing_names:
                config["blacklisted_bot_names"] = list(current_blacklisted_names | default_blacklisted_names)
                self.log(f"Added {len(missing_names)} hardcoded bot name(s) to blacklist.", "DEBUG")
                was_modified = True

            if config.get("flaresolverr_installed", False) and not os.path.exists(self.flaresolverr_exe):
                config["flaresolverr_installed"] = False
                self.log("FlareSolverr marked as installed but exe not found — resetting install state.", "WARNING")
                was_modified = True

            self.config = config
            self.excluded_servers_set = set(self.config.get("excluded_servers", []))

            if was_modified:
                await self.save_config_gw()
                self.log("Configuration file repaired and saved to disk.", "SUCCESS")
        
        async def save_config_gw(self):
            await self.save_json_gw(self.config_path, self.config)
            self.excluded_servers_set = set(self.config.get("excluded_servers", []))

        def get_fp_patterns_sync(self):
            """Synchronous access to cached FP patterns. Returns cached list or empty if not loaded."""
            return self.cached_fp_patterns if self.cached_fp_patterns else []

        async def load_fp_patterns(self, force_reload=False):
            if self.cached_fp_patterns and not force_reload:
                return self.cached_fp_patterns

            base_patterns = { (p.get("title"), p.get("author_name"), p.get("bot_id")): p for p in DEFAULT_FP_PATTERNS }
            user_patterns = []
            
            if os.path.exists(self.fp_patterns_path):
                try:
                    def _sync_load_fp():
                        with open(self.fp_patterns_path, "r", encoding="utf-8") as f:
                            return json.load(f)
                    user_patterns = await asyncio.get_running_loop().run_in_executor(None, _sync_load_fp)
                except (json.JSONDecodeError, IOError) as e:
                    print(f"[ERROR] Could not read user FP patterns file: {e}")
            
            for pattern in user_patterns:
                key = (pattern.get("title"), pattern.get("author_name"), pattern.get("bot_id"))
                base_patterns[key] = pattern
            
            self.cached_fp_patterns = list(base_patterns.values())
            return self.cached_fp_patterns

        async def save_fp_patterns(self, patterns_data):
            self.cached_fp_patterns = patterns_data
            def _write_file():
                try:
                    with open(self.fp_patterns_path, "w", encoding="utf-8") as f:
                        json.dump(patterns_data, f, indent=4)
                except IOError as e:
                    print(f"[ERROR] Could not write to FP patterns file: {e}")

            await asyncio.get_running_loop().run_in_executor(None, _write_file)

        async def record_joined_giveaway(self, message, embed, prize, client, entry_method="button"):
            try:
                history_key = str(message.id)
                
                button_labels = []
                components_data = []
                if message.components:
                    for row_children in gw_button_rows(message.components):
                        if row_children:
                            row_buttons = []
                            for child in row_children:
                                label = getattr(child, 'label', None)
                                emoji = getattr(child, 'emoji', None)
                                custom_id = getattr(child, 'custom_id', None)
                                style = getattr(child, 'style', None)
                                disabled = getattr(child, 'disabled', False)

                                if label:
                                    button_labels.append(str(label))
                                elif emoji:
                                    emoji_name = getattr(emoji, 'name', str(emoji))
                                    if emoji_name:
                                        button_labels.append(str(emoji_name))

                                emoji_data = None
                                if emoji:
                                    emoji_data = {
                                        "id": getattr(emoji, 'id', None),
                                        "name": getattr(emoji, 'name', None),
                                        "animated": getattr(emoji, 'animated', False),
                                    }
                                row_buttons.append({
                                    "label": label,
                                    "custom_id": str(custom_id) if custom_id else None,
                                    "style": int(style) if style else None,
                                    "emoji": emoji_data,
                                    "disabled": disabled,
                                })
                            if row_buttons:
                                components_data.append(row_buttons)

                reactions_data = []
                total_reaction_count = 0
                giveaway_bot_id = str(message.author.id)
                if message.reactions:
                    for reaction in message.reactions:
                        emoji = reaction.emoji
                        total_reaction_count += reaction.count
                        reactions_data.append({
                            "emoji_id": str(emoji.id) if hasattr(emoji, 'id') and emoji.id else None,
                            "emoji_name": emoji.name if hasattr(emoji, 'name') else str(emoji),
                            "animated": getattr(emoji, 'animated', False),
                            "count": reaction.count,
                            "me": reaction.me,
                            "bot_reacted": False,
                        })

                content_text = message.content if message.content else ""

                if history_key not in self.history:
                    self.history[history_key] = {
                        "message_id": str(message.id),
                        "channel_id": str(message.channel.id),
                        "guild_id": str(message.guild.id) if message.guild else None,
                        "bot_id": str(message.author.id),
                        "prize": prize,
                        "timestamp_first_joined": datetime.now().isoformat(),
                        "joined_accounts": [client.user.name],
                        "embed_data": embed.to_dict() if embed else None,
                        "message_content": content_text,
                        "button_labels": button_labels,
                        "components_data": components_data,
                        "reactions_data": reactions_data,
                        "total_reaction_count": total_reaction_count,
                    }
                    self.log(f"Recorded new joined giveaway to history: {message.id} | Account: {client.user.name}", "DEBUG")

                async def fetch_bot_reactions_gw(msg, bot_id, h_key):
                    try:
                        await asyncio.sleep(0)
                        entry = self.history.get(h_key)
                        if not entry or not entry.get("reactions_data"): return
                        for i, reaction in enumerate(msg.reactions):
                            async for user in reaction.users(limit=50):
                                if str(user.id) == bot_id:
                                    entry["reactions_data"][i]["bot_reacted"] = True
                                    break
                        await self.save_json_gw(self.history_path, self.history)
                    except Exception:
                        pass
                if reactions_data:
                    _create_task(fetch_bot_reactions_gw(message, giveaway_bot_id, history_key))
                else:
                    if client.user.name not in self.history[history_key].get("joined_accounts", []):
                        self.history[history_key].setdefault("joined_accounts", []).append(client.user.name)
                        self.log(f"Added account {client.user.name} to history for giveaway {message.id}", "DEBUG")
                    else:
                        self.log(f"Account {client.user.name} already in history for {message.id}. Skipping save.", "DEBUG")
                        pass 

                # --- Win Probability Calculation ---
                p_single, p_total, joined_count = None, None, 0
                participants = 0
                try:
                    joined_accounts = self.history.get(history_key, {}).get("joined_accounts", [])
                    joined_count = len(joined_accounts)
                    
                    gw_info = {}
                    try:
                        gw_info = self.extract_giveaway_info(embed, message)
                    except Exception as e:
                        self.log(f"Extraction error in record_joined: {e}", "ERROR")
                    
                    winners = gw_info.get("winners", 1)
                    participants = gw_info.get("participants", 0)
                    
                    if entry_method in ["reaction", "reaction_only"]:
                        if message.reactions:
                            for reaction in message.reactions:
                                if reaction.me:
                                    participants = max(0, reaction.count - 1)
                                    break
                    
                    if winners is None: winners = 1
                    if participants is None: participants = 0
                    
                    calc_participants = max(participants, 1)

                    p_single = (winners / calc_participants) * 100
                    
                    win_chance = winners / calc_participants
                    
                    if win_chance >= 1.0:
                        p_total = 100.0
                    else:
                        p_total = (1 - ((1 - win_chance) ** joined_count)) * 100
                    
                    p_single = min(p_single, 100.0)
                    p_total = min(p_total, 100.0)

                    log_msg = f"Probability to win: {p_single:.2f}% (x{joined_count} alts: {p_total:.2f}%) | Winners: {winners} | Part: {participants}"
                    self.log(f"{log_msg} | Msg: {message.id} | Account: {client.user.name}", "INFO")

                except Exception as e:
                    self.log(f"Failed to calculate win probability for giveaway {message.id} | Account: {client.user.name} | Error: {e}", "ERROR")
                    traceback.print_exc()

                await self.save_history()
                return p_single, p_total, joined_count, participants
            except Exception as e:
                self.log(f"Failed to record giveaway history for {message.id} | Account: {client.user.name} | Error: {e}", "ERROR")
                return None, None, 0, 0

        # --- LOGGING ---
        def log(self, message, level="INFO"):
            log_levels = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3, "SUCCESS": 4}
            current_log_level = self.config.get("log_level", "INFO")
            debug_mode = self.config.get("debug_mode", False)
            
            if level == "DEBUG" and not debug_mode: return
            if level != "DEBUG" and log_levels.get(level, 1) < log_levels.get(current_log_level, 1): return
            
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            log_entry = f"[{timestamp}] [{level}] {message}"
            
            def _write_to_file():
                with self.log_lock:
                    try:
                        if os.path.exists(self.log_path) and os.path.getsize(self.log_path) > 10 * 1024 * 1024:
                            with open(self.log_path, "w", encoding="utf-8") as f:
                                f.write(f"[{timestamp}] [INFO] Log rotated (Reached 10MB limit)\n")
                        
                        with open(self.log_path, "a", encoding="utf-8") as f:
                            f.write(log_entry + "\n")
                    except Exception as e:
                        print(f"Logging error: {str(e)}")

            _write_to_file()

        async def clear_giveaway_log(self):
            def _clear():
                try:
                    with open(self.log_path, "w", encoding="utf-8") as f: f.write("")
                except Exception as e: print(f"Error clearing giveaway log: {str(e)}")
            await asyncio.get_running_loop().run_in_executor(None, _clear)

        async def load_tokens(self):
            loaded = await self.load_json_gw(self.tokens_path)
            if not isinstance(loaded, dict):
                loaded = {}
            # Older versions stored the main account here; it is re-added live.
            had_main = any(isinstance(d, dict) and d.get("is_main") for d in loaded.values())
            self.tokens = {k: v for k, v in loaded.items() if isinstance(v, dict) and not v.get("is_main")}
            if had_main:
                await self.save_tokens()
            return self.tokens
        
        async def save_tokens(self):
            # The main account is re-added from the live session on every start;
            # never write its token to disk.
            data_snapshot = {
                name: copy.deepcopy(data) for name, data in self.tokens.items()
                if not data.get("is_main")
            }
            await self.save_json_gw(self.tokens_path, data_snapshot)
        
        async def load_bot_cache(self):
            self.bot_cache = await self.load_json_gw(self.bot_cache_path)
        
        async def save_bot_cache(self):
            data_snapshot = copy.deepcopy(self.bot_cache)
            await self.save_json_gw(self.bot_cache_path, data_snapshot)

        async def verify_token(self, token):
            headers = {"Authorization": token, "User-Agent": "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) discord/1.0.9015 Chrome/108.0.5359.215 Electron/22.3.2 Safari/537.36"}
            try:
                async with self.session.get("https://discord.com/api/v10/users/@me", headers=headers) as response:
                    if response.status == 200:
                        user_data = await response.json()
                        user_id = user_data.get("id")
                        avatar_hash = user_data.get("avatar")
                        avatar_url = f"https://cdn.discordapp.com/avatars/{user_id}/{avatar_hash}.png" if avatar_hash else "https://cdn.discordapp.com/embed/avatars/0.png"
                        username = user_data.get("username", "UnknownUser")
                        return True, username, avatar_url, user_id
                    else:
                        return False, f"Invalid (Status {response.status})", None, None
            except Exception as e:
                return False, f"Network Error ({e})", None, None

        async def add_token_to_storage(self, token):
            if token == self.bot.http.token:
                return "This is your main account token. It is added automatically."

            if not token:
                return "Token is empty."
            
            if any(data.get("token") == token for data in self.tokens.values()):
                return "This token is already added."
            is_valid, username_or_error, avatar_url, _ = await self.verify_token(token)
            
            if not is_valid:
                return f"Token verification failed: {username_or_error}"
            
            original_username = username_or_error
            username = original_username
            counter = 1
            while username in self.tokens:
                username = f"{original_username} ({counter})"
                counter += 1
            
            self.tokens[username] = {
                "token": token, 
                "valid": True, 
                "date_added": datetime.now().isoformat(),
                "avatar_url": avatar_url 
            }
            await self.save_tokens()
            
            self.log(f"Added and verified new token for: {username}", "SUCCESS")
            
            # If scanning is active, start this new client
            if self.config.get("enabled", False):
                await self.start_single_client(username, self.tokens[username])
            
            return f"Successfully added token for: {username}"

        async def sync_token_data(self):
            self.log("Syncing token data (Usernames & Avatars)...", "DEBUG")
            changes_made = False
            
            current_keys = list(self.tokens.keys())
            
            for stored_username in current_keys:
                data = self.tokens[stored_username]
                token = data.get("token")
                is_main = data.get("is_main", False)

                if not data.get("valid", True):
                    continue

                is_valid, discord_username, discord_avatar, _ = await self.verify_token(token)
                
                if is_valid:
                    if data.get("avatar_url") != discord_avatar:
                        self.tokens[stored_username]["avatar_url"] = discord_avatar
                        self.log(f"Updated avatar for {stored_username}", "DEBUG")
                        changes_made = True

                    if stored_username != discord_username and not is_main:
                        self.log(f"Username change detected: '{stored_username}' -> '{discord_username}'", "INFO")
                        
                        token_data = self.tokens[stored_username]
                        del self.tokens[stored_username]
                        self.tokens[discord_username] = token_data
                        
                        changes_made = True
                
                await asyncio.sleep(0.5)

            if changes_made:
                await self.save_tokens()
                await self.update_token_table_ui()
                await self.update_token_select_list()
                self.log("Token data synchronization complete. Saved changes.", "SUCCESS")
            else:
                self.log("Token data is up to date.", "DEBUG")

        async def import_tokens_from_nighty_config(self):
            added_count = 0
            skipped_count = 0
            failed_count = 0

            try:
                nighty_data = getConfigData()
                
                if not nighty_data:
                    return "The Nighty configuration could not be obtained (getConfigData returned empty)."

                logins = nighty_data.get("logins", {})
                if not logins:
                    return "No logins were found in the Nighty configuration."

                self.log(f"Starting import from Nighty Config ({len(logins)} found)", "INFO")

                for profile_name, login_data in logins.items():
                    token = login_data.get("token")
                    is_active_main = login_data.get("active", False)
                    if not token: continue

                    if is_active_main:
                        self.log(f"Import: Skipping active main account ({profile_name}).", "DEBUG")
                        continue

                    token_exists = False
                    for stored_user, stored_data in self.tokens.items():
                        if stored_data.get("token") == token:
                            token_exists = True
                            break
                    
                    if token_exists:
                        skipped_count += 1
                        continue

                    is_valid, username, avatar_url, _ = await self.verify_token(token)
                    
                    if is_valid:
                        final_username = username
                        counter = 1
                        while final_username in self.tokens:
                            final_username = f"{username} ({counter})"
                            counter += 1

                        self.tokens[final_username] = {
                            "token": token,
                            "valid": True,
                            "date_added": datetime.now().isoformat(),
                            "avatar_url": avatar_url,
                            "imported_from": "nighty_config"
                        }
                        added_count += 1
                        self.log(f"Imported new token from Nighty: {final_username}", "SUCCESS")

                        if self.config.get("enabled", False):
                             await self.start_single_client(final_username, self.tokens[final_username])
                    else:
                        self.log(f"Invalid token found in Nighty config ({profile_name}): {username}", "WARNING")
                        failed_count += 1
                
                if added_count > 0:
                    await self.save_tokens()
                
                return f"Importation completed: {added_count} added, {skipped_count} duplicates, {failed_count} invalid."

            except Exception as e:
                self.log(f"Error importing from nighty.config: {e}", "ERROR")
                traceback.print_exc()
                return f"Critical error while reading configuration: {str(e)}"

        async def remove_token_from_storage(self, username):
            if username in self.running_clients:
                client_data = self.running_clients.pop(username)
                task = client_data.get("task")
                client = client_data.get("client")
                
                if task and not task.done():
                    task.cancel()
                    try:
                        await task 
                    except asyncio.CancelledError:
                        pass
                    except Exception as e:
                        self.log(f"Error waiting for task cancellation {username}: {e}", "DEBUG")
                
                if client and not client.is_closed():
                    try:
                        await client.close()
                        self.log(f"Successfully stopped client for {username}.", "INFO")
                    except Exception as e:
                        self.log(f"Error closing client {username}: {e}", "ERROR")
            
            if username in self.tokens:
                del self.tokens[username]
                await self.save_tokens()
                self.log(f"Removed token for {username} from storage.", "INFO")
                return True
                
            return False

        # --- CLIENT MANAGEMENT ---
        async def start_all_clients(self):
            if self.running_clients: 
                self.log("start_all_clients called, but clients are already running. Forcing stop before restart.", "WARNING")
                await self.stop_all_clients()
                self.log("Forced stop complete. Proceeding with restart.", "INFO")

            self.log("Starting all clients...", "INFO")

            sem = asyncio.Semaphore(5)
            
            async def protected_start_gw(username, data):
                async with sem:
                    success = await self.start_single_client(username, data)
                    
                    if isinstance(success, tuple):
                        is_ok = success[0]
                    else:
                        is_ok = success
                    if is_ok:
                        await asyncio.sleep(0.5) 
                    return is_ok
            
            tasks = []
            for username, data in self.tokens.items():
                if data.get("valid", False):
                    tasks.append(protected_start_gw(username, data))

            results = await asyncio.gather(*tasks)

            active_count = sum(1 for r in results if r)

            self.log(f"All clients startup sequence finished.", "SUCCESS")
            self.startup_complete = True
            
            self.log(f"Successfully started {active_count} clients (Main + Alts).", "SUCCESS")
            self.push_all_ui()

            if hasattr(self.bot, '_giveaway_joiner_tab'):
                self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Joiner running", description=f"{active_count} account{'s' if active_count != 1 else ''} connected.")
            self.log("Waiting 3s for clients to report guilds...", "DEBUG")
            await asyncio.sleep(3)
            await self.update_server_list_from_all_clients()
            self.push_accounts()

        async def start_single_client(self, username, token_data):
            token = token_data.get("token")
            
            if hasattr(self.bot, "http") and hasattr(self.bot.http, "token") and str(token).strip() == str(self.bot.http.token).strip():
                self.log(f"Detected main bot token for {username}. Using active session.", "DEBUG")
                self.running_clients[username] = {"client": self.bot, "task": None, "is_main": True}
                return True
            
            if token_data.get("is_main", False):
                self.log(f"Attaching listener to main client, Account: {username}", "DEBUG")
                self.running_clients[username] = {"client": self.bot, "task": None} 
                return True
            
            alt_client = GiveawayAltClient(manager=self, chunk_guilds_at_startup=False, afk=True)
            
            async def client_runner():
                try:
                    self.log(f"Client {username} connecting (Persistent Session)", "INFO")
                    await alt_client.start(token)
                
                except discord.LoginFailure:
                    self.log(f"LOGIN FAILED, Account: {username}: Token is invalid or expired.", "ERROR")
                    _create_task(self.send_unified_webhook(
                        title="Token Login Failed",
                        description=f"**Account:** `{username}`\n**Error:** The token is improper or expired.",
                        color=0xED4245,
                        mention_type="token_fail"
                    ))
                    if username in self.tokens:
                        self.tokens[username]["valid"] = False
                        await self.save_tokens()
                        
                except Exception as e:
                    self.log(f"Client {username} crashed unexpectedly: {e}", "ERROR")
                
                finally:
                    if not alt_client.is_closed():
                        await alt_client.close()

            task = _create_task(client_runner())
            
            try:
                self.log(f"Waiting for client {username} to become ready...", "DEBUG")
                await asyncio.wait_for(alt_client.wait_until_ready(), timeout=15.0)
            except asyncio.TimeoutError:
                self.log(f"Client {username} is taking too long to get ready. Continuing anyway...", "WARNING")
            
            if not alt_client.user:
                self.log(f"Client {username} failed to initialize user object properly.", "ERROR")
            
            self.running_clients[username] = {"client": alt_client, "task": task}
            return True

        async def stop_all_clients(self):
            self.log("Stopping all clients (Shutdown Phase)...", "INFO")
            tasks_to_cancel = []
            clients_to_close = []

            for username, data in self.running_clients.items():
                if data.get("is_main", False) or data.get("client") == self.bot:
                    continue

                task = data.get("task")
                if task and not task.done():
                    task.cancel()
                    tasks_to_cancel.append(task)
                
                client = data.get("client")
                if client and not client.is_closed():
                    clients_to_close.append(client)

            if tasks_to_cancel:
                self.log(f"Waiting for {len(tasks_to_cancel)} background tasks to cancel...", "DEBUG")
                await asyncio.gather(*tasks_to_cancel, return_exceptions=True)
            
            if clients_to_close:
                self.log(f"Closing {len(clients_to_close)} alt client connections...", "DEBUG")
                close_routines = [client.close() for client in clients_to_close]
                await asyncio.gather(*close_routines, return_exceptions=True)
            
            self.running_clients.clear()
            if not self._shutting_down:
                self.push_all_ui()
            
            self.log("All clients stopped and memory cleared.", "SUCCESS")

        async def shutdown_gw(self):
            self._shutting_down = True
            self.log("Manager shutting down...", "WARNING")

            # Save queue items to pending_joins before draining
            saved_from_queue = 0
            if self.join_queue:
                while not self.join_queue.empty():
                    try:
                        task_data = self.join_queue.get_nowait()
                        message = task_data.get("message")
                        client = task_data.get("client")
                        if message and client and getattr(client, 'user', None):
                            join_key = f"{message.id}_{client.user.id}"
                            if join_key not in self.pending_joins:
                                self.pending_joins[join_key] = {
                                    "message_id": str(message.id),
                                    "channel_id": str(message.channel.id),
                                    "client_id": str(client.user.id),
                                    "end_ts": task_data.get("end_ts"),
                                    "target_wait_ts": datetime.now().timestamp() + 5,
                                    "prize": task_data.get("prize", "Unknown")
                                }
                                saved_from_queue += 1
                    except Exception:
                        break

            if saved_from_queue > 0:
                self.log(f"Saved {saved_from_queue} pending joins from queue for resume.", "INFO")

            if self.pending_joins:
                try:
                    await self.save_pending_joins()
                except Exception:
                    pass

            # Clear processing set
            self.processing_giveaways.clear()
            
            if self.stat_saver_task and not self.stat_saver_task.done():
                self.stat_saver_task.cancel()
            if self.join_worker_task and not self.join_worker_task.done():
                self.join_worker_task.cancel()
            if self.auto_scan_task and not self.auto_scan_task.done():
                self.auto_scan_task.cancel()
            if self.is_ready:
                self.is_ready.clear()
            await self.stop_all_clients()
            if self.session and not self.session.closed:
                await self.session.close()
            
            self.log("Manager shutdown complete.", "SUCCESS")

        def refresh_ui_text(self):
            self.schedule_dashboard_push()

        # --- STATS ---
        async def update_stats(self, event_type, bot_id=None, prize=None):
            async with self.stats_lock:
                today = datetime.now().strftime("%Y-%m-%d")
                
                if today not in self.stats["daily_stats"]:
                    self.stats["daily_stats"][today] = {"detected": 0, "joined": 0, "won": 0, "filtered": 0, "captchas": 0}
                
                if event_type == "detected":
                    self.stats["total_detected"] += 1
                    self.stats["daily_stats"][today]["detected"] += 1
                elif event_type == "joined":
                    self.stats["total_joined"] += 1
                    self.stats["daily_stats"][today]["joined"] += 1
                    self.stats["last_giveaway"] = datetime.now().isoformat()
                elif event_type == "won":
                    self.stats["total_won"] += 1
                    self.stats["daily_stats"][today]["won"] += 1
                elif event_type == "filtered":
                    self.stats["total_filtered"] += 1
                    self.stats["daily_stats"][today]["filtered"] += 1
                elif event_type == "captcha":
                    self.stats["total_captchas"] += 1
                    if "captchas" not in self.stats["daily_stats"][today]:
                         self.stats["daily_stats"][today]["captchas"] = 0
                    self.stats["daily_stats"][today]["captchas"] += 1
                
                if bot_id:
                    if bot_id not in self.stats["bot_stats"]:
                        self.stats["bot_stats"][bot_id] = {"detected": 0, "joined": 0, "won": 0}
                    if event_type in ["detected", "joined", "won"]:
                        self.stats["bot_stats"][bot_id][event_type] += 1

            self.refresh_ui_text()

        # --- GIVEAWAY DETECTION ---
        def extract_prize_from_embed(self, embed, client, message):
            if not embed: return ""
            detected_prize = ""

            if message and str(message.author.id) == self.KNOWN_BOT_IDS["CARL_BOT"]:
                if embed.title:
                    self.log(f"Prize detected in title (Carl-bot): {embed.title} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                    return self.sanitize_text(embed.title)

            if embed.description:
                description = embed.description
                for pattern in self.prize_patterns:
                    match = pattern.search(description)
                    if match:
                        prize_text = match.group(1).strip()
                        prize_text = self.mention_regex.sub('', prize_text) 
                        prize_text = self.emoji_regex.sub('', prize_text)
                        prize_text = prize_text.strip()
                        if prize_text:
                            detected_prize = prize_text
                            self.log(f"Prize detected in description: {detected_prize} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                            break
            
            if not detected_prize and hasattr(embed, 'fields') and embed.fields:
                for field in embed.fields:
                    try:
                        field_name = str(field.name or '').lower()
                        field_value = str(self._safe_field_val(field, ''))
                        if any(keyword in field_name for keyword in ['prize', 'premio', 'reward', 'recompensa']):
                            prize_text = re.sub(r'\*\*(.+?)\*\*', r'\1', field_value)
                            prize_text = re.sub(r'<[@#&!]\d+>', '', prize_text)
                            prize_text = re.sub(r'<:\w+:\d+>', '', prize_text)
                            prize_text = prize_text.strip()
                            if prize_text:
                                detected_prize = prize_text
                                self.log(f"Prize detected in field '{field_name}': {detected_prize} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                                break
                    except Exception as e:
                        self.log(f"Error processing embed field for prize: {e} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
            
            if not detected_prize and embed.title:
                title_lower = embed.title.lower()
                generic_titles = ['giveaway', 'sorteo', 'giveaway ended', 'sorteo terminado']
                if not any(generic in title_lower for generic in generic_titles):
                    detected_prize = embed.title
                    self.log(f"Prize detected in title: {detected_prize} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
            
            if not detected_prize and embed.description:
                lines = embed.description.split('\n')
                for line in lines:
                    line = line.strip()
                    if line and len(line) > 3 and len(line) < 100:
                        if not re.match(r'^[\U0001F389\U0001F381\U0001F3C6\U0001F48E\u2B50\U0001F38A\s]*$', line) and not re.search(r'<t:\d+:[RFfDdTt]>', line):
                            clean_line = re.sub(r'<[@#&!]\d+>', '', line)
                            clean_line = re.sub(r'<:\w+:\d+>', '', clean_line)
                            clean_line = clean_line.strip()
                            if clean_line and len(clean_line) > 3:
                                detected_prize = clean_line[:50]
                                self.log(f"Prize detected from description line (last resort): {detected_prize} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                                break
            
            # Final Prize Cleaning
            if detected_prize:
                junk_phrases = [
                    "click a", "click para", "reacciona", "buena suerte", "good luck", 
                    "ends in", "termina en", "hosted by", "organizado por", 
                    "entries", "participantes", "winners:", "ganadores:"
                ]
                for phrase in junk_phrases:
                    if phrase in detected_prize.lower():
                        detected_prize = detected_prize.lower().split(phrase)[0].strip()

            # Titles like "Sorteo de Nitro" / "Giveaway: Nitro" still carry the prize
            if not self.sanitize_text(detected_prize) and embed.title:
                stripped = self.GIVEAWAY_WORD_RE.sub("", embed.title)
                stripped = re.sub(r"^[\s:\-–—|\U0001F389\U0001F381\u2728]*(?:de|of|for|para)?\s*", "", stripped, flags=re.IGNORECASE)
                stripped = re.sub(r"[\s:\-–—|\U0001F389\U0001F381\u2728]+$", "", stripped)
                detected_prize = stripped or embed.title
            
            return self.sanitize_text(detected_prize)

        # --- CONSTANTS AND INDICATORS ---
        DENIAL_KEYWORDS = ["entry denied", "access denied", "requirements", "missing role", "not enough messages", "required to send", "must be in server", "account age", "dénié", "requisitos", "faltan mensajes", "no cumples", "debe tener", "debes tener", "rol necesario", "needed", "must have", "role required"]
        CAPTCHA_KEYWORDS = ["verify", "verification", "captcha", "not a bot", "verificar"]

        # Detection signals. Everything is word-bounded so "gift" no longer
        # matches "gifts", "drop" no longer matches "dropdown", etc.
        GIVEAWAY_WORD_RE = re.compile(
            r"(?<![a-z])(give ?aways?|gw|sorteos?|raffles?|çekiliş|concours|gewinnspiel|verlosung|sorteio|"
            r"estrazione|lotter(?:y|ies)|giveaway)(?![a-z])",
            re.IGNORECASE,
        )
        DROP_RE = re.compile(
            r"(?<![a-z])(drop(?:ped)?|airdrop|quick ?drop|first (?:one |person )?to (?:click|claim|react|grab)|"
            r"fastest (?:to|wins|finger))(?![a-z])",
            re.IGNORECASE,
        )
        WINNERS_RE = re.compile(
            r"(?:winners?|ganadores?|gagnants?|gewinner|kazanan(?:lar)?|vincitori|vencedores?)\s*[:：]?\s*\**\s*\d+"
            r"|\d+\s*\**\s*(?:winners?|ganadores?|gagnants?|gewinner)",
            re.IGNORECASE,
        )
        HOST_RE = re.compile(
            r"(?:hosted|organi[sz]ed|sponsored|created|started)\s+by|(?<![a-z])host\s*[:：]|organizado por|"
            r"organisé par|veranstaltet von|criado por|tarafından",
            re.IGNORECASE,
        )
        ENTRIES_RE = re.compile(r"(?<![a-z])(entries|entrants|participants|participantes|teilnehmer|katılımcı)(?![a-z])", re.IGNORECASE)
        REACT_RE = re.compile(
            r"react(?:ing)?\s+(?:with|to|on|below)|reacciona(?:r)?\s+(?:con|al)|réagi[sr]|reagiere|reagisci|"
            r"(?:click|press|tap)\s+(?:the\s+|on\s+the\s+)?(?:\U0001F389|\U0001F381)|(?:\U0001F389|\U0001F381)\s*(?:to|para|pour|um)\s+"
            r"(?:enter|join|participate|participar|participer|teilzunehmen)",
            re.IGNORECASE,
        )
        RELATIVE_END_RE = re.compile(
            r"(?:ends?|ending|termina|finaliza|endet)\s*(?:in|en|:)?\s*\**\s*\d+\s*(?:s|sec|seconds?|m|min|minutes?|h|hrs?|hours?|d|days?|w|weeks?)(?![a-z])",
            re.IGNORECASE,
        )
        PRIZE_RE = re.compile(r"(?<![a-z])(prize|premio|prix|preis|ödül|reward|recompensa|award)\s*[:：]", re.IGNORECASE)
        NEGATIVE_RE = re.compile(
            r"(?<![a-z])(level(?:ed)? up|reached level|rank card|leaderboard|welcome to|has joined|has left|"
            r"member (?:joined|left)|was banned|was kicked|was muted|timed out|warned|moderation|audit log|"
            r"daily (?:reward|coins)|placed in your wallet|balance|inventory|poll|vote for|bump|"
            r"boosted the server|thanks for boosting|verify yourself|ticket (?:created|closed)|invited by|"
            r"uploaded a new video|is now live|new post)(?![a-z])",
            re.IGNORECASE,
        )
        WIN_ANNOUNCE_RE = re.compile(
            r"congrat(?:ulation)?s|(?<![a-z])has won(?![a-z])|(?<![a-z])won the(?![a-z])|(?<![a-z])winners?\s*(?:is|are|:)\s*\**\s*<@|"
            r"new winner|rerolled|(?<![a-z])ganó(?![a-z])|ha ganado|félicitations",
            re.IGNORECASE,
        )
        KNOWN_GIVEAWAY_BOTS = {
            "294882584201003009",  # GiveawayBot
            "530082442967646230",  # Giveaway Boat
            "720351927581278219",  # Invite Tracker
            "235148962103951360",  # Carl-bot
            "155149108183695360",  # Dyno
        }
        DETECTION_THRESHOLD = 4.5

        def matches_fp_pattern(self, embed, message, client):
            """True when the embed matches a saved false-positive pattern (gw add)."""
            try:
                patterns = self.get_fp_patterns_sync()
                if not patterns:
                    return False
                inc_title = (embed.title or "").lower().strip()
                if not inc_title and embed.description:
                    inc_title = embed.description.split('\n')[0].lower().strip()[:80]
                inc_author = (embed.author.name or "").lower().strip() if embed.author else ""
                inc_footer = (embed.footer.text or "").lower().strip() if embed.footer else ""
                inc_bot_id = str(message.author.id)
                inc_msg_content = (message.content or "").lower()
                inc_desc_content = (embed.description or "").lower()

                inc_buttons = [
                    (b["label"] or b["emoji"]).lower()
                    for b in gw_collect_buttons(getattr(message, "components", None))
                    if (b["label"] or b["emoji"])
                ]

                def normalize_text(text):
                    if not text: return ""
                    return re.sub(r'\d+', '{{#}}', text.lower().strip())

                inc_title_norm = normalize_text(inc_title)
                inc_author_norm = normalize_text(inc_author)
                inc_footer_norm = normalize_text(inc_footer)
                inc_msg_content_norm = normalize_text(inc_msg_content)
                inc_desc_content_norm = normalize_text(inc_desc_content)
                inc_full_text_norm = inc_msg_content_norm + " " + inc_desc_content_norm
                inc_fields_norm = [normalize_text(f.name) for f in embed.fields] if embed.fields else []
                inc_btns_norm = [normalize_text(b) for b in inc_buttons]

                for pattern in patterns:
                    p_bot_id = str(pattern.get("bot_id") or "")
                    if p_bot_id and p_bot_id != inc_bot_id:
                        continue

                    p_title = normalize_text(pattern.get("title"))
                    p_author = normalize_text(pattern.get("author_name"))
                    p_footer = normalize_text(pattern.get("footer_text"))
                    p_content = normalize_text(pattern.get("content_match"))
                    p_desc = normalize_text(pattern.get("description_match"))
                    p_field_names = pattern.get("field_names", []) or []
                    p_btns = pattern.get("buttons_list", []) or []
                    p_btn_single = (pattern.get("button_match") or "").lower().strip()
                    forbidden_btns = set(p_btns)
                    if p_btn_single:
                        forbidden_btns.add(p_btn_single)

                    score = 0
                    max_score = 0
                    matched_strong = 0
                    matched_text = 0

                    if p_footer:
                        max_score += 1
                        if p_footer in inc_footer_norm:
                            score += 1; matched_strong += 1
                    if forbidden_btns:
                        max_score += 1
                        if any(b in forbidden_btns for b in inc_buttons) or any(b in forbidden_btns for b in inc_btns_norm):
                            score += 1; matched_strong += 1
                    if p_field_names:
                        max_score += len(p_field_names)
                        match_count = sum(1 for p_f in p_field_names if p_f in inc_fields_norm)
                        score += match_count
                        if match_count:
                            matched_strong += 1
                    if p_content:
                        max_score += 1
                        if p_content in inc_msg_content_norm:
                            score += 1; matched_text += 1
                        elif p_content in inc_full_text_norm:
                            score += 0.5; matched_text += 0.5
                    if p_desc:
                        max_score += 1
                        if p_desc in inc_desc_content_norm:
                            score += 1; matched_text += 1

                    strong_id = matched_strong >= 1 or matched_text >= 1
                    if p_title:
                        if not strong_id: max_score += 1
                        if p_title in inc_title_norm:
                            score += 1 if not strong_id else 0.5
                    if p_author:
                        if not strong_id: max_score += 1
                        if p_author == inc_author_norm:
                            score += 1 if not strong_id else 0.5

                    if max_score > 0 and score / max_score >= (0.50 if strong_id else 0.60):
                        guild_label = f"{message.guild.name} ({message.guild.id})" if message.guild else "DM"
                        detail = " | ".join(x for x in (
                            f"Title: '{p_title}'" if p_title else "",
                            f"Author: '{p_author}'" if p_author else "",
                            f"Footer: '{p_footer}'" if p_footer else "",
                            f"Desc: '{p_desc[:40]}'" if p_desc else "",
                        ) if x)
                        self.log(f"Embed skipped by FP pattern ({score / max_score:.0%}) | Bot: {p_bot_id or 'any'} | Server: {guild_label} | {detail} | Account: {client.user.name}", "INFO")
                        _create_task(self.update_stats("filtered", p_bot_id or inc_bot_id))
                        return True
            except Exception as e:
                self.log(f"Error checking False Positive patterns: {e} | Account: {client.user.name}", "ERROR")
            return False

        def is_giveaway_embed(self, embed, message, client, raw_components=None):
            """
            Returns (is_giveaway, confidence 0-1, prize).

            A message only counts as a giveaway when it has BOTH
              - a way to join: an enabled join/enter button, a "react to enter"
                instruction (or the giveaway emoji already on it), or a giveaway link; and
              - giveaway structure: the word giveaway (any language), a future end
                time, a winner count, or a drop with a claim button;
            and the weighted signal score reaches DETECTION_THRESHOLD.
            Finished giveaways, winner announcements, link previews and saved
            false-positive patterns are rejected outright.
            """
            if not embed:
                return False, 0.0, ""
            account = client.user.name if getattr(client, "user", None) else "?"

            # Link previews (YouTube, Twitter, images...) are never giveaways
            embed_type = str(getattr(embed, "type", None) or "rich").lower()
            if embed_type not in ("rich", "embedtype.rich"):
                return False, 0.0, ""

            try:
                flags = getattr(embed, "flags", None)
                flags_val = int(getattr(flags, "value", flags) or 0) if flags is not None else 0
                if flags_val & 64:
                    return False, 0.0, ""
            except Exception:
                pass

            if self.matches_fp_pattern(embed, message, client):
                return False, 0.0, ""

            try:
                info = self.extract_giveaway_info(embed, message, raw_components)
            except Exception as e:
                self.log(f"Error extracting info in detection: {e}", "DEBUG")
                info = {}
            if info.get("ended"):
                self.log(f"Ignored finished giveaway | Message ID: {message.id} | Account: {account}", "DEBUG")
                return False, 0.0, ""

            title = embed.title or ""
            author = (embed.author.name or "") if embed.author else ""
            footer = (embed.footer.text or "") if embed.footer else ""
            fields_text = "\n".join(
                f"{self._safe_field_name(f)}\n{self._safe_field_val(f)}" for f in (embed.fields or [])
            )
            content = message.content or ""
            full = f"{title}\n{author}\n{embed.description or ''}\n{fields_text}\n{footer}\n{content}"

            components = raw_components if raw_components is not None else getattr(message, "components", None)
            all_buttons = gw_collect_buttons(components)
            is_drop_text = bool(self.DROP_RE.search(full))
            join_btn, join_score = gw_find_join_button(components, allow_claim=is_drop_text)
            embed_url = str(getattr(embed, "url", "") or "")
            link_join = (
                any("giveaway" in (b.get("url") or "").lower() for b in all_buttons)
                or "dyno.gg/giveaway" in embed_url.lower()
                or "dyno.gg/giveaway" in full.lower()
            )
            gw_reaction = any(str(r.emoji) in GW_JOIN_EMOJIS for r in (getattr(message, "reactions", None) or []))
            react_instruction = bool(self.REACT_RE.search(full))
            has_word = bool(self.GIVEAWAY_WORD_RE.search(full))
            has_winners = bool(self.WINNERS_RE.search(full))
            has_end = bool(info.get("end_ts"))

            if self.WIN_ANNOUNCE_RE.search(full) and not (join_btn and has_end):
                self.log(f"Ignored winner/result announcement | Message ID: {message.id} | Account: {account}", "DEBUG")
                return False, 0.0, ""

            score = 0.0
            signals = []

            def add(points, label):
                nonlocal score
                score += points
                signals.append(f"{label}{points:+g}")

            if has_word: add(3, "word")
            if is_drop_text and join_btn: add(2, "drop")
            if has_end: add(2, "end-time")
            elif self.RELATIVE_END_RE.search(full): add(1.5, "ends-in")
            if has_winners: add(1.5, "winners")
            if self.HOST_RE.search(full): add(1, "host")
            if self.ENTRIES_RE.search(full): add(0.5, "entries")
            if self.PRIZE_RE.search(full): add(1, "prize")
            if join_btn: add(2.5 if join_score >= 3 else 2, "join-button")
            if react_instruction: add(1.5, "react-to-enter")
            if gw_reaction: add(1, "gw-reaction")
            if link_join: add(1, "giveaway-link")
            if str(message.author.id) in self.KNOWN_GIVEAWAY_BOTS: add(1, "known-bot")

            channel_name = (getattr(message.channel, "name", "") or "").lower()
            if re.search(r"giveaway|drop|sorteo|raffle|prize|event|(?<![a-z])gw(?![a-z])", channel_name):
                add(0.5, "gw-channel")
            elif re.search(r"command|cmd|spam|general|chat|log|welcome|level|rank|bot", channel_name):
                add(-0.5, "chat-channel")
            if not has_word and self.NEGATIVE_RE.search(full):
                add(-3, "non-giveaway-topic")

            has_join = bool(join_btn) or react_instruction or link_join or (gw_reaction and (has_word or has_end))
            has_structure = has_word or has_end or has_winners or (is_drop_text and bool(join_btn))
            is_giveaway = has_join and has_structure and score >= self.DETECTION_THRESHOLD
            confidence = max(0.0, min(1.0, score / 7.0))

            prize = self.extract_prize_from_embed(embed, client, message) if is_giveaway else ""
            self.log(
                f"Detection {'MATCH' if is_giveaway else 'skip'} | score {score:.1f} ({', '.join(signals) or 'none'}) | "
                f"join={has_join} structure={has_structure} | Message ID: {message.id} | Account: {account}",
                "DEBUG",
            )
            return is_giveaway, confidence, prize

        def passes_blacklist_filter(self, prize_text):
            if not prize_text: return True
            prize_lower = prize_text.lower()
            for keyword in self.config["blacklist_keywords"]:
                if keyword.lower() in prize_lower:
                    self.log(f"Giveaway filtered by blacklist keyword: {keyword}", "INFO")
                    return False
            return True

        # --- TICKET PANEL DETECTION ---
        def is_ticket_panel_embed(self, embed, message, client):
            if not embed: return False, 0.0
            confidence = 0.0
            title = (embed.title or "").lower()
            description = (embed.description or "").lower()
            footer_text = (embed.footer.text or "").lower() if embed.footer else ""
            author_name = (embed.author.name or "").lower() if embed.author else ""
            full_text = f"{title} {description} {footer_text} {author_name}"

            strong_keywords = ["create ticket", "open ticket", "ticket tool", "tickety", "create a ticket", "open a support ticket", "contact us", "tickets"]
            for keyword in strong_keywords:
                if keyword in full_text:
                    confidence += 0.6
                    self.log(f"Ticket Panel: Strong keyword '{keyword}' found. | Account: {client.user.name}", "DEBUG")
                    break
            
            medium_keywords = ["ticket", "support", "soporte", "contact", "technical support", "consultation"]
            if confidence < 0.5:
                for keyword in medium_keywords:
                    if keyword in full_text:
                        confidence += 0.3
                        self.log(f"Ticket Panel: Medium keyword '{keyword}' found. | Account: {client.user.name}", "DEBUG")
                        break
            
            has_components = message.components and len(message.components) > 0
            if has_components and confidence > 0.0:
                self.log(f"Ticket Panel: Has components and text match. Boosting confidence. | Account: {client.user.name}", "DEBUG")
                confidence += 0.5
            elif has_components and (title or description):
                component_text = ""
                try:
                    for row in message.components:
                        if hasattr(row, 'children'):
                            for comp in row.children:
                                if hasattr(comp, 'label') and comp.label: component_text += comp.label.lower() + " "
                                if hasattr(comp, 'options') and comp.options:
                                    for opt in comp.options:
                                        if hasattr(opt, 'label') and opt.label: component_text += opt.label.lower() + " "
                                        if hasattr(opt, 'description') and opt.description: component_text += opt.description.lower() + " "
                except Exception as e:
                    self.log(f"Ticket Panel: Error parsing component text: {e}", "DEBUG")
                
                component_keywords = ["support", "purchase", "hwid", "reseller", "apply", "consultation", "tech", "pre-sale", "giveaway"]
                for keyword in component_keywords:
                    if keyword in component_text:
                        confidence += 0.4
                        self.log(f"Ticket Panel: Component keyword '{keyword}' found. | Account: {client.user.name}", "DEBUG")
                        break

            if "tickettool.xyz" in footer_text or "tickety.top" in footer_text:
                confidence += 0.3
                self.log(f"Ticket Panel: Known footer text found. | Account: {client.user.name}", "DEBUG")

            is_panel = confidence >= 0.5
            self.log(f"Ticket Panel Detection - Confidence: {confidence:.2f}, Is Panel: {is_panel} | Account: {client.user.name}", "DEBUG")
            return is_panel, confidence

        async def find_and_click_weighted_ticket(self, target_channel_id, prize, message, client):
            KEYWORD_WEIGHTS = {
                "claim": 10, "prize": 10, "reclamar": 10, "premio": 10, "won": 9, "ganaste": 9,
                "support": 5, "soporte": 5, "general": 4, "open": 3, "create": 3, "ticket": 2,
                "purchase": 1, "comprar": 1, "hwid": 1, "license": 1,
                "report": -5, "ban": -5, "appeal": -5, "close": -10
            }
            try:
                channel = await client.fetch_channel(int(target_channel_id))
                if not channel:
                    self.log(f"Weighted Ticket: Could not find channel {target_channel_id}", "ERROR")
                    return "manual_required", None
            except Exception as e:
                self.log(f"Weighted Ticket: Error fetching channel {target_channel_id}: {e}", "ERROR")
                return "manual_required", None

            panel_message_data = None
            clickable_options = []
            
            try:
                self.log(f"Weighted Ticket: Scanning history in #{channel.name}... | Account: {client.user.name}", "DEBUG")
                async for msg_stub in channel.history(limit=25):
                    if not msg_stub.author.bot: continue
                    try:
                        # Use the specific client's HTTP methods
                        msg_data = await client.http.get_message(channel.id, msg_stub.id)
                    except Exception as http_e:
                        self.log(f"Weighted Ticket: Could not http_get msg {msg_stub.id}: {http_e} | Account: {client.user.name}", "DEBUG")
                        continue
                    
                    if "components" in msg_data and msg_data["components"]:
                        panel_message_data = msg_data
                        self.log(f"Weighted Ticket: Found panel message {panel_message_data['id']} | Account: {client.user.name}", "DEBUG")
                        break
                
                if not panel_message_data:
                    self.log(f"Weighted Ticket: Could not find a panel message with components in #{channel.name}", "ERROR")
                    return "manual_required", None

                msg_id_str = str(panel_message_data["id"])
                app_id_str = str(panel_message_data["author"]["id"])
                
                for row_data in panel_message_data["components"]:
                    if "components" not in row_data: continue
                    for comp_data in row_data["components"]:
                        comp_type = comp_data.get('type', 0)
                        custom_id = comp_data.get('custom_id', None)
                        if not custom_id: continue
                        if comp_type == 2: # Button
                            label = comp_data.get('label', '').lower()
                            clickable_options.append({"type": "button", "text": label, "action_data": {"component_type": 2, "custom_id": custom_id}})
                        elif comp_type == 3: # Select Dropdown
                            placeholder = comp_data.get('placeholder', '').lower()
                            for opt in comp_data.get('options', []):
                                opt_label = opt.get('label', '').lower()
                                opt_desc = opt.get('description', '').lower()
                                opt_value = opt.get('value', None)
                                if not opt_value: continue
                                clickable_options.append({"type": "dropdown_option", "text": f"{placeholder} {opt_label} {opt_desc}", "action_data": {"component_type": 3, "custom_id": custom_id, "values": [opt_value]}})

                if not clickable_options:
                    self.log(f"Weighted Ticket: Panel message found, but no clickable options (buttons/menus). | Account: {client.user.name}", "WARNING")
                    return "manual_required", None
                
                if len(clickable_options) == 1:
                    self.log(f"Weighted Ticket: Only one option found. Clicking it. | Account: {client.user.name}", "INFO")
                    best_option = clickable_options[0]
                else:
                    self.log(f"Weighted Ticket: {len(clickable_options)} options found. Calculating scores... | Account: {client.user.name}", "DEBUG")
                    best_score = -float('inf')
                    best_option = None
                    for option in clickable_options:
                        current_score = 0
                        option_text = option["text"]
                        for keyword, weight in KEYWORD_WEIGHTS.items():
                            if keyword in option_text: current_score += weight
                        self.log(f"Weighted Ticket: Option '{option_text[:50]}' scored {current_score}", "DEBUG")
                        if current_score > best_score:
                            best_score = current_score
                            best_option = option
                    
                    if best_score <= 0:
                        self.log(f"Weighted Ticket: No option scored > 0. Requiring manual join. | Account: {client.user.name}", "WARNING")
                        return "manual_required", None
                    self.log(f"Weighted Ticket: Best option found: '{best_option['text']}' (Score: {best_score}) | Account: {client.user.name}", "SUCCESS")

                if not client.ws or not client.ws.session_id:
                    self.log(f"Weighted Ticket: FAILED. WebSocket session not ready/None. | Account: {client.user.name}", "ERROR")
                    return "click_failed", None
                
                real_session_id = client.ws.session_id
                interaction_data = {"type": 3, "channel_id": str(channel.id), "message_id": msg_id_str, "session_id": real_session_id, "application_id": app_id_str, "guild_id": str(channel.guild.id) if channel.guild else None, "data": best_option["action_data"]}

                def check_ticket_reply(msg):
                    try:
                        if msg.author.id != int(app_id_str): return False
                        if msg.channel.id != channel.id: return False
                        if not (hasattr(msg, 'flags') and msg.flags): return False
                        flags_int = msg.flags.value if hasattr(msg.flags, 'value') else msg.flags
                        if not (isinstance(flags_int, int) and (flags_int & 64)): return False
                        content = msg.content.lower()
                        embed_desc = msg.embeds[0].description.lower() if msg.embeds and msg.embeds[0].description else ""
                        if ("ticket created" in content or "ticket created" in embed_desc or self.channel_mention_regex.search(content) or self.channel_mention_regex.search(embed_desc) or "ticket limit reached" in content or "you already have" in content):
                            self.log("Weighted Ticket: Ephemeral reply detected.", "DEBUG")
                            return True
                        return False
                    except Exception: return False

                # Use the specific client's loop and wait_for
                new_message_task = _create_task(client.wait_for("message", check=check_ticket_reply, timeout=10.0))
                edited_message_task = _create_task(client.wait_for("message_edit", check=lambda before, after: check_ticket_reply(after), timeout=10.0))

                click_success = False
                route = Route("POST", "/interactions")

                try:
                    await client.http.request(route, json=interaction_data)
                    
                    self.log(f"Weighted Ticket: Interaction sent successfully. | Account: {client.user.name}", "SUCCESS")
                    click_success = True

                except discord.HTTPException as e:
                    self.log(f"Weighted Ticket: API Error {e.status} - {e.text} | Account: {client.user.name}", "ERROR")
                    if not new_message_task.done(): new_message_task.cancel()
                    if not edited_message_task.done(): edited_message_task.cancel()
                    return "click_failed", None

                except Exception as e:
                    self.log(f"Weighted Ticket: Connection Error: {e} | Account: {client.user.name}", "ERROR")
                    if not new_message_task.done(): new_message_task.cancel()
                    if not edited_message_task.done(): edited_message_task.cancel()
                    return "click_failed", None
                
                if click_success:
                    try:
                        done, pending = await asyncio.wait([new_message_task, edited_message_task], return_when=asyncio.FIRST_COMPLETED)
                        reply_message = None
                        if done:
                            result = done.pop().result()
                            reply_message = result[1] if isinstance(result, tuple) else result
                        for task in pending: task.cancel()

                        if reply_message:
                            content = reply_message.content.lower()
                            embed_desc = reply_message.embeds[0].description.lower() if reply_message.embeds and reply_message.embeds[0].description else ""
                            if "ticket limit reached" in content or "you already have" in content:
                                self.log(f"Weighted Ticket: Detected 'Ticket limit reached' reply. | Account: {client.user.name}", "WARNING")
                                return "limit_reached", None
                            
                            new_ticket_id = self.parse_channel_link(reply_message.content)
                            if not new_ticket_id and reply_message.embeds and reply_message.embeds[0].description:
                                 new_ticket_id = self.parse_channel_link(reply_message.embeds[0].description)
                            
                            if new_ticket_id:
                                self.log(f"Weighted Ticket: Successfully parsed new ticket channel: <#{new_ticket_id}> | Account: {client.user.name}", "SUCCESS")
                                return "success", new_ticket_id
                            else:
                                self.log(f"Weighted Ticket: Caught reply, but couldn't parse ticket ID. | Account: {client.user.name}", "WARNING")
                                return "success", None
                        else:
                            self.log(f"Weighted Ticket: Click succeeded, no ephemeral reply caught (Timeout). | Account: {client.user.name}", "DEBUG")
                            return "success", None 
                    
                    except (asyncio.TimeoutError, asyncio.CancelledError):
                        self.log(f"Weighted Ticket: Listener timed out waiting for reply. | Account: {client.user.name}", "DEBUG")
                        return "success", None
                    except Exception as e:
                        self.log(f"Weighted Ticket: Error processing listener reply: {e} | Account: {client.user.name}", "ERROR")
                        return "success", None
                return "click_failed", None
            except Exception as e:
                self.log(f"Weighted Ticket: Unhandled error: {e} | Account: {client.user.name}", "ERROR")
                traceback.print_exc()
                return "click_failed", None

        def has_dm_instruction(self, text):
            if not text: return False
            text = text.lower()
            triggers = [
                "dm me", "send me a dm", "message me", "pm me", "direct message me", 
                "dm host", "dm the host", "send dm", "send dm to", "send a message to",
                "envia md", "manda md", "escribeme al privado", "mensaje directo", 
                "envía dm", "manda dm", "md al host", "abre md", "abre dm",
                "mp moi", "envoyer un mp", "senden sie eine dm", "dm at", "dm @"
            ]
            return any(t in text for t in triggers)

        async def attempt_auto_dm_claim(self, message, client, prize):
            try:
                target_user = None
                
                if message.mentions:
                    valid_mentions = [u for u in message.mentions if u.id != client.user.id]
                    if valid_mentions:
                        target_user = valid_mentions[0]
                        self.log(f"Auto-DM: Message mentions {target_user.name}. Target locked.", "DEBUG")
                
                if not target_user:
                    target_user = message.author
                    self.log(f"Auto-DM: No specific mention found. Targeting message author ({target_user.name}).", "DEBUG")

                claim_msg = self.config.get("auto_claim_message", "Hello, I won the giveaway!").strip()
                if not claim_msg:
                    claim_msg = "Hello! I won the giveaway"

                if not getattr(target_user, 'dm_channel', None):
                    await target_user.create_dm()
                
                typing_duration = min(len(claim_msg) / 5, 6.0)
                typing_duration = max(2.0, typing_duration)
                                
                async with target_user.dm_channel.typing():
                    await asyncio.sleep(typing_duration)

                self.log(f"Auto-DM: Sending DM to {target_user.name}...", "INFO")
                await target_user.send(claim_msg)
                
                self.log(f"Auto-DM: SUCCESS. DM sent to {target_user.name} | Account: {client.user.name}", "SUCCESS")
                return "success", target_user

            except discord.HTTPException as e:
                if e.status == 400 and (e.code == -1 or "captcha" in str(e).lower()):
                    self.log(f"Auto-DM: Discord (Captcha Required). | Account: {client.user.name}", "ERROR")
                    _create_task(self.send_unified_webhook(
                        title="Auto-DM Blocked (Captcha)", 
                        description=f"**Prize:** {prize}\n**Error:** Discord requires Captcha verification.\n**Action:** Login manually to `{client.user.name}` and send a DM to solve it.", 
                        color=0xFF0000, 
                        mention_type="token_fail", 
                        message=message, 
                        client=client
                    ))
                    return "captcha", target_user
                else:
                    self.log(f"Auto-DM: HTTP Error sending DM: {e}", "ERROR")
                    return "failed", target_user

            except discord.Forbidden:
                self.log(f"Auto-DM: FAILED. Cannot send DM to {target_user.name} (Closed DMs).", "ERROR")
                return "failed", target_user
            except Exception as e:
                self.log(f"Auto-DM: FAILED with error: {e}", "ERROR")
                return "failed", None

        # --- REACTION SYSTEM ---
        async def add_giveaway_reaction(self, message, client, skip_delay=False):
            if self._shutting_down:
                return False, None
                
            giveaway_emojis = ["\U0001F389", "\U0001F381", "\U0001F3C6", "\u2728", "\U0001F38A", "\U0001F525", "\U0001F48E", "\u2B50"]
            join_type = "standard"
            
            if not skip_delay:
                initial_delay = random.uniform(self.config["join_delay_min"], self.config["join_delay_max"])
                self.log(f"Giveaway Reaction - Waiting {initial_delay:.1f}s before checking... | Account: {client.user.name}", "DEBUG")
                await asyncio.sleep(initial_delay)

            max_retries = 3
            
            for attempt in range(1, max_retries + 1):
                try:
                    try:
                        message = await message.channel.fetch_message(message.id)
                    except Exception as e:
                        self.log(f"Giveaway Reaction - Fetch error (Attempt {attempt}): {e} | Account: {client.user.name}", "DEBUG")

                    if message.reactions:
                        target_emoji = None
                        
                        for reaction in message.reactions:
                            try:
                                if reaction.me:
                                    self.log(f"Giveaway Reaction - Already reacted to {str(reaction.emoji)} | Account: {client.user.name}", "DEBUG")
                                    return True, "already_joined"

                                async for user in reaction.users(limit=50):
                                    if user.id == message.author.id or user.bot:
                                        target_emoji = reaction.emoji
                                        reactor_name = user.name
                                        self.log(f"Giveaway Reaction - Found Valid Bot reaction ({reactor_name}): {str(target_emoji)} | Account: {client.user.name}", "DEBUG")
                                        break
                                if target_emoji: break
                            except Exception: continue
                        
                        if not target_emoji:
                            for reaction in message.reactions:
                                if str(reaction.emoji) in giveaway_emojis:
                                    target_emoji = reaction.emoji
                                    self.log(f"Giveaway Reaction - Found Standard emoji: {str(target_emoji)} Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                                    break
                                    
                        # No "speculative" fallback: reacting with an arbitrary emoji
                        # (polls, role menus, verification) caused false joins.
                        if not target_emoji:
                            self.log(f"Giveaway Reaction - No giveaway reaction on message (only: {', '.join(str(r.emoji) for r in message.reactions[:5])}) | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                            return False, None
                        
                        # 3. Intentar unirse
                        if target_emoji:
                            try:
                                await message.add_reaction(target_emoji)
                                self.log(f"Giveaway Reaction - SUCCESS: Added reaction {str(target_emoji)} Message ID: {message.id} | Account: {client.user.name}", "INFO")
                                return True, join_type
                            except Exception as e:
                                self.log(f"Giveaway Reaction - Error adding reaction: {e} | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                                return False, None
                    
                    if attempt < max_retries:
                        self.log(f"Giveaway Reaction - No reaction found yet. Retrying in 2s (Attempt {attempt}/{max_retries})... Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                        await asyncio.sleep(1.0)
                
                except Exception as e:
                    self.log(f"Giveaway Reaction loop error: {e} Message ID: {message.id} | Account: {client.user.name}", "ERROR")

            self.log(f"Giveaway Reaction - FAILED: Timed out looking for a valid reaction. Message ID: {message.id} | Account: {client.user.name}", "INFO")
            return False, None

        # --- BUTTON INTERACTION SYSTEM ---
        async def click_giveaway_button(self, message, client, specific_components=None, allow_claim=False):
            if self._shutting_down:
                return False
            try:
                components_source = specific_components if specific_components else getattr(message, 'components', [])
                if not components_source:
                    return False

                button, score = gw_find_join_button(components_source, allow_claim=allow_claim)
                if not button:
                    seen = ", ".join(
                        f"'{b['label'] or b['emoji']}'{' (disabled)' if b['disabled'] else ''}"
                        for b in gw_collect_buttons(components_source)
                    ) or "none"
                    self.log(f"Button Click Failed: No join button found. Saw buttons: {seen} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                    return False

                target_custom_id = button["custom_id"]
                if not client.ws or not getattr(client.ws, "session_id", None):
                    self.log(f"Button Click Failed: gateway session not ready | Message ID: {message.id} | Account: {client.user.name}", "WARNING")
                    return False

                self.log(f"Giveaway Button Click - Attempting to join ('{button['label'] or button['emoji']}', score {score}) | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")

                payload = {
                    "type": 3,
                    "guild_id": str(message.guild.id) if message.guild else None,
                    "channel_id": str(message.channel.id),
                    "message_id": str(message.id),
                    "application_id": str(message.author.id),
                    "session_id": client.ws.session_id,
                    "data": {
                        "component_type": 2,
                        "custom_id": target_custom_id
                    }
                }

                await client.http.request(Route("POST", "/interactions"), json=payload)
                self.log(f"Giveaway Button Click - SUCCESS (CustomID: {target_custom_id}) | Message ID: {message.id} | Account: {client.user.name}", "INFO")
                return True

            except Exception as e:
                self.log(f"Giveaway Button Click Error - {str(e)} | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                return False

        # --- CAPTCHA TASK ---
        async def wait_for_captcha_task(self, message, client):
            def check_for_ephemeral(msg):
                try:
                    if msg.channel.id != message.channel.id: return False
                    if msg.author.id != message.author.id: return False
                    if not (hasattr(msg, 'flags') and msg.flags is not None): return False
                    flags_value = msg.flags.value if hasattr(msg.flags, 'value') else msg.flags
                    if not (flags_value & 64): return False
                    return True
                except Exception: return False
            
            try:
                # Use the specific client to wait for the message
                ephemeral_msg = await client.wait_for("message", check=check_for_ephemeral, timeout=5.0)                
                self.log(f"Ephemeral message {ephemeral_msg.id} caught. Waiting 2.0s for embeds... | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                await asyncio.sleep(2.0)
                
                if self.is_captcha_message(ephemeral_msg):
                    self.log(f"Captcha message detected! Message ID: {ephemeral_msg.id} | Account: {client.user.name}", "INFO")
                    await self.update_stats("captcha", str(ephemeral_msg.author.id))
                    
                    captcha_url = None
                    if ephemeral_msg.components and hasattr(ephemeral_msg.components[0], 'children'):
                        button = ephemeral_msg.components[0].children[0]
                        if hasattr(button, 'url'): captcha_url = button.url

                    gw_boat_id = self.KNOWN_BOT_IDS["GIVEAWAY_BOAT"]
                    can_auto_solve = (self.config.get("auto_solve_captchas", False) and str(ephemeral_msg.author.id) == gw_boat_id and captcha_url)
                    
                    if not can_auto_solve:
                        desc_parts = [f"A giveaway requires manual verification.", f"**Bot:** {ephemeral_msg.author.name}", f"**Server:** {ephemeral_msg.guild.name if ephemeral_msg.guild else 'DM'}"]
                        if captcha_url: desc_parts.append(f"\n**[Click Here to Verify]({captcha_url})**")
                        if self.config.get("auto_solve_captchas", False) and str(ephemeral_msg.author.id) != gw_boat_id:
                            desc_parts.append(f"\n*(Auto-solve skipped: Not Giveaway Boat)*")
                        
                        _create_task(self.send_unified_webhook(
                            title="Captcha Required!", 
                            description="\n".join(desc_parts), 
                            color=0xFFA500, mention_type="captcha", 
                            footer_text=f"Giveaway Joiner V{__version__} • Captcha", 
                            message=ephemeral_msg, 
                            client=client
                        ))
                        if hasattr(self.bot, '_giveaway_joiner_tab'):
                            self.bot._giveaway_joiner_tab.toast(type="INFO", title="Captcha required", description=f"Bot {ephemeral_msg.author.name} requires verification.")
                        return True

                    max_attempts = 3
                    edit_detected = False
                    for attempt in range(1, max_attempts + 1):
                        self.log(f"Captcha Solver: Attempt {attempt}/{max_attempts} for {captcha_url} | Message ID: {ephemeral_msg.id} | Account: {client.user.name}", "INFO")
                        edit_task = None
                        solution_success = False
                        try:
                            def check_edit_captcha(before, after):
                                if after.id != ephemeral_msg.id: return False
                                if (before.embeds and after.embeds and hasattr(before.embeds[0], 'description') and hasattr(after.embeds[0], 'description') and before.embeds[0].description != after.embeds[0].description): return True
                                if before.content != after.content: return True
                                if before.components != after.components: return True
                                return False

                            edit_task = _create_task(client.wait_for("message_edit", check=check_edit_captcha, timeout=70.0))
                            self.log(f"Attempt {attempt}: Edit listener started.", "DEBUG")
                            
                            solution_success = await self.solve_captcha_task(captcha_url, client)
                            if not solution_success:
                                continue

                            self.log(f"Attempt {attempt}: Solver succeeded. Checking for edit... | Account: {client.user.name}", "DEBUG")
                            edited_msg = None
                            if edit_task.done() and not edit_task.exception():
                                edited_msg_tuple = edit_task.result()
                                edited_msg = edited_msg_tuple[1]
                                self.log(f"Attempt {attempt}: Edit detected. | Account: {client.user.name}", "DEBUG")
                            elif not edit_task.done():
                                self.log(f"Attempt {attempt}: Solver finished. Waiting 5s for edit... | Account: {client.user.name}", "DEBUG")
                                edited_msg_tuple = await asyncio.wait_for(edit_task, timeout=5.0)
                                edited_msg = edited_msg_tuple[1]
                                self.log(f"Attempt {attempt}: Edit detected. | Account: {client.user.name}", "DEBUG")
                            
                            if edited_msg:
                                edit_detected = True
                                _create_task(self.send_unified_webhook(
                                    title=f"Captcha Solved │ Attempt {attempt}", 
                                    description=(
                                        f"**Bot:** {ephemeral_msg.author.name}\n"
                                        f"**Server:** {ephemeral_msg.guild.name if ephemeral_msg.guild else 'DM'}\n"
                                        f"**URL:** {captcha_url}"
                                        ), 
                                        color=0x00FF00, 
                                        mention_type="none", 
                                        footer_text=f"Giveaway Joiner V{__version__} • Captcha Solver",
                                        message=ephemeral_msg, 
                                        client=client
                                ))
                                if hasattr(self.bot, '_giveaway_joiner_tab'):
                                    self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Captcha solved", description=f"Bot {ephemeral_msg.author.name} verified.")
                                break
                        except (asyncio.TimeoutError, asyncio.CancelledError):
                            self.log(f"Attempt {attempt}: Solver succeeded, but edit listener timed out. | Message ID: {message.id} | Account: {client.user.name}", "WARNING")
                        except Exception as e:
                            self.log(f"Attempt {attempt}: Unhandled error: {e} | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                            traceback.print_exc()
                        finally:
                            if edit_task and not edit_task.done(): edit_task.cancel()
                        if attempt < max_attempts: await asyncio.sleep(2.0)
                    
                    if not edit_detected:
                        self.log(f"Captcha Solver: Failed to verify edit after {max_attempts} attempts. | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                        desc_parts = [f"A giveaway requires manual verification.", f"**Bot:** {ephemeral_msg.author.name}", f"**Server:** {ephemeral_msg.guild.name if ephemeral_msg.guild else 'DM'}", f"\n**[Click Here to Verify]({captcha_url})**", f"\n*(Auto-solve failed {max_attempts} times.)*"]
                        _create_task(self.send_unified_webhook(
                            title="Captcha Verification Failed!", 
                            description="\n".join(desc_parts), 
                            color=0xFF0000, mention_type="captcha", 
                            footer_text=f"Giveaway Joiner V{__version__} • Captcha Failure", 
                            message=ephemeral_msg, 
                            client=client
                        ))
                    
                    return True

                elif self.is_requirement_denial(ephemeral_msg):
                    self.log(f"Entry Denied by Requirements detected! Account: {client.user.name}", "WARNING")
                    await self.update_stats("filtered", str(ephemeral_msg.author.id))
                    
                    reason = "Requirements not met."
                    if ephemeral_msg.embeds:
                        embed = ephemeral_msg.embeds[0]
                        reason = embed.description or reason
                        
                        # Capture fields if they exist
                        if embed.fields:
                            field_info = "\n".join([f"**{self._safe_field_name(f)}:** {self._safe_field_val(f)}" for f in embed.fields])
                            if field_info:
                                reason += "\n" + field_info

                        reason = reason.replace("**", "")
                        
                        if len(reason) > 400:
                            reason = reason[:397] + "..."

                    _create_task(self.send_unified_webhook(
                        title="Entry Denied (Requirements)",
                        description=f"**Bot:** {ephemeral_msg.author.name}\n**Reason:** {reason}\n**Message ID:** ```{message.id}```",
                        color=0xFF0000,
                        mention_type="requirements",
                        message=ephemeral_msg,
                        client=client
                    ))
                    return True

                else:
                    embed_info = ""
                    if ephemeral_msg.embeds:
                        e = ephemeral_msg.embeds[0]
                        embed_info = f" | Embed Title: {e.title} | Desc: {e.description[:100]}"
                    self.log(f"Ephemeral received but unknown type. Content: '{ephemeral_msg.content}'{embed_info} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                    return False

            except asyncio.TimeoutError:
                self.log(f"Listener timed out. No ephemeral response detected. Account {client.user.name}", "DEBUG")
                return False
            except Exception as e:
                self.log(f"Error in wait_for_captcha_task: {e} | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                traceback.print_exc()
                return False

        async def solve_captcha_task(self, captcha_url, client):
            self.log(f"Captcha Solver: Starting task (FlareSolverr) for {captcha_url} | Account: {client.user.name}", "INFO")
            flaresolverr_url = self.config.get("flaresolverr_url", "").strip()
            if not flaresolverr_url:
                self.log("Captcha Solver (Error): FlareSolverr URL not configured.", "ERROR")
                return False

            flaresolverr_api_url = f"{flaresolverr_url.rstrip('/')}/v1"
            payload = {"cmd": "request.get", "url": captcha_url, "maxTimeout": 60000}
            try:
                async with self.session.post(flaresolverr_api_url, json=payload, timeout=70) as response:
                    if response.status != 200:
                        self.log(f"Captcha Solver (Error): FlareSolverr status code: {response.status} | Account: {client.user.name}", "ERROR")
                        return False
                    data = await response.json()
                    if data.get("status") == "ok":
                        self.log(f"Captcha Solver (Success): FlareSolverr solved. | Account: {client.user.name}", "SUCCESS")
                        return True
                    else:
                        self.log(f"Captcha Solver (Error): FlareSolverr failed. Message: {data.get('message', 'N/A')} | Account: {client.user.name}", "ERROR")
                        return False
            except asyncio.TimeoutError:
                self.log(f"Captcha Solver (Error): Timeout waiting for FlareSolverr. | Account: {client.user.name}", "ERROR")
                return False
            except aiohttp.ClientConnectorError:
                self.log(f"Captcha Solver (Error): Failed to connect to FlareSolverr at {flaresolverr_api_url} | Account: {client.user.name}", "ERROR")
                return False
            except Exception as e:
                self.log(f"Captcha Solver (Exception): {e} | Account: {client.user.name}", "ERROR")
                traceback.print_exc()
                return False

        def is_captcha_message(self, message):
            try:
                embeds = gw_message_embeds(message)
                if not embeds: return False
                embed = embeds[0]
                embed_text = ""
                if hasattr(embed, 'author') and hasattr(embed.author, 'name') and embed.author.name:
                    embed_text += embed.author.name.lower() + " "
                if hasattr(embed, 'description') and embed.description:
                    embed_text += embed.description.lower() + " "
                for keyword in self.CAPTCHA_KEYWORDS:
                    if keyword in embed_text: return True
                return False
            except Exception as e:
                self.log(f"Error in is_captcha_message: {e}", "ERROR")
                return False

        # --- REQUIREMENT DETECTION ---
        def is_requirement_denial(self, message):
            try:
                content = (message.content or "").lower()
                embed_desc = ""
                embed_title = ""
                embed_author = ""
                
                embeds = gw_message_embeds(message)
                if embeds:
                    embed = embeds[0]
                    embed_desc = (embed.description or "").lower()
                    embed_title = (embed.title or "").lower()
                    if hasattr(embed, 'author') and embed.author and embed.author.name:
                        embed_author = (embed.author.name or "").lower()

                full_text = f"{content} {embed_title} {embed_desc} {embed_author}"

                for keyword in self.DENIAL_KEYWORDS:
                    if keyword in full_text:
                        return True
                return False
            except Exception as e:
                self.log(f"Error in is_requirement_denial: {e}", "ERROR")
                return False

        # --- WIN DETECTION ---
        async def load_pending_joins(self):
            path = self.pending_joins_path
            def _sync_load():
                if os.path.exists(path):
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            return json.load(f)
                    except: return {}
                return {}
            return await asyncio.get_running_loop().run_in_executor(None, _sync_load)

        async def save_pending_joins(self):
            path = self.pending_joins_path
            data_snapshot = copy.deepcopy(self.pending_joins)
            def _sync_save():
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(data_snapshot, f, indent=4)
                except Exception as e:
                    self.log(f"Failed to save pending joins: {e}", "ERROR")
            await asyncio.get_running_loop().run_in_executor(None, _sync_save)

        async def load_pending_ticket_claims(self):
            def _sync_load():
                if os.path.exists(self.ticket_claims_path):
                    try:
                        with open(self.ticket_claims_path, "r", encoding="utf-8") as f:
                            return json.load(f)
                    except Exception:
                        return {}
                return {}
            raw = await asyncio.get_running_loop().run_in_executor(None, _sync_load)
            result = {}
            for channel_id, claims in raw.items():
                restored = []
                for claim in claims:
                    try:
                        claim["timestamp"] = datetime.fromisoformat(claim["timestamp"])
                    except Exception:
                        claim["timestamp"] = datetime.now()
                    restored.append(claim)
                result[channel_id] = restored
            self.pending_ticket_claims = result
            count = sum(len(v) for v in result.values())
            if count:
                self.log(f"Loaded {count} pending ticket claim(s) from disk.", "INFO")

        async def save_pending_ticket_claims(self):
            def _serialize(claims_dict):
                out = {}
                for channel_id, claims in claims_dict.items():
                    serialized = []
                    for claim in claims:
                        entry = dict(claim)
                        ts = entry.get("timestamp")
                        if isinstance(ts, datetime):
                            entry["timestamp"] = ts.isoformat()
                        serialized.append(entry)
                    out[channel_id] = serialized
                return out

            data_snapshot = _serialize(copy.deepcopy(self.pending_ticket_claims))
            def _sync_save():
                try:
                    with open(self.ticket_claims_path, "w", encoding="utf-8") as f:
                        json.dump(data_snapshot, f, indent=4)
                except Exception as e:
                    self.log(f"Failed to save pending ticket claims: {e}", "ERROR")
            await asyncio.get_running_loop().run_in_executor(None, _sync_save)

        WIN_PHRASE_RE = re.compile(
            r"(?<![a-z])(congrat(?:ulation)?s|won|wins|winners?|you(?:'ve| have)? won|ganaste|ganador(?:es)?|ganó|"
            r"has ganado|ha ganado|felicidades|felicitaciones|félicitations|gagné|gagnant|gewinner|gewonnen|"
            r"glückwunsch|vencedor|parabéns|vincitore|kazandı|kazanan)(?![a-z])",
            re.IGNORECASE,
        )
        HOST_LINE_RE = re.compile(
            r"hosted by|(?<![a-z])host\s*[:：]|created by|organi[sz]ed by|sponsored by|powered by|started by|"
            r"creador|organizado por|planificado por|moderado por|criado por|anfitrião|realizado por|"
            r"créé par|organisé par|hôte|lancé par|veranstaltet von|erstellt von|gastgeber|ospitato da|"
            r"creato da|organizzato da|gehost door|gemaakt door|organisator|tarafından|düzenleyen|oluşturan|sahibi",
            re.IGNORECASE,
        )
        WIN_EXCLUDE_RE = re.compile(r"(?<![a-z])(level|reached level|nivel|rank up|leaderboard|streak)(?![a-z])", re.IGNORECASE)

        def prize_for_win(self, message, full_text, embed):
            """Prefer the prize recorded when we joined (via reply reference / same message)."""
            try:
                ref = getattr(message, "reference", None)
                ref_id = str(getattr(ref, "message_id", "") or "")
                for key in (ref_id, str(message.id)):
                    entry = self.history.get(key) if key else None
                    if entry and entry.get("prize") and entry.get("type") != "win_message":
                        return entry["prize"]
            except Exception:
                pass
            prize = self.extract_prize_from_win_message(full_text, embed)
            generic = re.sub(r"[^a-z ]", "", str(prize or "").lower()).strip()
            if not generic or re.fullmatch(r"(the )?(giveaway|sorteo)?\s*(has )?(ended|over|finished|results?|winners?)?", generic):
                return "Unknown Prize"
            return prize

        async def is_win_message(self, message, embed, client):
            """
            A win needs an actual @mention of this account (not on a "hosted by"
            line) together with a win phrase on the same line or in the title.
            Plain name matches are no longer used: short usernames matched
            unrelated words and caused false wins.
            """
            try:
                user_id = client.user.id
                target_user = str(self.config.get("component_target_user", "") or "").strip()
                target_user_id = int(target_user) if target_user.isdigit() else user_id
                watched_ids = {str(user_id), str(target_user_id)}

                # --- Giveaway Boat posts results in raw (v2) components ---
                if str(message.author.id) == self.KNOWN_BOT_IDS["GIVEAWAY_BOAT"]:
                    try:
                        msg_data = await client.http.get_message(message.channel.id, message.id)
                        raw_components = msg_data.get('components', []) or []
                        win_regex_normal = r'<@!?(\d+)>\s*(?:won|ha ganado|ganó|ganador)\s*(.+)'
                        win_regex_reroll = r'(?:new winner|nuevo ganador) of the giveaway\s*(.+?)\s*(?:is|es)\s*<@!?(\d+)>'

                        def search_raw(components_list):
                            for comp_data in components_list:
                                text_to_check = comp_data.get('content', None)
                                if text_to_check:
                                    m = re.search(win_regex_normal, text_to_check, re.IGNORECASE)
                                    if m and m.group(1) in watched_ids:
                                        prize = m.group(2).split('\n')[0]
                                        prize = re.sub(r'\*\*(.+?)\*\*', r'\1', prize)
                                        prize = re.sub(r'the giveaway of\s', '', prize, flags=re.IGNORECASE)
                                        return True, prize.strip('!,. ')
                                    m = re.search(win_regex_reroll, text_to_check, re.IGNORECASE)
                                    if m and m.group(2) in watched_ids:
                                        prize = re.sub(r'\*\*(.+?)\*\*', r'\1', m.group(1).split('\n')[0])
                                        return True, prize.strip('!,. ')
                                if comp_data.get('components'):
                                    found = search_raw(comp_data['components'])
                                    if found:
                                        return found
                            return None

                        found = search_raw(raw_components)
                        if found:
                            self.log(f"Component win detected (Giveaway Boat): {found[1]} | Account {client.user.name}", "INFO")
                            return found
                    except Exception as e:
                        self.log(f"Error checking Giveaway Boat win (HTTP): {e} | Message ID: {message.id} | Account {client.user.name}", "DEBUG")

                content = message.content or ""
                e_title = (embed.title or "") if embed else ""
                e_desc = (embed.description or "") if embed else ""
                e_fields = ""
                if embed and embed.fields:
                    e_fields = "\n".join(f"{self._safe_field_name(f)}: {self._safe_field_val(f)}" for f in embed.fields)
                full_text = f"{content}\n{e_title}\n{e_desc}\n{e_fields}"

                if self.WIN_EXCLUDE_RE.search(full_text):
                    return False, None

                # GiveawayBot's DM-style "You won!" embed has no mention
                if str(message.author.id) == "742231542209708103" and "you won" in e_title.lower():
                    return True, self.prize_for_win(message, full_text, embed)

                mention_tokens = [f"<@{uid}>" for uid in watched_ids] + [f"<@!{uid}>" for uid in watched_ids]
                mention_lines = [
                    line for line in full_text.split("\n")
                    if any(tok in line for tok in mention_tokens)
                ]
                if not mention_lines:
                    return False, None

                valid_lines = []
                for line in mention_lines:
                    if self.HOST_LINE_RE.search(line):
                        self.log(f"Win Check: ignored self-mention on host line: '{line.strip()[:80]}'", "DEBUG")
                        continue
                    valid_lines.append(line)
                if not valid_lines:
                    return False, None

                win_on_line = any(self.WIN_PHRASE_RE.search(line) for line in valid_lines)
                win_in_title = bool(self.WIN_PHRASE_RE.search(e_title))
                win_in_content = bool(self.WIN_PHRASE_RE.search(content)) and any(tok in content for tok in mention_tokens)
                if not (win_on_line or win_in_title or win_in_content):
                    return False, None

                # A still-running giveaway that merely mentions us is not a win
                if embed is not None:
                    try:
                        info = self.extract_giveaway_info(embed, message)
                        if info.get("end_ts") and gw_find_join_button(getattr(message, "components", None))[0]:
                            return False, None
                    except Exception:
                        pass

                return True, self.prize_for_win(message, full_text, embed)
            except Exception as e:
                self.log(f"Error in win detection: {e} | Message ID: {message.id} | Account {client.user.name}", "ERROR")
                traceback.print_exc()
                return False, None

        async def was_win_recently_detected(self, channel_id, prize, client_name, lookback_seconds=10):
            try:
                now = datetime.now()
                for entry in list(self.history.values()):
                    if entry.get("type") != "win_message": continue
                    if str(entry.get("channel_id")) != str(channel_id): continue
                    if entry.get("detected_account") != client_name: continue
                    
                    try:
                        entry_ts = datetime.fromisoformat(entry.get("timestamp"))
                        if (now - entry_ts).total_seconds() < lookback_seconds:
                            h_prize = str(entry.get("prize", "")).lower().strip()
                            c_prize = str(prize).lower().strip()
                            
                            if len(h_prize) < 2 or len(c_prize) < 2:
                                if h_prize == c_prize: return True
                            else:
                                if h_prize in c_prize or c_prize in h_prize:
                                    return True
                    except:
                        continue
            except Exception as e:
                 self.log(f"Error in duplicate win check: {e}", "DEBUG")
            return False

        def clean_prize_text(self, prize_text):
            if not prize_text: return "Unknown Prize"
            articles = ['the ', 'a ', 'an ', 'el ', 'la ', 'un ', 'una ']
            cleaned = prize_text.strip()
            for article in articles:
                if cleaned.lower().startswith(article.lower()):
                    cleaned = cleaned[len(article):].strip()
                    break
            cleaned = re.sub(r'[.!,;]+$', '', cleaned.strip())
            if cleaned and cleaned[0].islower():
                cleaned = cleaned[0].upper() + cleaned[1:]
            return cleaned if cleaned else "Unknown Prize"

        def extract_prize_from_win_message(self, text, embed=None):
            try:
                for pattern in self.win_prize_patterns:
                    match = pattern.search(text)
                    if match:
                        raw_prize = match.group(1).strip()
                        raw_prize = re.sub(r'\*\*(.+?)\*\*', r'\1', raw_prize).strip()
                        if len(raw_prize) > 1:
                            return self.clean_prize_text(raw_prize)[:100]
                
                if embed:
                    if hasattr(embed, 'title') and embed.title and len(embed.title) < 100:
                        return self.clean_prize_text(embed.title)
                    if hasattr(embed, 'description') and embed.description and len(embed.description) < 200:
                        first_line = embed.description.split('\n')[0]
                        if len(first_line) < 100:
                            return self.clean_prize_text(first_line)
                return "Unknown Prize"
            except Exception as e:
                self.log(f"Error extracting prize from win message: {e}", "ERROR")
                return "Unknown Prize"

        # --- GIVEAWAY INFO ---
        ENDED_WORD_RE = re.compile(
            r"(?<![a-z])(ended|has ended|is over|giveaway over|finished|finalizado|finalizó|terminado|terminó|"
            r"encerrado|beendet|terminé|terminato|bitti|sona erdi|expired)(?![a-z])",
            re.IGNORECASE,
        )
        TIMESTAMP_RE = re.compile(r"<t:(\d{1,12})(?::[tTdDfFR])?>")
        END_CONTEXT_RE = re.compile(
            r"(end(?:s|ing|ed)?(?:\s+(?:at|in|on))?|termina(?:\s+(?:el|en))?|finaliza(?:\s+(?:el|en))?|acaba|endet|"
            r"time remaining|time left|expires?(?:\s+(?:at|in))?|closes?(?:\s+(?:at|in))?|draw(?:s|ing)?(?:\s+(?:at|in))?)$",
            re.IGNORECASE,
        )

        @staticmethod
        def _human_remaining(seconds):
            seconds = int(max(0, seconds))
            days, rem = divmod(seconds, 86400)
            hours, rem = divmod(rem, 3600)
            minutes, secs = divmod(rem, 60)
            parts = []
            if days: parts.append(f"{days}d")
            if hours: parts.append(f"{hours}h")
            if minutes and not days: parts.append(f"{minutes}m")
            if not parts: parts.append(f"{secs}s")
            return " ".join(parts)

        def extract_giveaway_info(self, embed, message, raw_components=None):
            info = {
                "end_time": None, "end_ts": None, "ended": False, "hosted_by": None,
                "channel": None, "message_link": None, "winners": 1, "participants": 0,
            }

            if message:
                channel_name = getattr(message.channel, "name", None)
                info["channel"] = f"#{channel_name} (`{message.channel.id}`)" if message.guild and channel_name else "DM"
                info["message_link"] = (
                    f"https://discord.com/channels/{message.guild.id}/{message.channel.id}/{message.id}"
                    if message.guild else f"https://discord.com/channels/@me/{message.channel.id}/{message.id}"
                )
                info["hosted_by"] = message.author.name

            title = (embed.title or "") if embed else ""
            description = (embed.description or "") if embed else ""
            footer_text = (embed.footer.text or "") if embed and embed.footer else ""
            field_names = ""
            fields_full = ""
            if embed and embed.fields:
                for field in embed.fields:
                    f_name = str(self._safe_field_name(field, ""))
                    f_val = str(self._safe_field_val(field, ""))
                    field_names += f"{f_name}\n"
                    fields_full += f"{f_name}\n{f_val}\n"
            content = (message.content or "") if message else ""
            embed_content = f"{title}\n{description}\n{fields_full}\n{footer_text}"
            check_text = f"{embed_content}\n{content}"

            components = raw_components if raw_components is not None else (getattr(message, "components", None) if message else None)

            # --- Participant counts shown on buttons (Giveaway Boat / GiveawayBot) ---
            author_id = str(message.author.id) if message else ""
            for btn in gw_collect_buttons(components):
                label = btn.get("label", "")
                if author_id == self.KNOWN_BOT_IDS["GIVEAWAY_BOAT"] and btn.get("custom_id") == "giveaway_message" and label.isdigit():
                    info["participants"] = int(label)
                elif author_id == self.KNOWN_BOT_IDS["GIVEAWAY_BOT"] and label:
                    count = re.search(r"\((\d[\d,]*)\)", label)
                    if count:
                        info["participants"] = int(count.group(1).replace(",", ""))
                    elif label.replace(",", "").isdigit():
                        info["participants"] = int(label.replace(",", ""))

            # --- End time / ended state ---
            now_ts = time.time()
            future, past = [], []
            for match in self.TIMESTAMP_RE.finditer(check_text):
                try:
                    ts = int(match.group(1))
                except ValueError:
                    continue
                context = check_text[max(0, match.start() - 40):match.start()]
                context = re.sub(r"[\s*_:~|`>\-()\[\]]+$", "", context)
                has_end_context = bool(self.END_CONTEXT_RE.search(context))
                (future if ts > now_ts else past).append((ts, has_end_context))

            if future:
                with_context = [ts for ts, ctx in future if ctx]
                end_ts = min(with_context or [ts for ts, _ in future])
                info["end_ts"] = end_ts
                info["end_time"] = self._human_remaining(end_ts - now_ts)
            else:
                ended = False
                ended_scope = f"{title}\n{description}\n{field_names}\n{footer_text}\n{content}"
                if self.ENDED_WORD_RE.search(ended_scope):
                    ended = True
                elif any(ctx for _, ctx in past):
                    ended = True
                else:
                    join_like = [b for b in gw_collect_buttons(components) if gw_join_button_score(b, ignore_disabled=True) >= 2]
                    if join_like and all(b.get("disabled") for b in join_like):
                        ended = True
                if not ended and message:
                    try:
                        created = message.created_at
                        age_days = (datetime.now(created.tzinfo) - created).days if created.tzinfo else (datetime.utcnow() - created).days
                        if age_days > 7:
                            ended = True
                    except Exception:
                        pass
                if ended:
                    info["ended"] = True
                    info["end_time"] = "Ended"

            # --- Host ---
            for pattern in self.hosted_patterns:
                match = pattern.search(embed_content)
                if match:
                    info["hosted_by"] = match.group(1).strip()
                    break

            # --- Winners and participants ---
            def parse_discord_int(text):
                if not text: return None
                clean_num = re.sub(r"[^\d]", "", str(text))
                return int(clean_num) if clean_num.isdigit() else None

            if embed and embed.fields:
                for field in embed.fields:
                    f_name = str(self._safe_field_name(field, "")).lower()
                    f_val = str(self._safe_field_val(field, ""))
                    if any(k in f_name for k in ["winners", "ganadores", "winner"]):
                        val = parse_discord_int(f_val)
                        if val and val < 1000: info["winners"] = val
                    if any(k in f_name for k in ["entries", "participants", "participantes", "entradas"]):
                        val = parse_discord_int(f_val)
                        if val: info["participants"] = val

            search_text = f"{description}\n{footer_text}\n{content}"
            p_patterns = [
                r"Participants:?\s*\**([0-9,]+)\**",
                r"Entries:?\s*\*\*([\d,.]{1,12})\*\*(?!\d)",
                r"Entries:?\s*([\d,.]{1,12})(?!\d)",
                r"(?<!\d)([\d,.]{1,12})\s*(?:entries|participantes|entry|participante|participants)",
                r"(?:entries|participantes|entry|participante|participants):?\s*\**([\d,.]{1,12})\**(?!\d)",
            ]
            w_patterns = [
                r"(?<!\d)([\d,.]{1,6})\s*\**\s*(?:winners|ganadores|winner|ganador)",
                r"(?:winners|ganadores|winner|ganador):?\s*\**([\d,.]{1,6})\**(?!\d)",
            ]
            if info["participants"] == 0:
                for pat in p_patterns:
                    m = re.search(pat, search_text, re.IGNORECASE)
                    if m:
                        val = parse_discord_int(m.group(1))
                        if val:
                            info["participants"] = val
                            break
            if info["winners"] == 1:
                for pat in w_patterns:
                    m = re.search(pat, search_text, re.IGNORECASE)
                    if m:
                        val = parse_discord_int(m.group(1))
                        if val and val < 1000:
                            info["winners"] = val
                            break
            return info

        def sanitize_text(self, text):
            if not text: return ""
            text = str(text).replace("`", "'").replace(">", "").replace("*", "")
            return text.strip(" :")

        # --- WEBHOOK LOGS ---
        @staticmethod
        def _parse_desc_lines(description):
            """Split '**Label:** value' lines into fields; everything else is a note."""
            fields, notes = [], []
            for raw_line in str(description or "").split("\n"):
                line = raw_line.strip()
                if not line:
                    continue
                m = re.match(r"^\*\*(.+?):\*\*\s*(.*)$", line)
                if m:
                    label = re.sub(r"^[^\w(]+", "", m.group(1)).strip() or m.group(1).strip()
                    value = m.group(2).strip()
                    if value.startswith("```") and value.endswith("```") and len(value) > 6:
                        value = f"`{value.strip('`').strip()}`"
                    fields.append((label, value))
                else:
                    notes.append(line)
            return fields, notes

        @staticmethod
        def _event_kind(title):
            t = str(title or "").lower()
            if "won" in t: return "win"
            if any(k in t for k in ("failed", "denied", "error", "blocked")): return "fail"
            if "captcha" in t: return "captcha"
            if "joined" in t: return "join"
            if any(k in t for k in ("claim", "ticket", "dm")): return "claim"
            return "info"

        def record_activity(self, title, description, message=None, client=None):
            """Keep a short rolling feed of events for the dashboard."""
            try:
                parsed, _ = self._parse_desc_lines(description)
                prize = next((v for label, v in parsed if label.lower() == "prize"), "")
                guild = getattr(message, "guild", None) if message is not None else None
                entry = {
                    "kind": self._event_kind(title),
                    "title": gw_plain(re.sub(r"^[^\w]+", "", str(title or "")), 70),
                    "prize": gw_plain(prize, 90),
                    "where": gw_plain(guild.name, 40) if guild else "",
                    "account": client.user.name if client is not None and getattr(client, "user", None) else "",
                    "ts": int(time.time()),
                }
                feed = self.stats.setdefault("recent_activity", [])
                feed.insert(0, entry)
                del feed[30:]
                self.schedule_dashboard_push()
            except Exception as e:
                self.log(f"Activity feed error: {e}", "DEBUG")

        EMOJI_RE = re.compile(
            "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\u2190-\u21FF"
            "\u25A0-\u25FF\uFE0F\u200D\u20E3\u3030\u303D\u3297\u3299]"
        )

        @classmethod
        def _no_emoji(cls, text):
            """Logs are emoji-free: strip pictographs, then tidy the spacing left behind."""
            s = cls.EMOJI_RE.sub("", str(text or ""))
            s = re.sub(r"\*\*\s+", "**", s, count=1) if s.lstrip().startswith("**") else s
            return re.sub(r"[ \t]{2,}", " ", s).strip()

        def build_log_embed(self, title, description, color, footer_text=None, message=None, embed=None,
                            show_fp_suggestion=False, client=None, p_single=None, p_total=None,
                            j_count=0, participants_count=None):
            parsed, notes = self._parse_desc_lines(description)
            notes = [n for n in (self._no_emoji(x) for x in notes) if n.strip("*_ ")]
            title = self._no_emoji(title)
            prize = None
            fields = []
            used = set()

            def add_field(name, value, inline=True):
                value = "" if value is None else str(value).strip()
                key = name.lower()
                if not value or key in used:
                    return
                used.add(key)
                fields.append({"name": self._no_emoji(name)[:256], "value": value[:1024], "inline": inline})

            for label, value in parsed:
                key = label.lower()
                if key == "prize" and prize is None:
                    prize = value
                    continue
                if key == "message id" and message is not None:
                    continue
                add_field(label, value, inline=len(value) <= 48 and "\n" not in value)

            link = None
            if message is not None:
                try:
                    source_embed = embed if embed else next(iter(gw_message_embeds(message)), None)
                    info = self.extract_giveaway_info(source_embed, message)
                    link = info.get("message_link")
                    if info.get("end_ts"):
                        add_field("Ends", f"<t:{info['end_ts']}:R>")
                    elif info.get("end_time") and info["end_time"] != "Ended":
                        add_field("Ends", info["end_time"])
                    if info.get("winners") and info["winners"] > 1:
                        add_field("Winners", str(info["winners"]))
                    participants = participants_count if participants_count is not None else info.get("participants", 0)
                    if participants:
                        add_field("Entries", gw_fmt_num(participants))
                    if p_single is not None:
                        chance = f"{p_single:.2f}%"
                        if j_count and j_count > 1 and p_total is not None:
                            chance += f" · {p_total:.2f}% across {j_count} accounts"
                        add_field("Win chance", chance)
                    if message.guild:
                        guild_name = gw_plain(message.guild.name, 60).replace("[", "(").replace("]", ")")
                        add_field("Server", f"[{guild_name}](https://discord.com/channels/{message.guild.id})")
                        add_field("Channel", f"<#{message.channel.id}>")
                    raw_host = str(info.get("hosted_by") or "")
                    host_mention = re.search(r"(<@!?\d+>)", raw_host)
                    host = host_mention.group(1) if host_mention else gw_plain(raw_host, 60)
                    if host and host.lower() != str(message.author.name).lower():
                        add_field("Host", host)
                except Exception as e:
                    self.log(f"Webhook: could not read giveaway details: {e}", "DEBUG")

            body = []
            if prize:
                body.append(f"### {self._no_emoji(gw_plain(prize, 200))}")
            body.extend(notes)
            if link:
                body.append(f"[Jump to message]({link})")

            footer = footer_text or f"Giveaway Joiner V{__version__}"
            if show_fp_suggestion and message is not None:
                footer += f"  •  Not a giveaway? gw add {message.id}"

            out = {
                "title": str(title or "")[:256],
                "color": int(color or 0x5865F2),
                "description": "\n".join(body)[:4096],
                "fields": fields[:25],
                "footer": {"text": footer[:2048]},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if link:
                out["url"] = link
            user = getattr(client, "user", None) if client is not None else None
            if user is not None:
                avatar = getattr(user, "display_avatar", None) or getattr(user, "avatar", None)
                out["author"] = {"name": f"{user.name}"[:256]}
                if avatar is not None and getattr(avatar, "url", None):
                    out["author"]["icon_url"] = str(avatar.url)
            if message is not None:
                bot_avatar = getattr(message.author, "display_avatar", None) or getattr(message.author, "avatar", None)
                if bot_avatar is not None and getattr(bot_avatar, "url", None):
                    out["thumbnail"] = {"url": str(bot_avatar.url)}

            # Discord rejects embeds over 6000 characters in total
            def total_len(e):
                return len(e["title"]) + len(e["description"]) + len(e["footer"]["text"]) + sum(len(f["name"]) + len(f["value"]) for f in e["fields"])
            while total_len(out) > 5900 and out["fields"]:
                out["fields"].pop()
            return out

        # --- Components V2 webhook layout ---
        CV2_FLAG = 1 << 15  # IS_COMPONENTS_V2
        @staticmethod
        def _url_with_components(url):
            if "with_components=" in url:
                return url
            return f"{url}{'&' if '?' in url else '?'}with_components=true"

        def build_cv2_payload(self, log_embed, mention_id=0):
            """Render a build_log_embed() dict as a Components V2 webhook message."""
            e = log_embed or {}
            accent = int(e.get("color") or 0x5865F2) & 0xFFFFFF
            title = str(e.get("title") or "Giveaway Joiner").strip()
            author = str((e.get("author") or {}).get("name") or "").strip()
            link = e.get("url")
            thumb = (e.get("thumbnail") or {}).get("url") or (e.get("author") or {}).get("icon_url")

            footer_parts = [p.strip() for p in str((e.get("footer") or {}).get("text") or "").split("•") if p.strip()]
            hint = next((p for p in footer_parts if p.lower().startswith("not a giveaway")), "")
            tags = [p for p in footer_parts[1:] if p != hint]
            tag = " · ".join(tags)

            prize_line, notes = "", []
            for line in str(e.get("description") or "").split("\n"):
                s = line.strip()
                if not s or (link and s == f"[Jump to message]({link})"):
                    continue
                if s.startswith("### ") and not prize_line:
                    prize_line = s
                else:
                    notes.append(s)

            # Header: who / what, title, prize
            head = []
            kicker = " · ".join(x for x in (author, tag) if x)
            if kicker:
                head.append(f"-# {kicker}")
            head.append(f"## {title}")
            if prize_line:
                head.append(prize_line)
            head_text = "\n".join(head)[:1500]

            # Details: one icon-labelled line per field
            detail_lines = []
            for f in e.get("fields") or []:
                name = str(f.get("name") or "").strip()
                value = str(f.get("value") or "").strip()
                if not name or not value:
                    continue
                if "\n" in value or len(value) > 80:
                    quoted = "\n".join(f"> {v}" for v in value.split("\n") if v.strip())
                    detail_lines.append(f"**{name}**\n{quoted}")
                else:
                    detail_lines.append(f"**{name}** · {value}")

            footer_bits = [f"Giveaway Joiner V{__version__}", f"by {__author__}", f"<t:{int(time.time())}:R>"]
            footer_text = "-# " + " · ".join(footer_bits)
            if hint:
                m = re.search(r"gw add (\d+)", hint)
                footer_text += f"\n-# Not a giveaway? `gw add {m.group(1)}`" if m else f"\n-# {hint}"

            # Discord caps a V2 message at 4000 characters of text in total
            budget = 3900 - len(head_text) - len(footer_text)
            notes_text = "\n".join(notes)
            if len(notes_text) > budget // 2:
                notes_text = notes_text[: max(budget // 2 - 1, 0)].rstrip() + "…"
            budget -= len(notes_text)
            while detail_lines and len("\n".join(detail_lines)) > budget:
                detail_lines.pop()
            details_text = "\n".join(detail_lines)

            inner = []
            if thumb:
                inner.append({
                    "type": 9,  # Section
                    "components": [{"type": 10, "content": head_text}],
                    "accessory": {"type": 11, "media": {"url": str(thumb)}},
                })
            else:
                inner.append({"type": 10, "content": head_text})
            if notes_text:
                inner.append({"type": 14, "divider": True, "spacing": 1})
                inner.append({"type": 10, "content": notes_text})
            if details_text:
                inner.append({"type": 14, "divider": True, "spacing": 1})
                inner.append({"type": 10, "content": details_text})
            inner.append({"type": 14, "divider": True, "spacing": 2})
            inner.append({"type": 10, "content": footer_text})
            if link:
                inner.append({"type": 1, "components": [
                    {"type": 2, "style": 5, "label": "Jump to giveaway", "url": str(link)},
                ]})

            components = []
            if mention_id:
                components.append({"type": 10, "content": f"<@{mention_id}>"})
            components.append({"type": 17, "accent_color": accent, "components": inner})
            return {
                "username": "Giveaway Joiner",
                "flags": self.CV2_FLAG,
                "components": components,
                "allowed_mentions": {"parse": [], "users": [str(mention_id)] if mention_id else []},
            }

        async def _post_webhook(self, url, data, title, client_name):
            """POST once (plus one rate-limit retry). Returns 'ok', 'bad_request' or 'error'."""
            for attempt in range(2):
                try:
                    async with self.session.post(url, json=data, timeout=aiohttp.ClientTimeout(total=10.0)) as response:
                        if response.status in (200, 204):
                            return "ok"
                        body = await response.text()
                        if response.status == 429 and attempt == 0:
                            try:
                                retry_after = float(json.loads(body).get("retry_after", 1))
                            except Exception:
                                retry_after = 1.0
                            await asyncio.sleep(min(max(retry_after, 0.5), 5.0))
                            continue
                        if response.status == 400:
                            self.log(f"Webhook rejected (400): {body[:300]} | Account: {client_name}", "DEBUG")
                            return "bad_request"
                        self.log(f"Webhook failed {response.status}: {body[:300]} | Account: {client_name}", "ERROR")
                        return "error"
                except Exception as e:
                    self.log(f"Error sending webhook request ('{title}'): {e} | Account: {client_name}", "ERROR")
                    return "error"
            return "error"

        async def send_unified_webhook(self, title: str, description: str, color: int, mention_type: str = "none", footer_text: str = None, message: 'discord.Message' = None, embed: 'discord.Embed' = None, show_fp_suggestion: bool = False, client=None, p_single=None, p_total=None, j_count=0, participants_count=None, force: bool = False):
            if self._shutting_down:
                return False
            self.record_activity(title, description, message=message, client=client)
            if not self.session or self.session.closed:
                self.log(f"Webhook skipped (session closed): '{title}'", "DEBUG")
                return False
            webhook_url = str(self.config.get("webhook_url", "") or "").strip()
            if not webhook_url or (not force and not self.config.get("webhook_enabled", False)):
                self.log(f"Webhook disabled or URL not set. Skipping: '{title}'", "DEBUG")
                return False

            client_name = client.user.name if client and getattr(client, 'user', None) else "Unknown"
            try:
                log_embed = self.build_log_embed(
                    title, description, color, footer_text=footer_text, message=message, embed=embed,
                    show_fp_suggestion=show_fp_suggestion, client=client, p_single=p_single,
                    p_total=p_total, j_count=j_count, participants_count=participants_count,
                )

                mention_key_map = {"win": "webhook_mention_user", "captcha": "webhook_mention_captcha", "manual_join": "webhook_mention_manual", "manual_ticket": "webhook_mention_ticket", "requirements": "webhook_mention_requirements", "token_fail": "webhook_mention_token_fail"}
                config_key = mention_key_map.get(mention_type)
                mention_user_id = self.bot.user.id if self.bot and getattr(self.bot, 'user', None) else 0
                content = f"<@{mention_user_id}>" if config_key and self.config.get(config_key, False) and mention_user_id else ""

                cv2_data = self.build_cv2_payload(log_embed, mention_user_id if content else 0)
                result = await self._post_webhook(self._url_with_components(webhook_url), cv2_data, title, client_name)
                if result == "ok":
                    self.log(f"Webhook sent: '{title}' | Account: {client_name}", "DEBUG")
                    return True
                if result != "bad_request":
                    return False

                # Discord refused the V2 layout: send the same log as a classic embed
                legacy_data = {
                    "username": "Giveaway Joiner",
                    "content": content,
                    "embeds": [log_embed],
                    "allowed_mentions": {"parse": [], "users": [str(mention_user_id)] if content else []},
                }
                result = await self._post_webhook(webhook_url, legacy_data, title, client_name)
                if result == "ok":
                    self.log(f"Webhook sent as embed (V2 rejected): '{title}' | Account: {client_name}", "DEBUG")
                    return True
                if result == "bad_request":
                    self.log(f"Webhook failed 400 for '{title}' | Account: {client_name}", "ERROR")
                return False
            except Exception as e:
                self.log(f"Critical error preparing webhook ('{title}'): {e} | Account: {client_name}", "ERROR")
                traceback.print_exc()
                return False

        def parse_channel_link(self, content_text):
            if not content_text: return None
            match = re.search(r"<#(\d+)>", content_text)
            return match.group(1) if match else None

        # --- FLARESOLVERR ---
        async def thread_gw(self, func, *args, **kwargs):
            loop = asyncio.get_running_loop()
            return await loop.run_in_executor(None, lambda: func(*args, **kwargs))

        def extract_flaresolverr(self, zip_path, path):
            try:
                os.makedirs(path, exist_ok=True)
                with zipfile.ZipFile(zip_path, 'r') as z:
                    file_list = z.namelist()
                    if not file_list: return False, "Zip file is empty."
                    prefix = ""
                    prefix_len = 0
                    parts = file_list[0].split('/')
                    if len(parts) > 1 and all(f.startswith(parts[0] + '/') for f in file_list if not f.endswith('/')):
                        prefix = parts[0] + '/'
                        prefix_len = len(prefix)
                    for member_name in file_list:
                        if member_name.endswith('/'): continue
                        final_name = member_name[prefix_len:]
                        final_path = os.path.join(path, final_name)
                        final_dir = os.path.dirname(final_path)
                        if final_dir: os.makedirs(final_dir, exist_ok=True)
                        with z.open(member_name) as source, open(final_path, "wb") as target:
                            target.write(source.read())
                if os.path.exists(os.path.join(path, "flaresolverr.exe")):
                    return True, None
                else:
                    return False, "flaresolverr.exe not found after extraction."
            except Exception as e:
                self.log(f"Extraction error: {e}", "ERROR")
                return False, str(e)

        def create_startup_shortcut(self, target_exe_path, target_dir_path):
            try:
                target_exe_path = os.path.normpath(target_exe_path)
                target_dir_path = os.path.normpath(target_dir_path)
                startup_dir = os.path.join(os.environ['APPDATA'], 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
                if not os.path.exists(startup_dir): os.makedirs(startup_dir)
                bat_path = os.path.join(startup_dir, "start_flaresolverr.bat")
                bat_content = f'@echo off\nstart "FlareSolverr" /D "{target_dir_path}" "{target_exe_path}"\n'
                with open(bat_path, "w", encoding="utf-8") as f: f.write(bat_content)
                return True, None
            except Exception as e:
                self.log(f"Error creating startup shortcut: {e}", "ERROR")
                return False, str(e)

        def get_startup_bat_path(self):
            return os.path.join(os.environ['APPDATA'], 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup', "start_flaresolverr.bat")

        def toggle_startup_shortcut(self, enable):
            try:
                bat_path = self.get_startup_bat_path()
                
                if enable:
                    target_exe = self.flaresolverr_exe
                    target_dir = self.flaresolverr_dir
                    if not os.path.exists(target_exe):
                        return False, "FlareSolverr executable not found."
                        
                    bat_content = f'@echo off\nstart "FlareSolverr" /D "{target_dir}" "{target_exe}"\n'
                    with open(bat_path, "w", encoding="utf-8") as f:
                        f.write(bat_content)
                    return True, "Added to Windows Startup."
                else:
                    if os.path.exists(bat_path):
                        os.remove(bat_path)
                        return True, "Removed from Windows Startup."
                    else:
                        return True, "Shortcut was already removed."
            except Exception as e:
                return False, str(e)

        def save_file_sync(self, file_path, data):
            try:
                with open(file_path, "wb") as f:
                    f.write(data)
                return True, None
            except Exception as e:
                return False, str(e)

        async def download_flaresolverr(self, tab, status_text, download_button, open_folder_button):
            download_button.loading = True
            download_button.disabled = True
            status_text.content = "Status: Searching for latest version..."
            FLARESOLVERR_ASSET_NAME = "flaresolverr_windows_x64.zip"
            FLARESOLVER_GITHUB_LINK = "https://api.github.com/repos/FlareSolverr/FlareSolverr/releases/latest"
            
            temp_zip_path = os.path.join(self.data_dir, "flaresolverr_temp.zip")

            try:
                async with self.session.get(FLARESOLVER_GITHUB_LINK) as response:
                    if response.status != 200: raise Exception(f"GitHub API returned {response.status}")
                    data = await response.json()
                    download_url = None
                    for asset in data.get("assets", []):
                        if asset.get("name") == FLARESOLVERR_ASSET_NAME:
                            download_url = asset.get("browser_download_url")
                            break
                    if not download_url: raise Exception(f"File '{FLARESOLVERR_ASSET_NAME}' not found.")
                    
                    status_text.content = "Status: Downloading..."
                    self.log(f"Downloading FlareSolverr from: {download_url}", "INFO")

                    file_content = None
                    async with self.session.get(download_url) as response:
                        if response.status != 200: raise Exception(f"Failed to download, status {response.status}")
                        file_content = await response.read()

                    status_text.content = "Status: Writing to disk..."
                    write_success, write_error = await self.thread_gw(self.save_file_sync, temp_zip_path, file_content)
                    
                    if not write_success:
                        raise Exception(f"Disk write failed: {write_error}")
                    
                    del file_content

                status_text.content = "Status: Extracting..."
                success, error = await self.thread_gw(self.extract_flaresolverr, temp_zip_path, self.flaresolverr_dir)
                
                if os.path.exists(temp_zip_path):
                    try:
                        os.remove(temp_zip_path)
                    except:
                        pass

                if not success: raise Exception(f"Extraction failed: {error}")
                
                status_text.content = "Status: Installed"
                self.log("FlareSolverr extracted successfully.", "SUCCESS")
                tab.toast(type="SUCCESS", title="FlareSolverr", description="Successfully installed.")
                status_text.content = "Status: Adding to Windows Startup..."
                
                success_startup, error_startup = await self.thread_gw(self.create_startup_shortcut, self.flaresolverr_exe, self.flaresolverr_dir)
                
                if success_startup:
                    self.log("Successfully added FlareSolverr to Windows Startup.", "SUCCESS")
                    tab.toast(type="SUCCESS", title="Windows Startup", description="FlareSolverr added to Windows Startup.")
                else:
                    self.log(f"Failed to add to startup: {error_startup}", "ERROR")
                    tab.toast(type="ERROR", title="Startup Error", description=f"Could not be added: {error_startup}")
                
                status_text.content = "Status: Starting FlareSolverr..."
                def launch_flaresolverr():
                    subprocess.Popen([self.flaresolverr_exe], cwd=self.flaresolverr_dir, creationflags=subprocess.CREATE_NO_WINDOW)
                try:
                    await self.thread_gw(launch_flaresolverr)
                    self.log("FlareSolverr process launched.", "SUCCESS")
                    tab.toast(type="SUCCESS", title="FlareSolverr", description="FlareSolverr is now running.")
                except Exception as launch_err:
                    self.log(f"Could not launch FlareSolverr automatically: {launch_err}", "WARNING")
                    tab.toast(type="INFO", title="FlareSolverr", description=f"Installed but could not auto-launch: {launch_err}")

                status_text.content = "Status: Installed (Starts with Windows)"
                self.config["flaresolverr_installed"] = True
                await self.save_config_gw()
                download_button.visible = False
                open_folder_button.visible = True
                if "flaresolverr_startup_toggle" in self.ui:
                    self.ui["flaresolverr_startup_toggle"].visible = True
                    self.ui["flaresolverr_startup_toggle"].checked = True
            except Exception as e:
                self.log(f"Failed to download/install FlareSolverr: {e}", "ERROR")
                status_text.content = f"Status: Installation Error — {e}"
                tab.toast(type="ERROR", title="Installation Error", description=str(e))
                
                if os.path.exists(temp_zip_path):
                    try: os.remove(temp_zip_path)
                    except: pass
                    
                download_button.loading = False
                download_button.disabled = False
                if "flaresolverr_manual_button" in self.ui:
                    self.ui["flaresolverr_manual_button"].visible = True
                    self.ui["flaresolverr_manual_instructions"].visible = True

        async def manual_install_flaresolverr(self, tab, status_text, download_button, manual_button, open_folder_button):
            FLARESOLVERR_ASSET_NAME = "flaresolverr_windows_x64.zip"
            FLARESOLVERR_RELEASES_URL = "https://github.com/FlareSolverr/FlareSolverr/releases/latest"
            downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
            zip_path = os.path.join(downloads_dir, FLARESOLVERR_ASSET_NAME)
            temp_zip = os.path.join(self.data_dir, "flaresolverr_temp.zip")

            webbrowser.open(FLARESOLVERR_RELEASES_URL)
            manual_button.disabled = True
            manual_button.loading = True
            status_text.content = f"Status: Waiting — download '{FLARESOLVERR_ASSET_NAME}' and place it in your Downloads folder."
            tab.toast(type="INFO", title="Manual Install", description=f"Place {FLARESOLVERR_ASSET_NAME} in Downloads when done.")

            max_wait, interval, elapsed = 600, 3, 0
            while elapsed < max_wait:
                if os.path.exists(zip_path):
                    break
                await asyncio.sleep(interval)
                elapsed += interval
                mins, secs = divmod(max_wait - elapsed, 60)
                status_text.content = f"Status: Waiting for zip in Downloads... ({mins}m {secs}s left)"
            else:
                status_text.content = "Status: Timed out — no zip found in Downloads."
                tab.toast(type="ERROR", title="Manual Install", description="No zip found in Downloads within 10 minutes.")
                manual_button.disabled = False
                manual_button.loading = False
                return

            try:
                status_text.content = "Status: Copying zip..."
                await self.thread_gw(shutil.copy2, zip_path, temp_zip)

                status_text.content = "Status: Extracting..."
                success, error = await self.thread_gw(self.extract_flaresolverr, temp_zip, self.flaresolverr_dir)

                if os.path.exists(temp_zip):
                    try: os.remove(temp_zip)
                    except: pass

                if not success:
                    raise Exception(f"Extraction failed: {error}")

                status_text.content = "Status: Starting FlareSolverr..."
                def _launch():
                    subprocess.Popen([self.flaresolverr_exe], cwd=self.flaresolverr_dir, creationflags=subprocess.CREATE_NO_WINDOW)
                try:
                    await self.thread_gw(_launch)
                    self.log("FlareSolverr process launched.", "SUCCESS")
                    tab.toast(type="SUCCESS", title="FlareSolverr", description="FlareSolverr is now running.")
                except Exception as le:
                    self.log(f"Could not launch FlareSolverr automatically: {le}", "WARNING")

                success_startup, error_startup = await self.thread_gw(self.create_startup_shortcut, self.flaresolverr_exe, self.flaresolverr_dir)
                if success_startup:
                    tab.toast(type="SUCCESS", title="Windows Startup", description="FlareSolverr added to Windows Startup.")
                else:
                    self.log(f"Failed to add to startup: {error_startup}", "ERROR")

                status_text.content = "Status: Installed (Starts with Windows)"
                self.config["flaresolverr_installed"] = True
                await self.save_config_gw()
                download_button.visible = False
                manual_button.visible = False
                if "flaresolverr_manual_instructions" in self.ui:
                    self.ui["flaresolverr_manual_instructions"].visible = False
                open_folder_button.visible = True
                if "flaresolverr_startup_toggle" in self.ui:
                    self.ui["flaresolverr_startup_toggle"].visible = True
                    self.ui["flaresolverr_startup_toggle"].checked = True

            except Exception as e:
                self.log(f"Manual install failed: {e}", "ERROR")
                status_text.content = f"Status: Manual install failed — {e}"
                tab.toast(type="ERROR", title="Manual Install Failed", description=str(e))
                manual_button.disabled = False
                manual_button.loading = False

        async def smart_message_fetch(self, message, client):
            bot_id = str(message.author.id)
            
            if bot_id in self.config.get("force_raw_fetch_bots", []):
                try:
                    self.log(f"Fetching full message via API for known complex bot: {message.author.name} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                    msg_data = await client.http.get_message(message.channel.id, message.id)
                    return True, msg_data
                except Exception as e:
                    self.log(f"API Fetch failed: {e} | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                    return False, message

            content_lower = (message.content or "").lower()
            embed_desc = ""
            if message.embeds:
                embed_desc = (message.embeds[0].description or "").lower()
            
            full_text = content_lower + " " + embed_desc
            is_potential_giveaway = any(k in full_text for k in self.config["detection_keywords"])
            
            if is_potential_giveaway and not message.components:
                msg_id = str(message.id)
                current_time = datetime.now().timestamp()

                keys_to_remove = [k for k, v in self.probed_messages_cache.items() if current_time - v > 300]
                for k in keys_to_remove: 
                    del self.probed_messages_cache[k]

                if msg_id in self.probed_messages_cache:
                    return False, message
                
                self.probed_messages_cache[msg_id] = current_time

                self.log(f"Suspicious message from {message.author.name}: Looks like GW but no components. Probing API... | Message ID: {message.id} | Account:{client.user.name}", "DEBUG")
                try:
                    raw_data = await client.http.get_message(message.channel.id, message.id)
                    
                    if raw_data.get('components'):
                        self.log(f"HIDDEN COMPONENTS DETECTED! Adding {message.author.name} ({bot_id}) to force_api list. | Account:{client.user.name}", "WARNING")
                        
                        if "force_raw_fetch_bots" not in self.config:
                            self.config["force_raw_fetch_bots"] = []
                        
                        if bot_id not in self.config["force_raw_fetch_bots"]:
                            self.config["force_raw_fetch_bots"].append(bot_id)
                            await self.save_config_gw()
                        
                        return True, raw_data
                    else:
                        self.log(f"Probe result: No components found in Raw Data. | Account:{client.user.name} | Message ID: {message.id}", "DEBUG")
                
                except Exception as e:
                    self.log(f"Probe API failed: {e} | Account:{client.user.name} | Message ID: {message.id}", "DEBUG")

            return False, message

        def find_ticket_channel(self, guild, client):
            if not guild: return None
            
            priority_keywords = ["claim", "prize", "premio", "reclamar", "ganador", "winner", "récompense", "ödül"]
            
            ticket_keywords = [
                "ticket", "tiquet", "support", "soporte", "ayuda", "help", "contact", 
                "apoyo", "ajuda", "assistance", "destek", "hilfe"
            ]

            open_keywords = ["open", "abrir", "crear", "create", "new", "nuevo"]

            candidates = []
            for channel in guild.text_channels:
                permissions = channel.permissions_for(guild.me)
                if not permissions.view_channel or not permissions.read_message_history:
                    continue
                
                chan_name = channel.name.lower().replace("-", " ").replace("_", " ")
                
                score = 0
                
                if any(pk == chan_name for pk in priority_keywords): score += 50
                elif any(tk == chan_name for tk in ticket_keywords): score += 30
                
                if any(pk in chan_name for pk in priority_keywords): score += 10
                if any(tk in chan_name for tk in ticket_keywords): score += 5
                
                if any(ok in chan_name for ok in open_keywords): score += 2
                
                if "log" in chan_name or "transcript" in chan_name or "closed" in chan_name:
                    score -= 50

                if score > 0:
                    candidates.append((score, channel))

            candidates.sort(key=lambda x: x[0], reverse=True)
            
            if candidates:
                best_channel = candidates[0][1]
                self.log(f"Smart Channel Search: Found potential ticket channel: #{best_channel.name} (Score: {candidates[0][0]}) | Account: {client.user.name}", "DEBUG")
                return str(best_channel.id)
            
            return None

        def has_explicit_ticket_instruction(self, text):
            if not text: return False
            text = text.lower()
            
            triggers = [
                "open a ticket", "create a ticket", "open ticket", "create ticket", "go to ticket",
                "claim in ticket", "claim via ticket", "support ticket", "ticket to claim",
                "abre un ticket", "crea un ticket", "abrir ticket", "crear ticket", "ve a ticket",
                "reclama en ticket", "soporte", "reclamar por ticket",
                "ouvrir un ticket", "créer un ticket", "allez dans ticket",
                "abrir ticket", "criar ticket", "vá para o ticket",
                "ticket öffnen", "ticket erstellen",
                "apri un ticket", "crea un ticket",
                "ticket aç", "destek talebi"
            ]
            
            action_words = ["open", "create", "make", "abrir", "crear", "hacer", "ouvrir", "claim", "reclamar"]
            target_words = ["ticket", "support", "soporte", "tiquet", "destek", "hilfe"]
            
            if any(phrase in text for phrase in triggers):
                return True
            
            has_action = any(a in text for a in action_words)
            has_target = any(t in text for t in target_words)
            
            return has_action and has_target

        # --- WIN HANDLER (shared between process_message and process_message_edit) ---
        async def _handle_win_detected(self, message, prize, client, source="new"):
            """Registers a win, activates claim standby, sends webhook and toast."""
            try:
                self.history[str(message.id)] = {
                    "type": "win_message",
                    "message_id": str(message.id),
                    "channel_id": str(message.channel.id),
                    "guild_id": str(message.guild.id) if message.guild else None,
                    "prize": prize,
                    "timestamp": datetime.now().isoformat(),
                    "detected_account": client.user.name,
                    "source": source
                }
                _create_task(self.save_history())
            except Exception:
                pass

            await self.update_stats("won", str(message.author.id), prize)
            source_label = " (Via Edit)" if source == "edit" else ""
            self.log(f"WIN DETECTED{source_label}! Prize: {prize}, Bot: {message.author.name} | Account:{client.user.name} | Message ID: {message.id}", "SUCCESS")

            if self.config.get("prize_claim_enabled", True):
                channel_id_str = str(message.channel.id)
                if channel_id_str not in self.pending_ticket_claims:
                    self.pending_ticket_claims[channel_id_str] = []

                already_pending = any(
                    c.get("winner_client_id") == client.user.id and c.get("prize") == prize
                    for c in self.pending_ticket_claims[channel_id_str]
                )

                if not already_pending:
                    self.pending_ticket_claims[channel_id_str].append({
                        "prize": prize,
                        "timestamp": datetime.now(),
                        "winner_client_id": client.user.id
                    })
                    self.log(f"Prize Claim: Standby activated on {message.channel.id} for '{prize}' | Account:{client.user.name}", "INFO")
                    _create_task(self.save_pending_ticket_claims())

            title_suffix = " (Edited)" if source == "edit" else ""
            note_line = "\n**Note:** Win detected via message edit." if source == "edit" else ""
            _create_task(self.send_unified_webhook(
                title=f"Giveaway Won!{title_suffix}",
                description=(f"**Prize:** {prize}\n"
                             f"**Bot:** {message.author.name}{note_line}"),
                color=0xFFD700,
                mention_type="win",
                footer_text=f"Giveaway Joiner V{__version__} • Win Detection",
                message=message,
                client=client
            ))
            if hasattr(self.bot, '_giveaway_joiner_tab'):
                label = "You won (Edit)" if source == "edit" else "You won"
                self.bot._giveaway_joiner_tab.toast(
                    type="SUCCESS",
                    title="Giveaway Won!",
                    description=f"{label}: {prize[:50]}{'...' if len(prize) > 50 else ''}"
                )

        # --- MAIN EVENT HANDLER ---
        async def join_worker(self):
            self.log("Join Worker started.", "DEBUG")
            while True:
                try:
                    if self._shutting_down:
                        break
                        
                    task_data = await self.join_queue.get()
                    
                    if self._shutting_down:
                        break
                    
                    # Create a parallel task for each join operation
                    _create_task(self.process_single_join_task(task_data))
                    
                    self.join_queue.task_done()

                except asyncio.CancelledError:
                    break
                except Exception as e:
                    self.log(f"Critical Error in Join Worker: {e}", "ERROR")
                    await asyncio.sleep(1)

        async def process_single_join_task(self, task_data):
            if self._shutting_down:
                return
                
            message = task_data["message"]
            client = task_data["client"]
            embed = task_data["embed"]
            prize = task_data["prize"]
            delay = task_data.get("delay", 0)
            method = task_data.get("method", "button")
            is_raw = task_data.get("is_raw", False)
            data_obj = task_data.get("data_obj", None)
            is_drop = task_data.get("is_drop", False)
            from_scan = task_data.get("from_scan", False)
            end_ts = task_data.get("end_ts", None)
            
            try:
                ping_wait_task = None
                humanization_enabled = self.config.get("advanced_humanization", False) and not is_drop and not from_scan
                
                if humanization_enabled:
                     timeout_val = task_data.get("override_humanization_timeout", None)
                     timeout_mins = float(timeout_val) if timeout_val else self.config.get("humanization_timeout_minutes", 10)

                     # Save Pending State (for restarts)
                     join_key = f"{message.id}_{client.user.id}"
                     now_ts = datetime.now().timestamp()
                     # If end_ts is available, prioritize it, otherwise use fixed timeout
                     remaining_gw_time = (end_ts - now_ts - 30) if end_ts else 999999
                     real_timeout = min(remaining_gw_time, timeout_mins * 60)
                     
                     target_wait_ts = now_ts + (timeout_mins * 60)
                     
                     self.pending_joins[join_key] = {
                         "message_id": str(message.id),
                         "channel_id": str(message.channel.id),
                         "client_id": str(client.user.id),
                         "end_ts": end_ts,
                         "target_wait_ts": target_wait_ts,
                         "prize": prize
                     }
                     await self.save_pending_joins()
                     
                     if real_timeout > 0:
                         def check_ping(m):
                             return m.channel.id == message.channel.id and (m.mention_everyone or len(m.role_mentions) > 0)
                         
                         self.log(f"Humanization: Listener started. Waiting for ping in #{client.get_channel(message.channel.id).name if client.get_channel(message.channel.id) else message.channel.id} (Timeout: {real_timeout:.0f}s) | Account: {client.user.name}", "INFO")
                         ping_wait_task = _create_task(client.wait_for('message', check=check_ping, timeout=real_timeout))

                # --- Initial Delay ---
                if delay > 0:
                    self.log(f"Join Worker: Waiting {delay:.1f}s... | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                    await asyncio.sleep(delay)

                # --- Humanization Resolution ---
                if humanization_enabled and ping_wait_task:
                    try:
                        # If ping happened during sleep, this returns immediately.
                        ping_msg = await ping_wait_task
                        self.log(f"Humanization: Ping detected! Proceeding to join... | Pinged by: {ping_msg.author.name} | Account: {client.user.name}", "INFO")
                        
                        # Small extra delay after ping (reaction time)
                        await asyncio.sleep(random.uniform(2, 5))
                        
                    except asyncio.TimeoutError:
                        self.log(f"Humanization: Timeout reached (no ping). Joining anyway... | Account: {client.user.name} | Message ID: {message.id}", "INFO")
                    except Exception as e:
                        self.log(f"Humanization Error: {e} | Account: {client.user.name} | Message ID: {message.id}", "ERROR")
                    
                    # Cleanup pending join record
                    if join_key in self.pending_joins:
                        del self.pending_joins[join_key]
                        await self.save_pending_joins()

                history_key = str(message.id)
                if history_key in self.history:
                    entry = self.history[history_key]
                    if client.user.name in entry.get("joined_accounts", []):
                        self.log(f"Join Worker: Account {client.user.name} already joined {history_key}. Skipping. | Message ID: {message.id}", "DEBUG")
                        self.processing_giveaways.discard((message.id, client.user.id))
                        return
                
                join_was_successful = False
                captcha_task = None
                
                if method == "reaction_only":
                        reaction_success, join_type = await self.add_giveaway_reaction(message, client, skip_delay=True)
                        if reaction_success:
                            join_was_successful = True
                            
                            # Refetch message to get updated data for probability
                            try:
                                await asyncio.sleep(1.5)
                                message = await message.channel.fetch_message(message.id)
                                embed = next(iter(gw_message_embeds(message)), embed)
                            except: pass

                            await self.update_stats("joined", str(message.author.id), prize)
                            prob_data = await self.record_joined_giveaway(message, embed, prize, client, entry_method="reaction")
                            self.log(f"Join Worker: Successfully joined via reaction: {prize[:50]}... | Message ID: {message.id} | Account: {client.user.name}", "SUCCESS")
                            
                            p_single, p_total, j_count, part_count = prob_data if prob_data else (None, None, 0, 0)
                            description_text = f"**Prize:** {prize}\n**Bot:** {message.author.name} (`{message.author.id}`)\n**Method:** Reaction"
                            
                            if join_type == "speculative":
                                description_text += "\n**Note:** Entry is speculative (First available reaction)."
                            
                            _create_task(self.send_unified_webhook(
                                title="Joined Giveaway (Reaction)!", 
                                description=description_text, 
                                color=0x00ff00, 
                                footer_text=f"Giveaway Joiner V{__version__} • Joined", 
                                message=message, embed=embed, show_fp_suggestion=True, client=client,
                                p_single=p_single, p_total=p_total, j_count=j_count, participants_count=part_count
                            ))
                            if hasattr(self.bot, '_giveaway_joiner_tab'):
                                self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Joined (Reaction)!", description=f"Prize: {prize[:30]}...")
                        else:
                            self.log(f"Join Worker: Failed to join via reaction: {prize[:50]}... | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                            await self.record_joined_giveaway(message, embed, prize, client, entry_method="reaction")
                            if not self.config.get("webhook_disable_fail_join", False):
                                _create_task(self.send_unified_webhook(
                                    title="Failed to Join Giveaway",
                                    description=(f"**Prize:** {prize}\n**Bot:** {message.author.name} (`{message.author.id}`)\n**Reason:** No giveaway reaction to add."),
                                    color=0xED4245, footer_text=f"Giveaway Joiner V{__version__} • Join failed", message=message, embed=embed, show_fp_suggestion=True, client=client
                                ))

                elif method == "button":
                    captcha_task = _create_task(self.wait_for_captcha_task(message, client))
                    
                    join_success = False
                    if is_raw and data_obj:
                        join_success = await self.click_giveaway_button(message, client, specific_components=data_obj.get('components'), allow_claim=is_drop)
                    else:
                        join_success = await self.click_giveaway_button(message, client, allow_claim=is_drop)
                    
                    if join_success:
                        join_was_successful = True
                        
                        async def handle_join_completion():
                            try:
                                issue_detected = await captcha_task
                                
                                if not issue_detected:
                                    msg_latest = message
                                    embed_latest = embed
                                    try:
                                        await asyncio.sleep(1.0)
                                        msg_latest = await message.channel.fetch_message(message.id)
                                        embed_latest = next(iter(gw_message_embeds(msg_latest)), embed_latest)
                                    except: pass

                                    await self.update_stats("joined", str(message.author.id), prize)
                                    prob_data = await self.record_joined_giveaway(msg_latest, embed_latest, prize, client, entry_method="button")
                                    self.log(f"Join Worker: Successfully joined via button: {prize[:50]}... | Message ID: {message.id} | Account: {client.user.name}", "SUCCESS")
                                    
                                    p_single, p_total, j_count, part_count = prob_data if prob_data else (None, None, 0, 0)
                                    description_text = f"**Prize:** {prize}\n**Bot:** {message.author.name} (`{message.author.id}`)\n**Method:** Button"

                                    _create_task(self.send_unified_webhook(
                                        title="Joined Giveaway!", 
                                        description=description_text, 
                                        color=0x00ff00, footer_text=f"Giveaway Joiner V{__version__} • Joined", message=msg_latest, embed=embed_latest, show_fp_suggestion=True, client=client,
                                        p_single=p_single, p_total=p_total, j_count=j_count, participants_count=part_count
                                    ))
                                    if hasattr(self.bot, '_giveaway_joiner_tab'):
                                        self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Giveaway Joined!", description=f"Prize: {prize[:30]} | Account: {client.user.name}")
                            except Exception as e:
                                self.log(f"Error in join completion: {e}", "ERROR")
                            finally:
                                self.processing_giveaways.discard((message.id, client.user.id))

                        _create_task(handle_join_completion())
                        return
                    else:
                        if captcha_task: captcha_task.cancel()
                        self.log(f"Join Worker: Button click failed - attempting reaction fallback | Message ID: {message.id} | Account: {client.user.name}", "INFO")
                        reaction_success, join_type = await self.add_giveaway_reaction(message, client, skip_delay=True)
                        if reaction_success:
                            join_was_successful = True
                            
                            # Refetch message to get updated data for probability
                            try:
                                await asyncio.sleep(1.5)
                                message = await message.channel.fetch_message(message.id)
                                embed = next(iter(gw_message_embeds(message)), embed)
                            except: pass

                            await self.update_stats("joined", str(message.author.id), prize)
                            prob_data = await self.record_joined_giveaway(message, embed, prize, client, entry_method="reaction")
                            self.log(f"Join Worker: Successfully joined via reaction fallback: {prize[:50]}... | Message ID: {message.id} | Account: {client.user.name}", "SUCCESS")
                            
                            p_single, p_total, j_count, part_count = prob_data if prob_data else (None, None, 0, 0)
                            description_text = f"**Prize:** {prize}\n**Bot:** {message.author.name} (`{message.author.id}`)\n**Method:** Reaction (Button Failed)"
                            
                            if join_type == "speculative":
                                description_text += "\n**Note:** Entry is speculative (First available reaction)."

                            _create_task(self.send_unified_webhook(
                                title="Joined Giveaway (Reaction Fallback)!", 
                                description=description_text, 
                                color=0xFFA500, footer_text=f"Giveaway Joiner V{__version__} • Joined (Fallback)", message=message, embed=embed, show_fp_suggestion=True, client=client,
                                p_single=p_single, p_total=p_total, j_count=j_count, participants_count=part_count
                            ))
                            if hasattr(self.bot, '_giveaway_joiner_tab'):
                                self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Joined (Fallback)!", description=f"Prize: {prize[:30]} | Account: {client.user.name}")
                        else:
                            self.log(f"Join Worker: Failed to join (both button and reaction): {prize[:50]}... | Message: {message.id} | Account: {client.user.name}", "ERROR")
                            await self.record_joined_giveaway(message, embed, prize, client, entry_method="reaction")
                            if not self.config.get("webhook_disable_fail_join", False):
                                _create_task(self.send_unified_webhook(
                                    title="Failed to Join Giveaway", 
                                    description=(f"**Prize:** {prize}\n**Bot:** {message.author.name} (`{message.author.id}`)\n**Reason:** Button click and reaction fallback failed."),
                                    color=0xFF0000, footer_text=f"Giveaway Joiner V{__version__} • Join Failure", message=message, embed=embed, show_fp_suggestion=True, client=client
                                ))
            except Exception as e:
                self.log(f"Error in join task execution: {e} | Message ID: {message.id} | Account: {client.user.name}", "ERROR")
                traceback.print_exc()
            finally:
                self.processing_giveaways.discard((message.id, client.user.id))

        async def process_message(self, message, client, from_scan=False):
            if not client.is_ready() or not client.user:
                self.log(f"Ignored message for {client.user.name}: Client not ready.", "DEBUG")
                return

            if self.stats is not None:
                self.stats["total_scanned"] = self.stats.get("total_scanned", 0) + 1
                if self.stats["total_scanned"] % 1000 == 0:
                    self.refresh_ui_text()

            try:
                join_was_successful = False
                if not self.config:
                    return
                
                # --- PRIZE CLAIM SYSTEM ---
                channel_id_str = str(message.channel.id)

                if not self.config.get("prize_claim_enabled", True):
                    pass
                elif client.user.id != self.bot.user.id and not self.config.get("enable_alts_for_claiming", False):
                    pass
                elif channel_id_str in self.pending_ticket_claims:
                    claims_list = self.pending_ticket_claims[channel_id_str]
                    my_claim = None

                    for claim in claims_list:
                        if claim.get("winner_client_id") == client.user.id:
                            my_claim = claim
                            break
                    
                    if my_claim:
                        timeout_seconds = self.config.get("ticket_wait_timeout", 3600)
                        
                        if (datetime.now() - my_claim["timestamp"]).total_seconds() > timeout_seconds:
                            if my_claim in claims_list:
                                claims_list.remove(my_claim)
                            if not claims_list:
                                del self.pending_ticket_claims[channel_id_str]
                            self.log(f"Prize Claim: Expired claim on channel {message.channel.id} for {client.user.name} | Message ID: {message.id}", "DEBUG")
                            _create_task(self.save_pending_ticket_claims())
                        
                        else:
                            full_msg_content = (message.content or "") + " "
                            claim_embeds = gw_message_embeds(message)
                            if claim_embeds:
                                full_msg_content += (claim_embeds[0].description or "")
                            full_msg_content = full_msg_content.lower()

                            target_channel_id = self.parse_channel_link(message.content)
                            if not target_channel_id and claim_embeds and claim_embeds[0].description:
                                target_channel_id = self.parse_channel_link(claim_embeds[0].description)

                            if not target_channel_id and message.guild:
                                if self.has_explicit_ticket_instruction(full_msg_content):
                                    self.log(f"Prize Claim: Ticket instruction detected. Running smart search... | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                                    target_channel_id = self.find_ticket_channel(message.guild, client)
                                else:
                                    if self.has_dm_instruction(full_msg_content):
                                        self.log(f"Prize Claim: Ignoring ticket search (DM instruction detected). | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                                    else:
                                        self.log(f"Prize Claim: No explicit ticket instruction found. | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")

                            is_privileged = message.author.bot or (message.guild and message.author.guild_permissions and message.author.guild_permissions.manage_messages)
                            
                            ticket_action_taken = False

                            if target_channel_id and is_privileged:
                                ticket_action_taken = True
                                prize = my_claim["prize"]
                                self.log(f"Prize Claim: Ticket instruction detected for '{prize}' in channel <#{target_channel_id}> | Message ID: {message.id} | Account:{client.user.name}", "INFO")
                                
                                if my_claim in claims_list:
                                    claims_list.remove(my_claim)
                                if not claims_list:
                                    del self.pending_ticket_claims[channel_id_str]
                                _create_task(self.save_pending_ticket_claims())

                                if self.config.get("auto_claim_ticket_enabled", True):
                                    self.log(f"Prize Claim: Auto-Claim ENABLED. Running weighted click...", "DEBUG")
                                    status, new_ticket_id = await self.find_and_click_weighted_ticket(target_channel_id, prize, message, client)
                                    
                                    desc_parts = [f"**Prize:** {prize}", f"**Server:** {message.guild.name if message.guild else 'DM'}"]
                                    title_str = "Ticket Action Required!"
                                    color_hex = 0xFFA500
                                    mention = "manual_ticket"

                                    if status == "success":
                                        self.log(f"Prize Claim: Auto-Claim SUCCEEDED. | Message ID: {message.id} | Account:{client.user.name}", "SUCCESS")
                                        title_str = "Auto-Claimed Ticket!"
                                        color_hex = 0x00FF00
                                        mention = "none"
                                        if new_ticket_id:
                                            desc_parts.append(f"**Ticket Opened In:** <#{new_ticket_id}>")
                                            if self.config.get("auto_claim_send_message", False):
                                                message_to_send = self.config.get("auto_claim_message", "").strip()
                                                if message_to_send:
                                                    try:
                                                        await asyncio.sleep(random.uniform(2.0, 4.0)) 
                                                        new_channel = await client.fetch_channel(int(new_ticket_id))
                                                        await new_channel.send(message_to_send)
                                                        desc_parts.append(f"*Successfully sent auto-claim message!*")
                                                    except Exception as e:
                                                        self.log(f"Auto-Claim: Error sending message: {e} | Message ID: {message.id} | Account:{client.user.name}", "ERROR")
                                                        desc_parts.append(f"*Failed to send message.*")
                                        else:
                                            desc_parts.append(f"**Ticket Panel:** <#{target_channel_id}>")
                                    
                                    elif status == "limit_reached":
                                        title_str = "Auto-Claim Failed: Limit Reached"
                                        desc_parts.append(f"**Ticket Panel:** <#{target_channel_id}>\n\n*Please close your existing ticket.*")
                                    
                                    else:
                                        desc_parts.append(f"*(Auto-Claim failed to find a valid button.)*\n\n**Open Ticket In:** <#{target_channel_id}>")

                                    _create_task(self.send_unified_webhook(
                                        title=title_str, 
                                        description="\n".join(desc_parts), 
                                        color=color_hex, mention_type=mention, 
                                        footer_text=f"Giveaway Joiner V{__version__} • Auto-Claim", 
                                        message=message, 
                                        client=client
                                    ))
                                    return

                                else: # Auto-claim disabled
                                    self.log(f"Prize Claim: Auto-Claim DISABLED. | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                                    _create_task(self.send_unified_webhook(
                                        title="Ticket Action Required!", 
                                        description=(f"**Prize:** {prize}\n"
                                        f"**Open Ticket In:** <#{target_channel_id}>"), 
                                        color=0xFFA500, 
                                        mention_type="manual_ticket", 
                                        footer_text=f"Giveaway Joiner V{__version__} • Prize Claim", 
                                        message=message, 
                                        client=client
                                    ))
                                return

                            # --- BLOCK 2: DM ATTEMPT ---
                            if not ticket_action_taken and self.config.get("auto_claim_dm_enabled", False):
                                full_text = (message.content or "") + " " + (claim_embeds[0].description or "" if claim_embeds else "")
                                
                                if self.has_dm_instruction(full_text):
                                    self.log(f"Prize Claim: DM instruction detected. Attempting Auto-DM... | Account: {client.user.name}", "INFO")
                                    
                                    prize = my_claim["prize"]
                                    status, target = await self.attempt_auto_dm_claim(message, client, prize)
                                    
                                    if status == "success":
                                        if my_claim in claims_list: claims_list.remove(my_claim)
                                        if not claims_list: del self.pending_ticket_claims[channel_id_str]
                                        _create_task(self.save_pending_ticket_claims())

                                        target_desc = f"{target.mention} (`{target.name}`)" if target else "Unknown User"
                                        msg_content = self.config.get('auto_claim_message', 'Hello...')

                                        _create_task(self.send_unified_webhook(
                                            title="Auto-Claimed via DM!", 
                                            description=f"**Prize:** {prize}\n**Sent DM to:** {target_desc}\n**Message:** *{msg_content}*", 
                                            color=0x00FF00, 
                                            mention_type="none", 
                                            footer_text=f"Giveaway Joiner V{__version__} • Auto-DM", 
                                            message=message, 
                                            client=client
                                        ))
                                        return 
                                    
                                    elif status == "failed":
                                        target_name = target.name if target else "User"
                                        _create_task(self.send_unified_webhook(
                                            title="Auto-DM Failed", 
                                            description=f"**Prize:** {prize}\nTried to DM **{target_name}** but failed (DMs Closed?).\n\n**Action Required:** Please DM them manually.", 
                                            color=0xFF0000, 
                                            mention_type="manual_ticket", 
                                            message=message, 
                                            client=client
                                        ))
                                        return
                                    
                                    else:
                                        self.log(f"Prize Claim: DM instruction detected ('{message.content}') but Auto-DM is DISABLED in settings.", "WARNING")

                # --- GLOBAL CHECKS ---
                if not self.config["enabled"]: return
                
                if message.author.id == client.user.id: return
                
                # Server exclusion
                if message.guild and str(message.guild.id) in getattr(self, 'excluded_servers_set', set()):
                    return
                
                if str(message.channel.id) in self.config.get("excluded_channels", []):
                    return

                if hasattr(message, 'flags') and message.flags:
                    flags_int = message.flags.value if hasattr(message.flags, 'value') else message.flags
                    if isinstance(flags_int, int) and (flags_int & 64): return

                blacklisted_names = self.config.get("blacklisted_bot_names", [])
                if blacklisted_names and message.author.bot:
                    author_name_lower = message.author.name.lower()
                    if any(n in author_name_lower for n in blacklisted_names):
                        return

                dyno_bot_id = self.KNOWN_BOT_IDS["DYNO"]
                dyno_is_monitored = dyno_bot_id in self.config["monitored_bots"]
                is_monitored_bot = str(message.author.id) in self.config["monitored_bots"]
                is_dyno_webhook = (dyno_is_monitored and message.author.bot and message.author.name.lower() == "dyno")

                if not is_monitored_bot and not is_dyno_webhook:
                    # --- AUTO-DISCOVER BOTS ---
                    if self.config.get("auto_discover_bots", False) and message.author.bot and gw_message_embeds(message):
                        bot_id = str(message.author.id)
                        blacklisted = self.config.get("blacklisted_bot_ids", [])
                        
                        # Skip if already blacklisted
                        if bot_id in blacklisted:
                            return
                        
                        # Only discover in channels that look like giveaway channels
                        channel_name = (message.channel.name if hasattr(message.channel, 'name') else "").lower()
                        gw_channel_keywords = self.config.get("detection_keywords", [])
                        is_gw_channel = any(kw.lower() in channel_name for kw in gw_channel_keywords)
                        
                        if is_gw_channel:
                            for embed in gw_message_embeds(message):
                                is_gw, confidence, detected_prize = self.is_giveaway_embed(embed, message, client)
                                if is_gw and confidence >= 0.7:
                                    # Auto-add this bot
                                    self.config["monitored_bots"].append(bot_id)
                                    await self.save_config_gw()
                                    
                                    # Update cache
                                    bot_name = message.author.name
                                    bot_avatar = message.author.avatar.url if message.author.avatar else "https://cdn.discordapp.com/embed/avatars/0.png"
                                    self.bot_cache[bot_id] = {"bot_name": bot_name, "avatar_url": bot_avatar}
                                    await self.save_bot_cache()
                                    self.populate_bot_table_from_cache()
                                    
                                    self.log(f"Auto-Discovery: Added new giveaway bot: {bot_name} ({bot_id}) | Channel: #{channel_name} | Confidence: {confidence:.0%}", "SUCCESS")
                                    
                                    _create_task(self.send_unified_webhook(
                                        title="New Giveaway Bot Discovered!",
                                        description=(f"**Bot:** {bot_name}\n"
                                                    f"**Bot ID:** `{bot_id}`\n"
                                                    f"**Confidence:** {confidence:.0%}\n"
                                                    f"**Channel:** #{channel_name}\n"
                                                    f"**Server:** {message.guild.name if message.guild else 'DM'}\n\n"
                                                    f"*This bot was automatically added to your monitored list.*\n"
                                                    f"*If this is not a giveaway bot, remove it in the UI and it won't be added again.*"),
                                        color=0x9B59B6,
                                        footer_text=f"Giveaway Joiner V{__version__} • Auto-Discovery"
                                    ))
                                    
                                    if hasattr(self.bot, '_giveaway_joiner_tab'):
                                        self.bot._giveaway_joiner_tab.toast(type="SUCCESS", title="Bot Discovered!", description=f"Added: {bot_name}")
                                    
                                    is_monitored_bot = True
                                    break
                    
                    if not is_monitored_bot:
                        return
                
                is_raw, data_obj = await self.smart_message_fetch(message, client)
                
                has_components = False
                if is_raw: has_components = len(data_obj.get('components', [])) > 0
                else: has_components = message.components and len(message.components) > 0
                if has_components and not message.embeds:
                    has_components = bool(gw_collect_buttons(data_obj.get('components') if is_raw else message.components))

                if (is_dyno_webhook or str(message.author.id) == dyno_bot_id) and message.content:
                    if "uploaded a new video" in message.content.lower():
                        self.log(f"Skipping Dyno FP (YouTube): {message.content[:60]}...", "INFO")
                        return
                
                if str(message.author.id) == self.KNOWN_BOT_IDS["GIVEAWAY_BOAT"]:
                    msg_content = message.content or ""
                    if is_raw and not msg_content:
                        msg_content = data_obj.get("content", "") or ""
                    
                    if "review your giveaway" in msg_content.lower():
                        self.log(f"Skipping Giveaway Boat FP (Review Template): {msg_content[:60]}... | Account:{client.user.name}", "INFO")
                        return
                    
                    template_buttons = {"edit", "start", "cancel"}
                    btn_source = data_obj.get("components", []) if is_raw else message.components
                    btn_labels = {b["label"].strip().lower() for b in gw_collect_buttons(btn_source) if b["label"].strip()}
                    
                    if template_buttons.issubset(btn_labels):
                        self.log(f"Skipping Giveaway Boat FP (Creation Template - buttons: {btn_labels}): Message ID: {message.id} | Account:{client.user.name}", "INFO")
                        return

                # --- WIN DETECTION ---
                if self.config.get("auto_detect_wins", True) and str(message.id) not in self.history:
                    is_win, prize = False, None
                    win_embeds = gw_message_embeds(message)
                    if win_embeds:
                        for emb in win_embeds:
                            is_win, prize = await self.is_win_message(message, emb, client)
                            if is_win: break
                    else:
                        is_win, prize = await self.is_win_message(message, None, client)

                    if is_win:
                        ignore_win = False
                        try:
                            msg_dt = message.created_at.replace(tzinfo=None)
                            now_dt = datetime.utcnow()
                            age = (now_dt - msg_dt).total_seconds()
                            if age > 43200:
                                self.log(f"Ignored old win message ({int(age)}s old). Prize: {prize}", "DEBUG")
                                ignore_win = True
                        except: pass

                        if not ignore_win:
                            if await self.was_win_recently_detected(message.channel.id, prize, client.user.name):
                                self.log(f"Duplicate win detected (ignored): {prize} | Message ID: {message.id}", "DEBUG")
                                ignore_win = True

                        if not ignore_win:
                            await self._handle_win_detected(message, prize, client, source="new")
                            return

                # --- GIVEAWAY DETECTION ---
                raw_components = data_obj.get('components') if is_raw and isinstance(data_obj, dict) else None
                gw_embeds = gw_message_embeds(message, raw_components)
                if not gw_embeds: return
                _srv_id = message.guild.id if message.guild else "DM"
                self.log(f"Processing message from {message.author.name} ({message.author.id}) | Server ID: {_srv_id} | Channel ID: {message.channel.id} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                
                for embed in gw_embeds:
                    is_giveaway, confidence, prize = self.is_giveaway_embed(embed, message, client, raw_components=raw_components)
                    if is_giveaway:
                        history_key = str(message.id)
                        if history_key in self.history:
                            entry = self.history[history_key]
                            if client.user.name in entry.get("joined_accounts", []):
                                self.log(f"Account: {client.user.name} already joined {history_key}. Skipping.", "DEBUG")
                                continue
                        await self.update_stats("detected", str(message.author.id), prize)
                        server_name = message.guild.name if message.guild else "DM"
                        server_id = message.guild.id if message.guild else "DM"
                        self.log(f"Giveaway detected! Server: {server_name} ({server_id}) | Channel ID: {message.channel.id} | Bot: {message.author.name} ({message.author.id}) | Message ID: {message.id} | Prize: {prize[:50]}... | Confidence: {confidence:.2f} | Account: {client.user.name}", "INFO")
                        
                        if not self.passes_blacklist_filter(prize):
                            await self.update_stats("filtered", str(message.author.id))
                            await self.record_joined_giveaway(message, embed, prize, client)
                            continue
                                                
                        if is_dyno_webhook and not has_components:
                            dyno_link = "dyno.gg/giveaway"
                            embed_url_dyno = getattr(embed, 'url', None) or ""
                            embed_desc_dyno = getattr(embed, 'description', None) or ""
                            embed_fields_dyno = " ".join((self._safe_field_val(f) or "") for f in (embed.fields or []))
                            msg_content_dyno = message.content or ""
                            has_dyno_link = (dyno_link in embed_url_dyno or dyno_link in embed_desc_dyno
                                             or dyno_link in embed_fields_dyno or dyno_link in msg_content_dyno)
                            if not has_dyno_link:
                                self.log(f"Dyno FP (no dyno.gg/giveaway link): skipping | Account: {client.user.name}", "INFO")
                                continue
                            self.log(f"Dyno giveaway (no button) detected: {prize} | Account: {client.user.name}", "INFO")
                            gw_url = embed_url_dyno or None
                            desc_parts_dyno = [f"A giveaway from **{message.author.name}** has no join button.", "**Must join manually.**", f"\n**Prize:** {prize}"]
                            if gw_url: desc_parts_dyno.append(f"\n**[Click Here to Join]({gw_url})**")
                            _create_task(self.send_unified_webhook(
                                title="Manual Join Required", 
                                description="\n".join(desc_parts_dyno), 
                                color=0xFFA500, mention_type="manual_join", 
                                footer_text=f"Giveaway Joiner V{__version__} • Manual", 
                                message=message, 
                                embed=embed, 
                                show_fp_suggestion=True, 
                                client=client
                            ))
                            await self.update_stats("filtered", str(message.author.id))
                            await self.record_joined_giveaway(message, embed, prize, client)
                            continue
                        
                        if self.config["require_button"] and not has_components:
                            self.log(f"No buttons - queueing reaction fallback for: {prize} | Message ID: {message.id} | Account: {client.user.name}", "DEBUG")
                            method = "reaction_only"
                        else:
                            method = "button"

                        if (message.id, client.user.id) in self.processing_giveaways:
                             self.log(f"Giveaway {message.id} is already in queue for {client.user.name}. Skipping.", "DEBUG")
                             continue

                        # --- DELAY LOGIC ---
                        # Reconstruct embed content for searching
                        embed_text = ""
                        if embed.title: embed_text += str(embed.title) + " "
                        if embed.description: embed_text += str(embed.description) + " "
                        if embed.fields:
                            for field in embed.fields:
                                if hasattr(field, 'name') and field.name: embed_text += f"{field.name} "
                                if hasattr(field, 'value') and field.value: embed_text += f"{field.value} "

                        is_drop = any(kw in embed_text.lower() for kw in ["drop", "first one to react", "first to react", "fastest"])
                        
                        if self.config.get("ignore_drop_delay", False) and is_drop:
                            self.log(f"Drop detected: Ignoring delay for {prize[:30]}... | Account: {client.user.name}", "INFO")
                            total_delay = 0
                        else:
                            base_delay = random.uniform(self.config["join_delay_min"], self.config["join_delay_max"])
                            extra_delay = 0
                            try:
                                if client.user.id == self.main_bot_id:
                                    extra_delay = 0
                                else:
                                    active_accounts = list(self.running_clients.keys())
                                    if client.user.name in active_accounts:
                                        index = active_accounts.index(client.user.name)
                                        base_interval = random.uniform(1.5, 3.5)
                                        jitter = random.uniform(-0.5, 0.5)
                                        extra_delay = (index * base_interval) + jitter
                            except:
                                pass
                            
                            total_delay = base_delay + extra_delay

                        # --- SMART COOLDOWN ADJUSTMENT ---
                        try:
                            # Search for timestamp
                            ts_patterns = [r"<t:(\d+):[RFfDdTt]>", r"ends?:?\s*<t:(\d+)", r"termina:?\s*<t:(\d+)"]
                            remaining_s = None
                            end_ts = None
                            
                            for pat in ts_patterns:
                                m = re.search(pat, embed_text, re.IGNORECASE)
                                if m:
                                    end_ts = int(m.group(1))
                                    end_dt = datetime.fromtimestamp(end_ts)
                                    now_dt = datetime.now()
                                    if end_dt > now_dt:
                                        remaining_s = (end_dt - now_dt).total_seconds()
                                    break
                            
                            if remaining_s is not None and remaining_s > 0:
                                if total_delay > remaining_s:
                                    original_delay = total_delay
                                    total_delay = remaining_s / 2
                                    self.log(f"Smart Cooldown: Reduced delay from {original_delay:.1f}s to {total_delay:.1f}s (Giveaway ends in {remaining_s:.1f}s) | Account: {client.user.name}", "INFO")
                        except Exception as e:
                            self.log(f"Smart Cooldown Error: {e}", "DEBUG")

                        task_data = {
                            "message": message,
                            "client": client,
                            "embed": embed,
                            "prize": prize,
                            "delay": total_delay,
                            "method": method,
                            "is_raw": is_raw,
                            "data_obj": data_obj,
                            "is_drop": is_drop,
                            "from_scan": from_scan,
                            "end_ts": end_ts
                        }
                        
                        self.processing_giveaways.add((message.id, client.user.id))
                        self.join_queue.put_nowait(task_data)
                        self.log(f"Queued giveaway join ({method}): {prize[:30]}... | ID: {message.id} | Delay: {total_delay:.1f}s | Account: {client.user.name}", "INFO")
                        return True
                        
            except Exception as e:
                self.log(f"Error in process_message | Account: {client.user.name}: {str(e)}\n{traceback.format_exc()}", "ERROR")
                traceback.print_exc()

            return False

        async def process_message_edit(self, before, after, client):
            if not self.config.get("enabled", False): return
            if not self.config.get("auto_detect_wins", True): return
            if after.author.id == client.user.id: return
            
            # Server exclusion
            if after.guild and str(after.guild.id) in getattr(self, 'excluded_servers_set', set()): return
            if str(after.channel.id) in self.config.get("excluded_channels", []): return

            is_tracked_giveaway = str(after.id) in self.history

            # Only check monitored bots or Dyno, OR if we know this giveaway
            dyno_bot_id = self.KNOWN_BOT_IDS["DYNO"]
            is_monitored_bot = str(after.author.id) in self.config["monitored_bots"]
            is_dyno_webhook = (dyno_bot_id in self.config["monitored_bots"] and after.author.bot and after.author.name.lower() == "dyno")

            if not is_monitored_bot and not is_dyno_webhook and not is_tracked_giveaway:
                return

            # Win Detection Logic
            is_win, prize = False, None
            after_embeds = gw_message_embeds(after)
            if after_embeds:
                for emb in after_embeds:
                    is_win, prize = await self.is_win_message(after, emb, client)
                    if is_win: break
            else:
                is_win, prize = await self.is_win_message(after, None, client)
            
            if is_win:
                if str(after.id) in self.history:
                    entry = self.history[str(after.id)]
                    if entry.get("type") == "win_message":
                        return

                if await self.was_win_recently_detected(after.channel.id, prize, client.user.name):
                    self.log(f"Duplicate win detected (Edit ignored): {prize} | Message ID: {after.id}", "DEBUG")
                    return

                await self._handle_win_detected(after, prize, client, source="edit")

        # --- UI SYNC (native Nighty controls only: CUI does not render on mobile) ---
        def schedule_dashboard_push(self, delay=1.2):
            """Coalesce frequent stat changes into one UI update."""
            if getattr(self, "_dash_push_pending", False) or self._shutting_down:
                return
            self._dash_push_pending = True

            async def _later():
                try:
                    await asyncio.sleep(delay)
                finally:
                    self._dash_push_pending = False
                self.push_dashboard()

            if _create_task(_later()) is None:
                self._dash_push_pending = False

        @staticmethod
        def _ui_set(element, attr, value):
            """Only send changes (each assignment is a round-trip to the page)."""
            if element is None:
                return
            if attr == "content" and not str(value or "").strip():
                value = "—"  # Nighty rejects empty Text content
            try:
                if getattr(element, attr, None) != value:
                    setattr(element, attr, value)
            except Exception:
                pass

        def _account_online(self, username):
            data = self.running_clients.get(username) or {}
            client = data.get("client")
            try:
                return bool(client is not None and client.is_ready() and getattr(client, "user", None))
            except Exception:
                return False

        def build_dashboard_state(self):
            s = self.stats or {}
            today = datetime.now().strftime("%Y-%m-%d")
            daily = (s.get("daily_stats") or {}).get(today, {}) or {}
            enabled = bool(self.config.get("enabled", False))
            accounts = [name for name, data in self.tokens.items() if data.get("valid", True)]
            online = sum(1 for name in self.tokens if self._account_online(name))
            bots = len(set(self.config.get("monitored_bots", [])))
            detected = int(s.get("total_detected", 0) or 0)
            joined = int(s.get("total_joined", 0) or 0)
            won = int(s.get("total_won", 0) or 0)

            if getattr(self, "_starting", False):
                status = "starting"
            elif enabled:
                status = "running"
            else:
                status = "stopped"

            parts = []
            if status == "running":
                parts.append(f"{online}/{len(accounts)} account{'s' if len(accounts) != 1 else ''} online")
            else:
                parts.append(f"{len(accounts)} account{'s' if len(accounts) != 1 else ''}")
            parts.append(f"{bots} bot{'s' if bots != 1 else ''} watched")
            if self.is_scanning:
                parts.append("scanning…")
            last = s.get("last_giveaway")
            if last:
                try:
                    delta = (datetime.now() - datetime.fromisoformat(last)).total_seconds()
                    parts.append(f"last join {self._human_remaining(delta)} ago")
                except Exception:
                    pass

            tiles = [
                {"label": "Joined", "value": gw_fmt_num(joined), "sub": f"+{daily.get('joined', 0)} today"},
                {"label": "Won", "value": gw_fmt_num(won), "sub": f"+{daily.get('won', 0)} today"},
                {"label": "Detected", "value": gw_fmt_num(detected), "sub": f"{(joined / max(detected, 1)) * 100:.0f}% joined"},
                {"label": "Filtered", "value": gw_fmt_num(s.get("total_filtered", 0)), "sub": "skipped / blocked"},
                {"label": "Captchas", "value": gw_fmt_num(s.get("total_captchas", 0)), "sub": "needed verification"},
                {"label": "Analyzed", "value": gw_fmt_num(s.get("total_scanned", 0)), "sub": "messages checked"},
            ]
            return {
                "status": status,
                "substatus": " · ".join(parts),
                "scanning": bool(self.is_scanning),
                "tiles": tiles,
                "feed": list((s.get("recent_activity") or [])[:25]),
            }


        def push_dashboard(self):
            ui = self.ui
            if "dash_power" not in ui:
                return
            try:
                st = self.build_dashboard_state()
                status = st["status"]
                running, starting = status == "running", status == "starting"

                # Hero, tiles and feed are CUI elements: send them one JSON state
                now = time.time()
                feed = []
                for entry in st["feed"][:8]:
                    ago = self._human_remaining(now - float(entry.get("ts") or now))
                    meta = [x for x in (entry.get("prize"), entry.get("where"), entry.get("account")) if x]
                    meta.append(f"{ago} ago")
                    feed.append({
                        "k": entry.get("kind") or "info",
                        "t": entry.get("title", ""),
                        "m": " · ".join(meta),
                    })
                gwj_push_state({
                    "status": status,
                    "label": {"running": "Running", "starting": "Starting…"}.get(status, "Stopped"),
                    "sub": st["substatus"],
                    "tiles": [{"v": t["value"], "s": t["sub"]} for t in st["tiles"]],
                    "feed": feed,
                })

                power = ui["dash_power"]
                self._ui_set(power, "label", "Stop joiner" if running else ("Starting…" if starting else "Start joiner"))
                self._ui_set(power, "color", "danger" if running else "success")
                self._ui_set(power, "disabled", starting)
                scan = ui["dash_scan"]
                self._ui_set(scan, "label", "Scanning…" if st["scanning"] else "Scan for missed giveaways")
                self._ui_set(scan, "disabled", bool(st["scanning"]) or not running)
            except Exception as e:
                self.log(f"Dashboard update failed: {e}", "DEBUG")

        def push_list(self, name, items):
            """Fill a native Select used as a list (pick an item, then press Remove)."""
            entry = self.ui.get(f"list:{name}")
            if not entry:
                return
            default_avatar = "https://cdn.discordapp.com/embed/avatars/0.png"
            titles, rows = {}, []
            for it in items:
                item_id = str(it["id"])
                label = f"{it['title']}  ·  {it['pill']}" if it.get("pill") else it["title"]
                row = {"id": item_id, "title": label, "iconUrl": it.get("avatar") or default_avatar}
                if it.get("action"):
                    titles[item_id] = it["title"]  # only removable items can be picked
                else:
                    row["disabled"] = True
                rows.append(row)
            if not rows:
                rows = [{"id": "none", "title": entry.get("empty", "Nothing here yet."), "iconUrl": default_avatar, "disabled": True}]
            entry["titles"].clear()
            entry["titles"].update(titles)
            try:
                entry["select"].items = rows
                if entry["selected"].get("id") not in titles:
                    entry["reset"]()
            except Exception as e:
                self.log(f"List update failed ({name}): {e}", "DEBUG")

        def push_accounts(self):
            default_avatar = "https://cdn.discordapp.com/embed/avatars/0.png"
            items = []
            for username, data in self.tokens.items():
                is_main = bool(data.get("is_main"))
                if not data.get("valid", True):
                    pill = "invalid token"
                elif self._account_online(username):
                    pill = "online"
                elif self.config.get("enabled", False):
                    pill = "connecting"
                else:
                    pill = "idle"
                items.append({
                    "id": username,
                    "title": f"{username} (main)" if is_main else username,
                    "avatar": data.get("avatar_url") or default_avatar,
                    "pill": pill,
                    "action": None if is_main else "remove",
                })
            items.sort(key=lambda it: (it["action"] is not None, it["title"].lower()))
            self.push_list("accounts", items)

        def push_bots(self):
            default_avatar = "https://cdn.discordapp.com/embed/avatars/0.png"
            bot_stats = (self.stats or {}).get("bot_stats", {}) or {}
            items = []
            for bot_id in set(self.config.get("monitored_bots", [])):
                cached = self.bot_cache.get(bot_id, {}) or {}
                name = cached.get("name") or cached.get("bot_name") or f"Bot {bot_id}"
                st = bot_stats.get(bot_id, {}) or {}
                items.append({
                    "id": bot_id,
                    "title": name,
                    "avatar": cached.get("avatar_url") or default_avatar,
                    "pill": f"{st.get('joined', 0)} joined" if st.get("detected") else "none yet",
                    "action": "remove",
                })
            items.sort(key=lambda it: it["title"].lower())
            self.push_list("bots", items)

        def push_all_ui(self):
            self.push_dashboard()
            self.push_accounts()
            self.push_bots()

        async def update_token_table_ui(self):
            self.push_accounts()

        def populate_bot_table_from_cache(self):
            self.push_bots()

        async def update_token_select_list(self):
            self.push_accounts()

        async def verify_bot_cache(self):
            await asyncio.sleep(5)
            self.log("Verifying bot cache", "DEBUG")
            default_avatar = "https://cdn.discordapp.com/embed/avatars/0.png"
            cache_updated = False
            for bot_id in list(self.config.get("monitored_bots", [])):
                try:
                    user = await self.bot.fetch_user(int(bot_id))
                    new_name = user.name
                    new_avatar_url = user.avatar.url if user.avatar else default_avatar
                    cached = self.bot_cache.get(bot_id, {}) or {}
                    if new_name != (cached.get("name") or cached.get("bot_name")) or new_avatar_url != cached.get("avatar_url"):
                        self.bot_cache[bot_id] = {"name": new_name, "avatar_url": new_avatar_url}
                        cache_updated = True
                    await asyncio.sleep(.2)
                except (discord.NotFound, discord.HTTPException, ValueError):
                    pass
                except Exception as e:
                    self.log(f"Error verifying bot cache for {bot_id}: {e}", "ERROR")
            if cache_updated:
                await self.save_bot_cache()
            self.push_bots()

        async def update_server_list_from_all_clients(self):
            select = self.ui.get("excluded_servers_select")
            if not select:
                return
            default_icon = "https://cdn.discordapp.com/embed/avatars/0.png"
            all_servers = {}
            clients = [self.bot] + [d.get("client") for d in self.running_clients.values()]
            for client in clients:
                if client is None:
                    continue
                try:
                    for server in client.guilds:
                        all_servers[server.id] = server
                except Exception:
                    continue

            excluded_ids = set(str(x) for x in self.config.get("excluded_servers", []))
            rows = []
            for server_id, server in all_servers.items():
                rows.append({
                    "id": str(server_id),
                    "title": server.name,
                    "iconUrl": server.icon.url if server.icon else default_icon,
                })
            for sid in excluded_ids:
                if not any(r["id"] == sid for r in rows):
                    rows.append({"id": sid, "title": f"Server {sid} (not cached)", "iconUrl": default_icon})
            rows.sort(key=lambda r: (r["id"] not in excluded_ids, r["title"].lower()))
            full = [{"id": "select_server", "title": "Select servers to exclude"}] + rows
            select.items = full
            select._full_list = full
            select.selected_items = sorted(excluded_ids)
            self.log(f"Server exclusion list populated with {len(all_servers)} servers.", "DEBUG")

        def populate_ui_with_data(self):
            try:
                toggles = self.ui.get("_toggle_defaults", {})
                for key, default in toggles.items():
                    element = self.ui.get(f"toggle:{key}")
                    if element is not None:
                        element.checked = bool(self.config.get(key, default))

                setters = self.ui.get("_set_input")
                if setters:
                    setters("webhook_url", self.config.get("webhook_url", ""))
                    setters("blacklist_keywords", ", ".join(self.config.get("blacklist_keywords", [])))
                    setters("join_delay_min", str(self.config.get("join_delay_min", 2)))
                    setters("join_delay_max", str(self.config.get("join_delay_max", 8)))
                    setters("humanization_timeout_minutes", str(self.config.get("humanization_timeout_minutes", 10)))
                    setters("auto_claim_message", self.config.get("auto_claim_message", ""))
                    setters("ticket_wait_timeout", str(self.config.get("ticket_wait_timeout", 3600)))
                    setters("flaresolverr_url", self.config.get("flaresolverr_url", "http://localhost:8191"))

                refresh_visibility = self.ui.get("_refresh_visibility")
                if refresh_visibility:
                    refresh_visibility()

                flaresolverr_installed = self.config.get("flaresolverr_installed", False) and os.path.exists(self.flaresolverr_exe)
                if not flaresolverr_installed and self.config.get("flaresolverr_installed", False):
                    self.config["flaresolverr_installed"] = False
                if "flaresolverr_status_text" in self.ui:
                    self.ui["flaresolverr_status_text"].content = "Status: Installed" + (" (starts with Windows)" if os.path.exists(self.get_startup_bat_path()) else "") if flaresolverr_installed else "Status: Not installed"
                    self.ui["flaresolverr_download_button"].visible = not flaresolverr_installed
                    self.ui["flaresolverr_open_folder_button"].visible = flaresolverr_installed
                    self.ui["flaresolverr_startup_toggle"].visible = flaresolverr_installed
                    self.ui["flaresolverr_startup_toggle"].checked = os.path.exists(self.get_startup_bat_path())

                _create_task(self.update_server_list_from_all_clients())
                refresh_channels = self.ui.get("_refresh_channels")
                if refresh_channels:
                    _create_task(refresh_channels())

                self.push_all_ui()
                self.log("UI populated with loaded data.", "DEBUG")
            except Exception as e:
                self.log(f"Error populating UI: {e}", "ERROR")
                traceback.print_exc()

        async def set_enabled(self, enabled):
            """Start or stop every account (used by the dashboard power button)."""
            enabled = bool(enabled)
            if getattr(self, "_starting", False):
                return
            self.config["enabled"] = enabled
            await self.save_config_gw()
            tab = getattr(self.bot, "_giveaway_joiner_tab", None)
            if enabled:
                self._starting = True
                self.push_dashboard()
                if tab: tab.toast("Starting", "Connecting your accounts…", "INFO")
                try:
                    if self.join_worker_task is None or self.join_worker_task.done():
                        self.join_worker_task = _create_task(self.join_worker())
                    await self.start_all_clients()
                    _create_task(self.resume_interrupted_joins())
                finally:
                    self._starting = False
                    self.push_all_ui()
            else:
                if self.auto_scan_task and not self.auto_scan_task.done():
                    self.auto_scan_task.cancel()
                await self.stop_all_clients()
                if tab: tab.toast("Stopped", "Giveaway joining is off.", "INFO")
                self.push_all_ui()

        async def start_manual_scan(self):
            tab = getattr(self.bot, "_giveaway_joiner_tab", None)
            if not self.config.get("enabled", False):
                if tab: tab.toast("Joiner is off", "Start the joiner before scanning.", "ERROR")
                return
            if self.is_scanning:
                if tab: tab.toast("Already scanning", "A scan is in progress.", "INFO")
                return
            accounts = 1 + sum(1 for d in self.running_clients.values() if d.get("client") is not self.bot)
            guild_ids = set(g.id for g in self.bot.guilds)
            for data in self.running_clients.values():
                cli = data.get("client")
                try:
                    if cli and cli.is_ready():
                        guild_ids.update(g.id for g in cli.guilds)
                except Exception:
                    pass
            _create_task(self.send_unified_webhook(
                title="Scan Started",
                description=f"**Accounts:** {accounts}\n**Servers:** {len(guild_ids)}\nLooking for active giveaways you missed. You'll get another message when it finishes.",
                color=0x3498DB,
                footer_text=f"Giveaway Joiner V{__version__} • Scan",
            ))
            if tab: tab.toast("Scan started", f"Checking {len(guild_ids)} servers…", "INFO")
            if self.auto_scan_task and not self.auto_scan_task.done():
                self.auto_scan_task.cancel()
            self.auto_scan_task = _create_task(self.scan_old_giveaways())

    # ==================== CUI (custom HTML elements) ====================
    # Self-contained and namespaced (window.gwjUI, "GWJ::" placeholders) so it
    # never fights with the CUI layer of other scripts. Each custom element is a
    # native Text holding a placeholder; the browser runtime swaps it for HTML.
    # Discord-sourced strings are only ever written with textContent.
    GWJ_PREFIX = "GWJ::"
    GWJ_TILES = [
        ("Joined", "#22c55e"), ("Won", "#facc15"), ("Detected", "#60a5fa"),
        ("Filtered", "#a78bfa"), ("Captchas", "#f59e0b"), ("Analyzed", "#94a3b8"),
    ]

    GWJ_CSS = """
    .gwj{width:100%;box-sizing:border-box;font-family:inherit;color:inherit;text-align:left;white-space:normal;line-height:1.35}
    .gwj *{box-sizing:border-box}
    .gwj-hero{position:relative;overflow:hidden;border-radius:16px;padding:18px;
      background:radial-gradient(120% 160% at 0% 0%,rgba(168,85,247,.30) 0%,rgba(168,85,247,0) 55%),
                 radial-gradient(120% 160% at 100% 100%,rgba(236,72,153,.22) 0%,rgba(236,72,153,0) 55%),rgba(255,255,255,.03);
      border:1px solid rgba(255,255,255,.08)}
    .gwj-hero:after{content:"";position:absolute;right:-60px;top:-60px;width:180px;height:180px;border-radius:50%;border:24px solid rgba(236,72,153,.08);pointer-events:none}
    .gwj-top{display:flex;align-items:center;gap:14px}
    .gwj-logo{width:48px;height:48px;border-radius:14px;display:grid;place-items:center;font-size:17px;font-weight:900;letter-spacing:.02em;color:#fff;flex:none;
      background:linear-gradient(135deg,#a855f7,#ec4899);box-shadow:0 8px 24px rgba(236,72,153,.35)}
    .gwj-title{font-size:20px;font-weight:800;letter-spacing:-.01em;line-height:1.1;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
    .gwj-ver{font-size:11px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(168,85,247,.18);color:#d8b4fe;border:1px solid rgba(168,85,247,.4)}
    .gwj-by{font-size:12px;color:#94a3b8;margin-top:4px}
    .gwj-by b{color:#e9d5ff;font-weight:700}
    .gwj-status{display:flex;align-items:center;gap:10px;margin-top:16px;flex-wrap:wrap}
    .gwj-pill{display:inline-flex;align-items:center;gap:7px;padding:5px 12px;border-radius:999px;font-size:12px;font-weight:800;
      color:#cbd5e1;background:rgba(148,163,184,.12);border:1px solid rgba(148,163,184,.28)}
    .gwj-dot{width:8px;height:8px;border-radius:50%;background:currentColor}
    .gwj-pill[data-state=running]{color:#4ade80;background:rgba(34,197,94,.12);border-color:rgba(34,197,94,.4)}
    .gwj-pill[data-state=running] .gwj-dot{animation:gwjpulse 1.6s infinite}
    .gwj-pill[data-state=starting]{color:#fbbf24;background:rgba(245,158,11,.12);border-color:rgba(245,158,11,.4)}
    .gwj-pill[data-state=stopped]{color:#f87171;background:rgba(239,68,68,.12);border-color:rgba(239,68,68,.4)}
    @keyframes gwjpulse{0%{box-shadow:0 0 0 0 rgba(74,222,128,.55)}70%{box-shadow:0 0 0 8px rgba(74,222,128,0)}100%{box-shadow:0 0 0 0 rgba(74,222,128,0)}}
    .gwj-sub{font-size:12px;color:#94a3b8}
    .gwj-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:10px}
    .gwj-tile{position:relative;overflow:hidden;border-radius:12px;padding:12px 14px 11px 16px;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.07)}
    .gwj-tile:before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--c)}
    .gwj-tl{font-size:10px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#64748b;display:flex;align-items:center;gap:6px}
    .gwj-tv{font-size:24px;font-weight:800;color:var(--c);line-height:1.15;margin-top:5px;font-variant-numeric:tabular-nums}
    .gwj-ts{font-size:11px;color:#94a3b8;margin-top:2px}
    .gwj-sec{display:flex;align-items:center;gap:12px}
    .gwj-sec-bar{width:4px;align-self:stretch;min-height:34px;border-radius:4px;flex:none;background:linear-gradient(180deg,#a855f7,#ec4899)}
    .gwj-sec-t{font-size:16px;font-weight:800;line-height:1.2}
    .gwj-sec-s{font-size:12px;color:#94a3b8;margin-top:2px}
    .gwj-label{font-size:10px;font-weight:800;letter-spacing:.09em;text-transform:uppercase;color:#64748b;margin-top:6px;display:flex;align-items:center;gap:8px}
    .gwj-label:after{content:"";flex:1;height:1px;background:rgba(255,255,255,.08)}
    .gwj-feed{display:flex;flex-direction:column;gap:6px}
    .gwj-row{display:flex;gap:10px;align-items:flex-start;padding:9px 10px;border-radius:10px;background:rgba(255,255,255,.025);border:1px solid rgba(255,255,255,.05)}
    .gwj-ri{width:4px;align-self:stretch;min-height:30px;border-radius:4px;flex:none;background:#64748b}
    .gwj-row[data-k=win] .gwj-ri{background:#facc15}
    .gwj-row[data-k=join] .gwj-ri{background:#22c55e}
    .gwj-row[data-k=fail] .gwj-ri{background:#ef4444}
    .gwj-row[data-k=captcha] .gwj-ri{background:#f59e0b}
    .gwj-row[data-k=claim] .gwj-ri{background:#60a5fa}
    .gwj-row[data-k=win]{border-color:rgba(250,204,21,.3)}
    .gwj-rt{font-size:13px;font-weight:700;line-height:1.25;word-break:break-word}
    .gwj-rm{font-size:11px;color:#94a3b8;margin-top:2px;word-break:break-word}
    .gwj-empty{font-size:12px;color:#94a3b8;padding:16px;text-align:center;border:1px dashed rgba(255,255,255,.12);border-radius:10px}
    .gwj-cmds{display:flex;flex-direction:column;gap:6px}
    .gwj-cmd{padding:9px 11px;border-radius:10px;background:rgba(255,255,255,.025);border:1px solid rgba(255,255,255,.05)}
    .gwj-cmd code{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:#e9d5ff;background:rgba(168,85,247,.16);padding:2px 7px;border-radius:6px}
    .gwj-cmd div{font-size:11px;color:#94a3b8;margin-top:5px}
    """

    def _gwj_tiles_html():
        out = []
        for i, (label, color) in enumerate(GWJ_TILES):
            out.append(
                f'<div class="gwj-tile" style="--c:{color}"><div class="gwj-tl">{label}</div>'
                f'<div class="gwj-tv" data-gwj-k="tv{i}">0</div><div class="gwj-ts" data-gwj-k="ts{i}">—</div></div>'
            )
        return "".join(out)

    def _gwj_cmds_html():
        rows = (
            ("[p]gw add &lt;message_id&gt;", "Mark a logged message as not a giveaway"),
            ("[p]gw list · [p]gw remove &lt;bot_id&gt; · [p]gw undo", "Manage false-positive patterns"),
            ("[p]embedgw &lt;message_id&gt;", "Send a logged giveaway to your webhook (debug)"),
            ("[p]gw help", "Show all features"),
        )
        return "".join(f'<div class="gwj-cmd"><code>{c}</code><div>{d}</div></div>' for c, d in rows)

    GWJ_TEMPLATES = {
        "hero": (
            '<div class="gwj gwj-hero"><div class="gwj-top"><div class="gwj-logo">GJ</div><div>'
            f'<div class="gwj-title">Giveaway Joiner <span class="gwj-ver">V{__version__}</span></div>'
            f'<div class="gwj-by">by <b>{__author__}</b></div></div></div>'
            '<div class="gwj-status"><span class="gwj-pill" data-gwj-k="pill" data-state="loading">'
            '<span class="gwj-dot"></span><span data-gwj-k="label">Loading…</span></span>'
            '<span class="gwj-sub" data-gwj-k="sub">Connecting…</span></div></div>'
        ),
        "stats": '<div class="gwj gwj-grid">' + _gwj_tiles_html() + '</div>',
        "feed": '<div class="gwj gwj-feed" data-gwj-k="feed"><div class="gwj-empty">Nothing yet. Joins, wins and problems show up here.</div></div>',
        "section": (
            '<div class="gwj gwj-sec"><div class="gwj-sec-bar"></div><div>'
            '<div class="gwj-sec-t">${title}</div><div class="gwj-sec-s">${subtitle}</div></div></div>'
        ),
        "label": '<div class="gwj gwj-label">${text}</div>',
        "commands": '<div class="gwj gwj-cmds">' + _gwj_cmds_html() + '</div>',
    }

    GWJ_JS = r"""
    (function(){
      var g = window.gwjUI = window.gwjUI || {};
      g.prefix = __PREFIX__;
      g.templates = __TEMPLATES__;
      var css = __CSS__;
      var st = document.getElementById('gwj-style');
      if (!st) { st = document.createElement('style'); st.id = 'gwj-style'; (document.head || document.documentElement).appendChild(st); }
      st.textContent = css;

      function esc(v){ return String(v == null ? '' : v).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
      function all(k){ return document.querySelectorAll('[data-gwj-k="' + k + '"]'); }
      function setText(k, v){ var els = all(k); for (var i = 0; i < els.length; i++) { if (els[i].textContent !== v) els[i].textContent = v; } }

      g.render = function(type, props){
        var t = g.templates[type]; if (t == null) return null;
        return t.replace(/\$\{(\w+)\}/g, function(_, k){ return esc(props && props[k] != null ? props[k] : ''); });
      };

      g.scan = function(){
        if (!document.body) return;
        var strip = function(s){ return String(s || '').replace(/^[\s\u200B-\u200D\u2060\uFEFF]+/, ''); };
        var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, { acceptNode: function(n){
          return strip(n.nodeValue).indexOf(g.prefix) === 0 ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP; } });
        var nodes = [], n;
        while ((n = w.nextNode())) nodes.push(n);
        nodes.forEach(function(tn){
          var host = tn.parentElement; if (!host) return;
          var d; try { d = JSON.parse(strip(tn.nodeValue).trim().slice(g.prefix.length)); } catch (e) { return; }
          var html = g.render(d.t, d.p || {}); if (html == null) return;
          var box = document.createElement('div'); box.innerHTML = html.trim();
          var el = box.firstElementChild; if (!el) return;
          host.textContent = '';
          host.appendChild(el);
          host.setAttribute('data-gwj-host', d.t);
          host.style.width = '100%'; host.style.display = 'block'; host.style.whiteSpace = 'normal'; host.style.margin = '0';
        });
        if (nodes.length) g.apply();
      };

      g.apply = function(){
        var s = g.state; if (!s) return;
        var pills = all('pill');
        for (var i = 0; i < pills.length; i++) pills[i].setAttribute('data-state', s.status || 'stopped');
        setText('label', s.label || '');
        setText('sub', s.sub || '');
        (s.tiles || []).forEach(function(t, i){ setText('tv' + i, String(t.v)); setText('ts' + i, String(t.s)); });
        var feeds = all('feed'), sig = JSON.stringify(s.feed || []);
        for (var f = 0; f < feeds.length; f++) {
          var box = feeds[f]; if (box.getAttribute('data-sig') === sig) continue;
          box.setAttribute('data-sig', sig);
          while (box.firstChild) box.removeChild(box.firstChild);
          if (!(s.feed || []).length) {
            var e = document.createElement('div'); e.className = 'gwj-empty';
            e.textContent = 'Nothing yet. Joins, wins and problems show up here.'; box.appendChild(e); continue;
          }
          s.feed.forEach(function(it){
            var row = document.createElement('div'); row.className = 'gwj-row'; row.setAttribute('data-k', it.k || 'info');
            var ic = document.createElement('div'); ic.className = 'gwj-ri';
            var body = document.createElement('div'); body.style.minWidth = '0';
            var t = document.createElement('div'); t.className = 'gwj-rt'; t.textContent = it.t || '';
            var m = document.createElement('div'); m.className = 'gwj-rm'; m.textContent = it.m || '';
            body.appendChild(t); body.appendChild(m); row.appendChild(ic); row.appendChild(body); box.appendChild(row);
          });
        }
      };

      g.update = function(s){ g.state = s; g.apply(); };

      var queued = false;
      g.queue = function(){ if (queued) return; queued = true; setTimeout(function(){ queued = false; g.scan(); }, 60); };
      if (g.observer) g.observer.disconnect();
      if (window.MutationObserver && document.documentElement) {
        g.observer = new MutationObserver(g.queue);
        g.observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
      }
      if (g.timer) clearInterval(g.timer);
      g.timer = setInterval(g.scan, 2000);
      g.scan();
    })();
    """

    def gwj_runtime_js():
        return (GWJ_JS.replace("__PREFIX__", json.dumps(GWJ_PREFIX))
                      .replace("__TEMPLATES__", json.dumps(GWJ_TEMPLATES))
                      .replace("__CSS__", json.dumps(GWJ_CSS)))

    gwj_state = {"last": None, "payload": None}

    def gwj_eval(js):
        try:
            evaluate_js(js)
            return True
        except Exception as e:
            print(f"[GW Joiner] UI script error: {e}", type_="ERROR")
            return False

    def gwj_install():
        """(Re)install the browser runtime and replay the latest dashboard state."""
        gwj_eval(gwj_runtime_js())
        if gwj_state["payload"]:
            gwj_eval(f"window.gwjUI && window.gwjUI.update({gwj_state['payload']})")

    def gwj_push_state(state):
        payload = json.dumps(state, ensure_ascii=False)
        gwj_state["payload"] = payload
        if payload == gwj_state["last"]:
            return
        if gwj_eval(f"window.gwjUI && window.gwjUI.update({payload})"):
            gwj_state["last"] = payload

    def cui(parent, kind, **props):
        """Place a custom element: a native Text the runtime replaces with HTML."""
        data = json.dumps({"t": kind, "p": props}, ensure_ascii=False, separators=(",", ":"))
        return parent.create_ui_element(UI.Text, content=GWJ_PREFIX + data, size="sm")

    # ==================== TAB ====================
    def create_giveaway_ui(manager_ref):
        ui = {}
        pending_inputs = {}
        toggle_defaults = {}
        ui["_toggle_defaults"] = toggle_defaults

        tab = Tab(name="Giveaway Joiner", title="Giveaway Joiner", icon="gift", gap=5)
        bot._giveaway_joiner_tab = tab
        # One stacked column of full-width cards: Nighty "columns" never wrap,
        # so side-by-side layouts get crushed on phones.
        main = tab.create_container(type="rows", gap=5, width="full", height="auto")
        C_MUTED = "#94a3b8"
        WEBHOOK_RE = re.compile(r"^https://(?:(?:canary|ptb)\.)?discord(?:app)?\.com/api(?:/v\d+)?/webhooks/\d+/[\w\-.]+/?$")

        def new_card(title=None, subtitle=None, gap=4):
            card = main.create_card(width="full", height="auto", gap=gap, disallow_shrink=True)
            if title:
                cui(card, "section", title=title, subtitle=subtitle or "")
            return card

        def sub_heading(parent, text):
            return cui(parent, "label", text=text)

        def note(parent, text, **kwargs):
            return parent.create_ui_element(UI.Text, content=text, size="sm", color=C_MUTED, **kwargs)

        def button_row(parent):
            # Stacked, not side by side: columns overflow the screen on phones.
            return parent.create_group(type="rows", gap=2, full_width=True)

        DEFAULT_AVATAR = "https://cdn.discordapp.com/embed/avatars/0.png"

        def managed_list(parent, name, label, empty_text, remove_label, on_remove):
            """Native Select as a list: pick an item, then tap Remove twice to confirm."""
            state = {"id": None}
            titles = {}
            select = parent.create_ui_element(
                UI.Select, label=label, description="Pick one to remove it.",
                full_width=True, mode="single",
                items=[{"id": "none", "title": "Loading…", "iconUrl": DEFAULT_AVATAR, "disabled": True}],
            )
            button = parent.create_ui_element(UI.Button, label=remove_label, color="danger", variant="flat", full_width=True, disabled=True)
            armed = {"id": None}

            def reset():
                state["id"] = None
                armed["id"] = None
                button.label = remove_label
                button.variant = "flat"
                button.disabled = True
                try:
                    select.selected_items = []
                except Exception:
                    pass

            def on_select(selected):
                item = (selected or [None])[0]
                if not item or item == "none" or item not in titles:
                    reset()
                    return
                state["id"] = item
                armed["id"] = None
                button.variant = "flat"
                button.label = f"{remove_label}: {titles[item]}"
                button.disabled = False

            async def on_click():
                target = state.get("id")
                if not target or button.loading:
                    return
                if armed["id"] != target:
                    armed["id"] = target
                    button.variant = "solid"
                    button.label = f"Tap again to remove {titles.get(target, target)}"

                    async def disarm():
                        await asyncio.sleep(4)
                        if armed["id"] == target:
                            armed["id"] = None
                            button.variant = "flat"
                            button.label = f"{remove_label}: {titles.get(target, target)}"

                    _create_task(disarm())
                    return
                button.loading = True
                try:
                    await on_remove(target)
                finally:
                    button.loading = False
                    reset()

            select.onChange = on_select
            button.onClick = on_click
            ui[f"list:{name}"] = {"select": select, "button": button, "titles": titles, "selected": state, "reset": reset, "empty": empty_text}
            return select

        def get_manager(toast=True):
            m = manager_ref()
            if m is None or not getattr(m, "config", None):
                if toast:
                    tab.toast("Still starting", "The joiner is loading. Try again in a moment.", "ERROR")
                return None
            return m

        def toggle(parent, key, label, default=False, on_change=None, **kwargs):
            toggle_defaults[key] = default
            element = parent.create_ui_element(UI.Toggle, label=label, checked=default, **kwargs)

            async def handler(checked):
                m = get_manager()
                if not m:
                    return
                m.config[key] = bool(checked)
                await m.save_config_gw()
                if on_change:
                    result = on_change(bool(checked))
                    if asyncio.iscoroutine(result):
                        await result
                m.schedule_dashboard_push()

            element.onChange = handler
            ui[f"toggle:{key}"] = element
            return element

        def text_input(parent, key, label, placeholder="", **kwargs):
            element = parent.create_ui_element(UI.Input, label=label, placeholder=placeholder, full_width=True, **kwargs)

            def on_input(value):
                # Input.value is not always synced back from the page, so keep
                # the last typed value for the Save buttons.
                pending_inputs[key] = "" if value is None else str(value)
                if getattr(element, "invalid", False):
                    element.invalid = False
                    element.error_message = ""

            element.onInput = on_input
            ui[f"input:{key}"] = element
            return element

        def input_value(key):
            if key in pending_inputs:
                return str(pending_inputs[key]).strip()
            element = ui.get(f"input:{key}")
            return str(getattr(element, "value", "") or "").strip() if element is not None else ""

        def set_input(key, value):
            value = "" if value is None else str(value)
            element = ui.get(f"input:{key}")
            if element is not None:
                element.value = value
            pending_inputs[key] = value

        def mark_invalid(key, message):
            element = ui.get(f"input:{key}")
            if element is not None:
                element.invalid = True
                element.error_message = message

        def parse_number(key, minimum, maximum, cast=float):
            raw = input_value(key)
            try:
                value = cast(float(raw))
            except (TypeError, ValueError):
                mark_invalid(key, f"Enter a number from {minimum} to {maximum}")
                return None
            if not minimum <= value <= maximum:
                mark_invalid(key, f"Enter a number from {minimum} to {maximum}")
                return None
            return value

        ui["_set_input"] = set_input

        # ---------- Overview ----------
        overview = new_card(gap=3)
        cui(overview, "hero")
        ui["dash_power"] = overview.create_ui_element(UI.Button, label="Start joiner", color="success", variant="solid", full_width=True)
        ui["dash_scan"] = overview.create_ui_element(UI.Button, label="Scan for missed giveaways", color="default", variant="bordered", full_width=True, disabled=True)

        async def on_power_click():
            m = get_manager()
            if m:
                await m.set_enabled(not m.config.get("enabled", False))

        async def on_scan_click():
            m = get_manager()
            if m:
                await m.start_manual_scan()

        ui["dash_power"].onClick = on_power_click
        ui["dash_scan"].onClick = on_scan_click

        # ---------- Update notice ----------
        # Inline fallback for clients that can't show the popup (e.g. mobile)
        update_text = overview.create_ui_element(UI.Text, content="—", size="sm", color="#d8b4fe", visible=False)
        update_button = overview.create_ui_element(UI.Button, label="Dismiss", color="default", variant="bordered", full_width=True, visible=False)
        fallback_notices = {}
        pending_notices = set()

        def refresh_update_fallback():
            if fallback_notices:
                update_text.content = next(iter(fallback_notices.values()))
            update_text.visible = update_button.visible = bool(fallback_notices)

        def giveaway_joiner_dismiss_notice():
            if fallback_notices:
                token = next(iter(fallback_notices))
                pending_notices.discard(token)
                del fallback_notices[token]
                refresh_update_fallback()

        update_button.onClick = giveaway_joiner_dismiss_notice

        def giveaway_joiner_notice_rendered(token):
            if token in pending_notices:
                pending_notices.discard(token)
                if token in fallback_notices:
                    del fallback_notices[token]
                    refresh_update_fallback()

        def show_update_notice(title, message):
            token = uuid.uuid4().hex
            pending_notices.add(token)
            payload = json.dumps([title, message, PROJECT_URL, token])
            try:
                evaluate_js("""(([title, message, url, token]) => {
                    const dialog = document.createElement('dialog');
                    dialog.setAttribute('aria-label', title);
                    dialog.style.cssText = 'position:fixed;inset:0;margin:auto;width:min(90vw,26rem);height:fit-content;box-sizing:border-box;padding:22px;border:1px solid rgba(168,85,247,.45);border-radius:16px;background:radial-gradient(120% 160% at 0% 0%,rgba(168,85,247,.22),rgba(168,85,247,0) 60%),#15151d;color:#e5e7eb;z-index:10000;box-shadow:0 20px 60px rgba(0,0,0,.55);font-family:inherit';
                    const tag = document.createElement('div');
                    tag.textContent = 'GIVEAWAY JOINER';
                    tag.style.cssText = 'font-size:10px;font-weight:800;letter-spacing:.09em;color:#a78bfa';
                    const heading = document.createElement('div');
                    heading.textContent = title;
                    heading.style.cssText = 'font-size:17px;font-weight:800;margin-top:4px';
                    const body = document.createElement('p');
                    body.textContent = message;
                    body.style.cssText = 'font-size:13px;color:#cbd5e1;margin:10px 0 18px;line-height:1.45';
                    const row = document.createElement('div');
                    row.style.cssText = 'display:flex;gap:10px;justify-content:flex-end';
                    const dismiss = document.createElement('button');
                    dismiss.textContent = 'Later';
                    dismiss.style.cssText = 'padding:8px 14px;border-radius:10px;border:1px solid rgba(255,255,255,.14);background:transparent;color:#e5e7eb;font-weight:700;cursor:pointer';
                    dismiss.onclick = () => dialog.remove();
                    const link = document.createElement('a');
                    link.textContent = 'Open repository';
                    link.href = url;
                    link.target = '_blank';
                    link.rel = 'noopener noreferrer';
                    link.style.cssText = 'padding:8px 14px;border-radius:10px;background:linear-gradient(135deg,#a855f7,#ec4899);color:#fff;font-weight:700;text-decoration:none';
                    row.append(dismiss, link);
                    dialog.append(tag, heading, body, row);
                    document.body.append(dialog);
                    if (typeof dialog.showModal === 'function') dialog.showModal();
                    else dialog.setAttribute('open', '');
                    window.pywebview?.api?.customCallback('giveaway_joiner_notice_rendered', token);
                })(""" + payload + ");")
            except Exception:
                pass

            async def check_delivery():
                await asyncio.sleep(3)
                if token in pending_notices:
                    fallback_notices[token] = f"{title}: {message} {PROJECT_URL}"
                    refresh_update_fallback()

            _create_task(check_delivery())

        def _version_tuple(v):
            parts = [int(x) for x in v.split(".")]
            return tuple(parts + [0] * (3 - len(parts)))

        async def check_update():
            """Read SCRIPT_VERSION from the repo's main branch. Never executes remote code."""
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session:
                    async with session.get(VERSION_SOURCE) as response:
                        if response.status != 200:
                            return
                        size = 0
                        async for line in response.content:
                            size += len(line)
                            if size > 32768 or len(line) > 4096:
                                return
                            match = re.fullmatch(rb'\s*SCRIPT_VERSION\s*=\s*"(\d{1,6}(?:\.\d{1,6}){1,2})"\s*', line)
                            if match:
                                latest = match[1].decode("ascii")
                                if _version_tuple(latest) > _version_tuple(SCRIPT_VERSION):
                                    show_update_notice(
                                        "Update available",
                                        f"Installed: V{SCRIPT_VERSION}. Available: V{latest}. "
                                        "Replace giveaway_joiner.py and reload it in Nighty.",
                                    )
                                return
            except (OSError, asyncio.TimeoutError, ValueError, aiohttp.ClientError):
                return

        def start_update_check():
            try:
                callback_store.register(giveaway_joiner_notice_rendered)
            except Exception as e:
                print(f"[GW Joiner] Update notice callback unavailable: {e}", type_="ERROR")
            _create_task(check_update())

        ui["_start_update_check"] = start_update_check

        # ---------- Stats + activity (CUI, updated by push_dashboard) ----------
        stats_card = new_card("Statistics", "Lifetime totals, with today's change underneath.", gap=3)
        cui(stats_card, "stats")
        sub_heading(stats_card, "Recent activity")
        cui(stats_card, "feed")

        # ---------- Accounts ----------
        accounts_card = new_card("Accounts", "Your Nighty account is always used. Extra tokens join giveaways too.")

        async def remove_account(username):
            m = get_manager()
            if not m:
                return
            if (m.tokens.get(username) or {}).get("is_main"):
                tab.toast("Main account", "Your Nighty account can't be removed.", "INFO")
                m.push_accounts()
                return
            if await m.remove_token_from_storage(username):
                tab.toast("Account removed", f"{username} was disconnected and removed.", "SUCCESS")
                await m.update_server_list_from_all_clients()
            else:
                tab.toast("Not removed", f"Couldn't find {username}.", "ERROR")
            m.push_all_ui()

        managed_list(accounts_card, "accounts", "Connected accounts", "No accounts yet.", "Remove account", remove_account)
        text_input(accounts_card, "new_token", "Add an account", "Paste a Discord user token", show_clear_button=True)
        account_buttons = button_row(accounts_card)
        add_token_button = account_buttons.create_ui_element(UI.Button, label="Add token", color="primary", variant="solid", full_width=True)
        import_button = account_buttons.create_ui_element(UI.Button, label="Import from Nighty", color="default", variant="flat", full_width=True)

        async def handle_add_token():
            m = get_manager()
            if not m or add_token_button.loading:
                return
            token = input_value("new_token").strip().strip('"').strip("'")
            if len(token) < 50:
                mark_invalid("new_token", "That doesn't look like a Discord token")
                return
            add_token_button.loading = True
            add_token_button.label = "Verifying…"
            try:
                result = await m.add_token_to_storage(token)
                if result.startswith("Successfully"):
                    tab.toast("Account added", result, "SUCCESS")
                    set_input("new_token", "")
                    await asyncio.sleep(2)
                    await m.update_server_list_from_all_clients()
                else:
                    tab.toast("Not added", result, "ERROR")
            except Exception as e:
                tab.toast("Error", str(e), "ERROR")
            finally:
                add_token_button.loading = False
                add_token_button.label = "Add token"
                m.push_all_ui()

        async def handle_import():
            m = get_manager()
            if not m or import_button.loading:
                return
            import_button.loading = True
            import_button.label = "Importing…"
            try:
                result = await m.import_tokens_from_nighty_config()
                failed = "error" in result.lower() or "could not" in result.lower() or "no logins" in result.lower()
                tab.toast("Import failed" if failed else "Import finished", result, "ERROR" if failed else "SUCCESS")
                if not failed and "0 added" not in result:
                    await m.update_server_list_from_all_clients()
            except Exception as e:
                tab.toast("Error", str(e), "ERROR")
            finally:
                import_button.loading = False
                import_button.label = "Import from Nighty"
                m.push_all_ui()

        add_token_button.onClick = handle_add_token
        import_button.onClick = handle_import

        # ---------- Bots ----------
        bots_card = new_card("Giveaway bots", "Only messages from these bots are checked for giveaways.")

        async def remove_bot(bot_id):
            m = get_manager()
            if not m:
                return
            if bot_id in m.config.get("monitored_bots", []):
                m.config["monitored_bots"] = [b for b in m.config["monitored_bots"] if b != bot_id]
                m.bot_cache.pop(bot_id, None)
                blacklisted = m.config.setdefault("blacklisted_bot_ids", [])
                if bot_id not in blacklisted:
                    blacklisted.append(bot_id)
                await m.save_config_gw()
                await m.save_bot_cache()
                tab.toast("Bot removed", f"{bot_id} is no longer watched.", "SUCCESS")
            m.push_all_ui()

        managed_list(bots_card, "bots", "Watched bots", "No bots are being watched.", "Remove bot", remove_bot)
        text_input(bots_card, "new_bot", "Add a bot", "Bot user ID (17-20 digits)", show_clear_button=True)
        add_bot_button = bots_card.create_ui_element(UI.Button, label="Add bot", color="primary", variant="solid", full_width=True)

        async def handle_add_bot():
            m = get_manager()
            if not m or add_bot_button.loading:
                return
            bot_id = input_value("new_bot")
            if not (bot_id.isdigit() and 17 <= len(bot_id) <= 20):
                mark_invalid("new_bot", "Enter a 17-20 digit bot ID")
                return
            if bot_id in m.config.get("monitored_bots", []):
                mark_invalid("new_bot", "That bot is already watched")
                return
            add_bot_button.loading = True
            try:
                default_avatar = "https://cdn.discordapp.com/embed/avatars/0.png"
                try:
                    user = await bot.fetch_user(int(bot_id))
                    name = user.name
                    avatar = user.avatar.url if user.avatar else default_avatar
                    if not getattr(user, "bot", True):
                        tab.toast("Heads up", f"{name} is a user account, not a bot.", "INFO")
                except discord.NotFound:
                    mark_invalid("new_bot", "No Discord user has that ID")
                    return
                except Exception:
                    name, avatar = f"Bot {bot_id}", default_avatar
                m.config.setdefault("monitored_bots", []).append(bot_id)
                m.bot_cache[bot_id] = {"name": name, "avatar_url": avatar}
                if bot_id in m.config.get("blacklisted_bot_ids", []):
                    m.config["blacklisted_bot_ids"].remove(bot_id)
                await m.save_config_gw()
                await m.save_bot_cache()
                set_input("new_bot", "")
                tab.toast("Bot added", f"Now watching {name}.", "SUCCESS")
            finally:
                add_bot_button.loading = False
                m.push_all_ui()

        add_bot_button.onClick = handle_add_bot
        toggle(bots_card, "auto_discover_bots", "Auto-discover new giveaway bots", False)
        note(bots_card, "Adds a bot when it posts a high-confidence giveaway in a giveaway channel. Bots you remove are never re-added.")

        # ---------- Joining ----------
        join_card = new_card("Joining", "How and when your accounts enter giveaways.")
        toggle(join_card, "scan_on_start", "Scan for missed giveaways on startup", False)
        toggle(join_card, "ignore_drop_delay", "Join drops instantly (skip the delay)", False)
        text_input(join_card, "join_delay_min", "Min delay before joining (sec)", "2")
        text_input(join_card, "join_delay_max", "Max delay before joining (sec)", "8")

        def refresh_visibility():
            m = manager_ref()
            cfg = m.config if m is not None and getattr(m, "config", None) else {}
            try:
                ui["input:humanization_timeout_minutes"].visible = bool(cfg.get("advanced_humanization", False))
                ui["claim_group"].visible = bool(cfg.get("prize_claim_enabled", True))
                ui["input:auto_claim_message"].visible = bool(cfg.get("auto_claim_send_message", False))
                ui["input:flaresolverr_url"].visible = bool(cfg.get("auto_solve_captchas", False))
            except Exception:
                pass

        ui["_refresh_visibility"] = refresh_visibility
        toggle(join_card, "advanced_humanization", "Wait for a ping before joining", False, on_change=lambda c: refresh_visibility())
        text_input(join_card, "humanization_timeout_minutes", "Join anyway after (minutes)", "10")
        text_input(join_card, "blacklist_keywords", "Skip prizes containing", "ban, kick, mute (comma separated)")
        save_join_button = join_card.create_ui_element(UI.Button, label="Save joining settings", color="primary", variant="solid", full_width=True)

        async def handle_save_join():
            m = get_manager()
            if not m:
                return
            low = parse_number("join_delay_min", 0, 600)
            high = parse_number("join_delay_max", 0, 3600)
            wait = parse_number("humanization_timeout_minutes", 1, 1440, int)
            if None in (low, high, wait):
                tab.toast("Check the highlighted fields", "Some values are out of range.", "ERROR")
                return
            m.config["join_delay_min"] = low
            m.config["join_delay_max"] = max(low, high)
            m.config["humanization_timeout_minutes"] = wait
            m.config["blacklist_keywords"] = [kw.strip() for kw in input_value("blacklist_keywords").split(",") if kw.strip()]
            await m.save_config_gw()
            tab.toast("Saved", "Joining settings updated.", "SUCCESS")

        save_join_button.onClick = handle_save_join

        # ---------- Notifications ----------
        notify_card = new_card("Webhook notifications", "Logs joins, wins, captchas and problems to a channel as Components V2 cards.")
        toggle(notify_card, "webhook_enabled", "Send notifications", False)
        text_input(notify_card, "webhook_url", "Webhook URL", "https://discord.com/api/webhooks/...", show_clear_button=True)
        webhook_buttons = button_row(notify_card)
        save_webhook_button = webhook_buttons.create_ui_element(UI.Button, label="Save", color="primary", variant="solid", full_width=True)
        test_webhook_button = webhook_buttons.create_ui_element(UI.Button, label="Send test", color="default", variant="flat", full_width=True)

        def read_webhook_url():
            url = input_value("webhook_url")
            if url and not WEBHOOK_RE.match(url):
                mark_invalid("webhook_url", "Paste a Discord webhook URL")
                return None
            return url

        async def handle_save_webhook():
            m = get_manager()
            if not m:
                return
            url = read_webhook_url()
            if url is None:
                return
            m.config["webhook_url"] = url
            await m.save_config_gw()
            tab.toast("Saved", "Webhook URL updated." if url else "Webhook URL cleared.", "SUCCESS")

        async def handle_test_webhook():
            m = get_manager()
            if not m or test_webhook_button.loading:
                return
            url = read_webhook_url()
            if not url:
                if url is not None:
                    mark_invalid("webhook_url", "Add a webhook URL first")
                return
            m.config["webhook_url"] = url
            await m.save_config_gw()
            test_webhook_button.loading = True
            try:
                accounts = sum(1 for d in m.tokens.values() if d.get("valid", True))
                ok = await m.send_unified_webhook(
                    title="Test notification",
                    description=(
                        "Notifications are set up correctly.\n"
                        f"**Accounts:** {accounts}\n"
                        f"**Bots watched:** {len(set(m.config.get('monitored_bots', [])))}\n"
                        f"**Status:** {'Running' if m.config.get('enabled') else 'Stopped'}"
                    ),
                    color=0x5865F2,
                    client=m.bot,
                    footer_text=f"Giveaway Joiner V{__version__} • Test",
                    force=True,
                )
                if ok:
                    tab.toast("Sent", "Check your webhook channel.", "SUCCESS")
                else:
                    tab.toast("Not sent", "Discord rejected the webhook. Check the URL (see the log for details).", "ERROR")
            finally:
                test_webhook_button.loading = False

        save_webhook_button.onClick = handle_save_webhook
        test_webhook_button.onClick = handle_test_webhook

        sub_heading(notify_card, "Ping me when")
        for key, label, default in (
            ("webhook_mention_user", "I win a giveaway", False),
            ("webhook_mention_captcha", "A captcha needs solving", False),
            ("webhook_mention_manual", "A giveaway needs a manual join", False),
            ("webhook_mention_ticket", "A ticket needs my attention", False),
            ("webhook_mention_requirements", "An entry is denied (requirements)", False),
            ("webhook_mention_token_fail", "An account token stops working", True),
        ):
            toggle(notify_card, key, label, default)
        toggle(notify_card, "webhook_disable_fail_join", "Hide \"failed to join\" logs", False)

        # ---------- Prize claiming ----------
        claim_card = new_card("Prize claiming", "After a win, watch the channel for ticket or DM instructions.")
        toggle(claim_card, "prize_claim_enabled", "Watch for claim instructions after a win", True, on_change=lambda c: refresh_visibility())
        claim_group = claim_card.create_group(type="rows", gap=3, full_width=True)
        ui["claim_group"] = claim_group
        toggle(claim_group, "enable_alts_for_claiming", "Also claim for alt accounts", False)
        toggle(claim_group, "auto_claim_ticket_enabled", "Open the ticket automatically", True)
        toggle(claim_group, "auto_claim_dm_enabled", "DM the host when told to", False)
        toggle(claim_group, "auto_claim_send_message", "Send a message in the new ticket", False, on_change=lambda c: refresh_visibility())
        text_input(claim_group, "auto_claim_message", "Claim message", "Hello, I won the giveaway!")
        text_input(claim_group, "ticket_wait_timeout", "Stop watching after (seconds)", "3600")
        save_claim_button = claim_group.create_ui_element(UI.Button, label="Save claim settings", color="primary", variant="solid", full_width=True)

        async def handle_save_claim():
            m = get_manager()
            if not m:
                return
            timeout = parse_number("ticket_wait_timeout", 60, 604800, int)
            if timeout is None:
                tab.toast("Check the highlighted field", "Use 60 to 604800 seconds.", "ERROR")
                return
            m.config["ticket_wait_timeout"] = timeout
            m.config["auto_claim_message"] = input_value("auto_claim_message") or "Hello, I won the giveaway!"
            await m.save_config_gw()
            tab.toast("Saved", "Claim settings updated.", "SUCCESS")

        save_claim_button.onClick = handle_save_claim

        # ---------- Captcha / FlareSolverr ----------
        captcha_card = new_card("Captcha solving", "Uses FlareSolverr to pass Giveaway Boat captchas automatically.")
        toggle(captcha_card, "auto_solve_captchas", "Solve captchas automatically", False, on_change=lambda c: refresh_visibility())
        text_input(captcha_card, "flaresolverr_url", "FlareSolverr URL", "http://localhost:8191")
        ui["flaresolverr_status_text"] = note(captcha_card, "Status: Not installed")
        flare_buttons = button_row(captcha_card)
        ui["flaresolverr_download_button"] = flare_buttons.create_ui_element(UI.Button, label="Install FlareSolverr", color="primary", variant="solid", full_width=True)
        ui["flaresolverr_open_folder_button"] = flare_buttons.create_ui_element(UI.Button, label="Open folder", color="default", variant="flat", full_width=True, visible=False)
        save_flare_button = flare_buttons.create_ui_element(UI.Button, label="Save URL", color="default", variant="flat", full_width=True)
        ui["flaresolverr_manual_button"] = captcha_card.create_ui_element(UI.Button, label="Install manually", color="default", variant="flat", full_width=True, visible=False)
        ui["flaresolverr_manual_instructions"] = note(
            captcha_card,
            "Automatic install failed. Press \"Install manually\": your browser opens the FlareSolverr releases page. "
            "Download flaresolverr_windows_x64.zip into your Downloads folder and the script installs it for you.",
            visible=False,
        )
        ui["flaresolverr_startup_toggle"] = captcha_card.create_ui_element(UI.Toggle, label="Start FlareSolverr with Windows", checked=False, visible=False)

        async def handle_save_flare():
            m = get_manager()
            if not m:
                return
            url = input_value("flaresolverr_url") or "http://localhost:8191"
            if not re.match(r"^https?://[^\s/]+", url):
                mark_invalid("flaresolverr_url", "Use a URL like http://localhost:8191")
                return
            m.config["flaresolverr_url"] = url.rstrip("/")
            await m.save_config_gw()
            tab.toast("Saved", "FlareSolverr URL updated.", "SUCCESS")

        def open_flaresolverr_folder(*args):
            m = get_manager()
            if m and os.path.exists(m.flaresolverr_dir):
                os.startfile(m.flaresolverr_dir)
            else:
                tab.toast("Not found", "FlareSolverr isn't installed yet.", "ERROR")

        async def on_startup_toggle_change(checked):
            m = get_manager()
            if not m:
                return
            success, msg = await m.thread_gw(m.toggle_startup_shortcut, checked)
            if success:
                tab.toast("Startup", msg, "SUCCESS")
                ui["flaresolverr_status_text"].content = "Status: Installed" + (" (starts with Windows)" if checked else "")
            else:
                tab.toast("Error", msg, "ERROR")
                ui["flaresolverr_startup_toggle"].checked = not checked

        def handle_download_flaresolverr(*args):
            m = get_manager()
            if not m:
                return
            ui["flaresolverr_manual_button"].visible = False
            ui["flaresolverr_manual_instructions"].visible = False
            tab.toast("Installing FlareSolverr", "Downloading. This can take a minute.", "INFO")
            gw_run_threadsafe(m.download_flaresolverr(tab, ui["flaresolverr_status_text"], ui["flaresolverr_download_button"], ui["flaresolverr_open_folder_button"]))

        def handle_manual_install_flaresolverr(*args):
            m = get_manager()
            if not m:
                return
            gw_run_threadsafe(m.manual_install_flaresolverr(tab, ui["flaresolverr_status_text"], ui["flaresolverr_download_button"], ui["flaresolverr_manual_button"], ui["flaresolverr_open_folder_button"]))

        save_flare_button.onClick = handle_save_flare
        ui["flaresolverr_open_folder_button"].onClick = open_flaresolverr_folder
        ui["flaresolverr_startup_toggle"].onChange = on_startup_toggle_change
        ui["flaresolverr_download_button"].onClick = handle_download_flaresolverr
        ui["flaresolverr_manual_button"].onClick = handle_manual_install_flaresolverr

        # ---------- Exclusions ----------
        excl_card = new_card("Exclusions", "Giveaways in these servers and channels are ignored.")
        sub_heading(excl_card, "Servers")

        def filter_server_list(search_value):
            select = ui["excluded_servers_select"]
            full_list = getattr(select, "_full_list", None) or []
            if not full_list:
                return
            search = str(search_value or "").lower().strip()
            if not search:
                select.items = full_list
                return
            select.items = [full_list[0]] + [s for s in full_list[1:] if search in s["title"].lower()]

        server_search = excl_card.create_ui_element(UI.Input, label="Find a server", placeholder="Type to filter…", full_width=True, show_clear_button=True)
        server_search.onInput = filter_server_list

        async def update_excluded_servers(selected):
            m = get_manager()
            if not m:
                return
            m.config["excluded_servers"] = [s for s in (selected or []) if s != "select_server"]
            if m.server_save_task and not m.server_save_task.done():
                m.server_save_task.cancel()

            async def delayed_save():
                try:
                    await asyncio.sleep(1.2)
                    await m.save_config_gw()
                    tab.toast("Saved", f"{len(m.config['excluded_servers'])} server(s) excluded.", "SUCCESS")
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    tab.toast("Save error", str(e), "ERROR")

            m.server_save_task = _create_task(delayed_save())

        ui["excluded_servers_select"] = excl_card.create_ui_element(
            UI.Select, label="Excluded servers", full_width=True, mode="multiple",
            disabled_items=["select_server"], selected_items=[],
            items=[{"id": "select_server", "title": "Select servers to exclude"}],
        )
        ui["excluded_servers_select"]._full_list = []
        ui["excluded_servers_select"].onChange = update_excluded_servers

        sub_heading(excl_card, "Channels")

        async def update_channel_list():
            m = manager_ref()
            if not m or not getattr(m, "config", None):
                return
            default_icon = "https://cdn.discordapp.com/embed/avatars/0.png"
            items = []
            for cid in m.config.get("excluded_channels", []):
                title, icon = f"Channel {cid}", default_icon
                try:
                    channel_obj = m.bot.get_channel(int(cid))
                    if not channel_obj:
                        for client_data in m.running_clients.values():
                            c = client_data.get("client")
                            channel_obj = c.get_channel(int(cid)) if c else None
                            if channel_obj:
                                break
                    if channel_obj:
                        guild = getattr(channel_obj, "guild", None)
                        title = f"#{channel_obj.name} · {guild.name if guild else 'DM'}"
                        if guild and guild.icon:
                            icon = guild.icon.url
                except Exception:
                    pass
                items.append({"id": str(cid), "title": title, "iconUrl": icon})
            if not items:
                items.append({"id": "none", "title": "No channels excluded", "iconUrl": default_icon})
            ui["excluded_channels_list"].items = items
            ui["excluded_channels_list"].selected_items = []

        ui["_refresh_channels"] = update_channel_list
        text_input(excl_card, "excl_channel", "Channel ID", "Paste a channel ID", show_clear_button=True)
        excl_channel_button = excl_card.create_ui_element(UI.Button, label="Exclude channel", color="danger", variant="flat", full_width=True)

        async def add_excluded_channel():
            m = get_manager()
            if not m:
                return
            chan_id = input_value("excl_channel").strip("<#>")
            if not (chan_id.isdigit() and len(chan_id) >= 17):
                mark_invalid("excl_channel", "Enter a 17+ digit channel ID")
                return
            current = m.config.setdefault("excluded_channels", [])
            if chan_id in current:
                mark_invalid("excl_channel", "Already excluded")
                return
            current.append(chan_id)
            await m.save_config_gw()
            set_input("excl_channel", "")
            await update_channel_list()
            tab.toast("Channel excluded", f"Ignoring {chan_id}.", "SUCCESS")

        excl_channel_button.onClick = add_excluded_channel

        async def remove_excluded_channel(selected):
            m = get_manager()
            if not m or not selected:
                return
            item_id = selected[0]
            if item_id == "none":
                return
            current = m.config.get("excluded_channels", [])
            if item_id in current:
                current.remove(item_id)
                await m.save_config_gw()
                await update_channel_list()
                tab.toast("Channel removed", "No longer excluded.", "SUCCESS")

        ui["excluded_channels_list"] = excl_card.create_ui_element(
            UI.Select, label="Excluded channels", description="Select one to remove it.",
            full_width=True, mode="single",
            items=[{"id": "none", "title": "Loading…", "iconUrl": "https://cdn.discordapp.com/embed/avatars/0.png"}],
        )
        ui["excluded_channels_list"].onChange = remove_excluded_channel

        # ---------- Advanced ----------
        advanced_card = new_card("Advanced", "Debugging, logs and chat commands.")

        async def on_debug_change(checked):
            m = get_manager(toast=False)
            if m:
                m.log(f"Debug mode: {checked}", "INFO")

        toggle(advanced_card, "debug_mode", "Debug logging (shows why each message was or wasn't joined)", False, on_change=on_debug_change)

        def open_file_log(*args):
            m = get_manager()
            if m and os.path.exists(m.log_path):
                os.startfile(m.log_path)
            else:
                tab.toast("Not found", "The log file hasn't been created yet.", "ERROR")

        log_button = advanced_card.create_ui_element(UI.Button, label="Open log file", color="default", variant="flat", full_width=True)
        log_button.onClick = open_file_log
        sub_heading(advanced_card, "Commands")
        cui(advanced_card, "commands")

        return tab, ui

    # --- SCRIPT INITIALIZATION ---
    async def main_initializer_gw(ui_elements, manager):
        if not hasattr(bot, '_gw_joiner_lock'):
            bot._gw_joiner_lock = asyncio.Lock()
            
        async with bot._gw_joiner_lock:
            try:
                if hasattr(bot, '_giveaway_joiner_manager_old') and bot._giveaway_joiner_manager_old:
                    await bot._giveaway_joiner_manager_old.shutdown_gw()
            
                if hasattr(bot, '_gw_joiner_on_message_listener_old'):
                    try:
                        bot.remove_listener(bot._gw_joiner_on_message_listener_old, "on_message")
                    except ValueError:
                        pass 

                bot._giveaway_joiner_manager = manager
                await manager.async_init_gw()

            except Exception as e:
                init_error_msg = f"Giveaway Joiner initialization FAILED: {str(e)}"
                print(init_error_msg, type_="ERROR")
                traceback.print_exc()

    try:
        if hasattr(bot, '_giveaway_joiner_manager'):
            bot._giveaway_joiner_manager_old = bot._giveaway_joiner_manager
        
        if hasattr(bot, '_gw_joiner_on_message_listener'):
            bot._gw_joiner_on_message_listener_old = bot._gw_joiner_on_message_listener
        
        manager_ref = lambda: getattr(bot, '_giveaway_joiner_manager', None)
        tab, ui_elements = create_giveaway_ui(manager_ref)
        manager = GiveawayJoinerManager(ui_elements, bot)
        
        @bot.listen("on_message")
        async def main_bot_message_listener(message):
            m = getattr(bot, '_giveaway_joiner_manager', None)
            if m and m.config.get("enabled", False) and m.bot:
                _create_task(m.process_message(message, m.bot))
        
        bot._gw_joiner_on_message_listener = main_bot_message_listener
        
        tab.render()
        gwj_install()
        ui_elements["_start_update_check"]()

        # Older CUI builds registered their own page-reconnect handler; drop it.
        try:
            registry = getattr(socketio, "_event_registry", None)
            if isinstance(registry, dict):
                key = ("connect", None)
                registry[key] = [h for h in registry.get(key, []) if not getattr(h, "_gw_joiner_socket_handler", False)]
        except NameError:
            pass
        except Exception as e:
            print(f"[GW Joiner] Could not remove old UI hook: {e}", type_="ERROR")

        # A page refresh wipes the browser runtime: reinstall it on reconnect.
        # One trampoline is registered for the life of the process and always
        # calls the newest script load, so reloads never stack handlers.
        bot._gwj_ui_reconnect = gwj_install
        if not getattr(bot, "_gwj_ui_connect_registered", False):
            try:
                def gwj_ui_connect_trampoline(*args, **kwargs):
                    handler = getattr(bot, "_gwj_ui_reconnect", None)
                    if handler:
                        handler()
                socketio.on("connect")(gwj_ui_connect_trampoline)
                bot._gwj_ui_connect_registered = True
            except NameError:
                pass
            except Exception as e:
                print(f"[GW Joiner] Could not register UI reconnect hook: {e}", type_="ERROR")

        try:
            _create_task(main_initializer_gw(ui_elements, manager))
        except RuntimeError:
            @bot.listen("on_ready")
            async def _gw_joiner_ready():
                await main_initializer_gw(ui_elements, manager)

    except Exception as e:
        init_error_msg = f"Giveaway Joiner (Toplevel) initialization FAILED: {str(e)}"
        print(init_error_msg, type_="ERROR")
        traceback.print_exc()
        
    @bot.command(name="gw", description="Manage False Positive patterns (Add, Remove, Undo, List).")
    async def gw_command(ctx, *, args: str = None):
        manager = getattr(bot, '_giveaway_joiner_manager', None)
        if not manager:
            try: await ctx.message.delete()
            except: pass
            await ctx.send("Manager not initialized.", delete_after=10)
            return

        if args is None:
            try: await ctx.message.delete()
            except: pass
            await ctx.send("Use: `gw help`, `gw add <msg_id>`, `gw remove <bot_id>`, `gw list` or `gw undo`", delete_after=10)
            return

        parts = args.split()
        action = parts[0].lower()
        
        if action == "help":
            help_content = (
                f"**Giveaway Joiner**\n\n"
                
                "**Description:**\n\n"
                "Universal multi-token giveaway detection and auto-join system. "
                "Automatically detects and joins giveaways from multiple bots across all your servers.\n\n"
                
                "**Main Features:**\n\n"
                "• **Multi-Account Support** - Use multiple tokens simultaneously\n"
                "• **Auto-Detection** - Automatically detects giveaways from all bots\n"
                "• **Win Detection** - Notifies you when you win a giveaway\n"
                "• **Smart Delays** - Humanized join delays to avoid detection\n"
                "• **Auto-Scan** - Scan servers for active giveaways on startup\n"
                "• **Captcha Solver** - FlareSolverr integration for auto-captcha solving\n"
                "• **False Positive Filter** - Ignore non-giveaway messages\n"
                "• **Webhook Notifications** - Get notified on Webhook\n"
                "• **Prize Claim** - Auto-claim prizes when you win\n"
                "• **Advanced Humanization** - Wait for pings before joining\n\n"
                
                "**Commands:**\n\n"
                "`[p]gw help` - Show this help message\n"
                "`[p]gw add <message_id>` - Add a False Positive pattern from a embed\n"
                "`[p]gw remove <bot_id>` - Remove FP patterns for a specific bot\n"
                "`[p]gw list` - List all False Positive patterns\n"
                "`[p]gw undo` - Undo the last added pattern\n\n"
                
                "**Configuration:**\n\n"
                "Access the UI panel in Nighty to configure:\n"
                "• Enable/Disable the joiner\n"
                "• Add/Remove alt tokens\n"
                "• Configure monitored bots\n"
                "• Set join delays (min/max)\n"
                "• Enable webhook notifications\n"
                "• Configure blacklist keywords\n"
                "• Enable Auto-Scan on start\n"
                "• Enable Advanced Humanization\n"
                "• Configure Prize Claim settings\n"
                "• Exclude specific servers/channels\n\n"
                
                "**Supported Bots:**\n\n"
                "GiveawayBot, Giveaway Boat, Apollo, Arcane, MEE6, Dyno, Carl-bot, "
                "Bloxlink, UnbelievaBoat, Tatsu, Lawliet, Bleed, Falcon™ and custom bots...\n\n"
                
            )
            
            await forwardEmbedMethod(
                channel_id=ctx.channel.id,
                title=f"Giveaway Joiner V{__version__} - Help",
                content=help_content
            )
            return
        
        if action == "undo":
            patterns = await manager.load_fp_patterns()
            if not patterns:
                await ctx.send("There are no patterns to undo.", delete_after=5)
                return
            
            removed = patterns.pop()
            await manager.save_fp_patterns(patterns)
            
            desc = removed.get("title") or removed.get("content_match") or removed.get("description_match") or "No Data"
            await ctx.send(f"**Undone:** Pattern for Bot `{removed.get('bot_id')}` deleted.\n*Ref: {desc[:50]}...*", delete_after=10)
            return

        elif action == "list":
            patterns = await manager.load_fp_patterns()
            if not patterns:
                await ctx.send("No False Positive patterns found.", delete_after=10)
                return

            bot_stats = {}
            for p in patterns:
                bid = str(p.get("bot_id", "Unknown"))
                if bid not in bot_stats:
                    bot_stats[bid] = 0
                bot_stats[bid] += 1

            msg_lines = ["**False Positive Patterns List**\n"]
            
            cache_updated = False

            for bot_id, count in bot_stats.items():
                bot_name = f"Bot ID: {bot_id}"
                
                if bot_id in manager.bot_cache:
                    bot_name = manager.bot_cache[bot_id].get("name", bot_name)
                
                if bot_name.startswith("Bot ID:") and bot_id.isdigit():
                    try:
                        user_obj = bot.get_user(int(bot_id))
                        
                        if not user_obj:
                            try:
                                user_obj = await bot.fetch_user(int(bot_id))
                            except discord.NotFound:
                                pass
                        
                        if user_obj:
                            bot_name = user_obj.name
                            manager.bot_cache[bot_id] = {
                                "name": user_obj.name, 
                                "avatar_url": user_obj.avatar.url if user_obj.avatar else ""
                            }
                            cache_updated = True
                    except Exception as e:
                        pass
                
                msg_lines.append(f"• **{bot_name}** ({bot_id}): {count} patterns")

            msg_lines.append(f"\n*Total Patterns: {len(patterns)}*")
            
            if cache_updated:
                await manager.save_bot_cache()

            full_msg = "\n".join(msg_lines)
            if len(full_msg) > 1900:
                full_msg = full_msg[:1900] + "\n...(list truncated)"
            
            await ctx.send(full_msg, delete_after=60)
            return

        elif action == "remove":
            if len(parts) < 2:
                await ctx.send("Usage: `[p]gw remove <bot_id>`", delete_after=5); return
            
            target_bot_id = parts[1].strip()
            patterns = await manager.load_fp_patterns()
            
            candidates = []
            for i, p in enumerate(patterns):
                if str(p.get("bot_id")) == target_bot_id:
                    candidates.append((i, p))
            
            if not candidates:
                await ctx.send(f"No found patterns for Bot ID `{target_bot_id}`.", delete_after=10)
                return
            
            if len(candidates) == 1:
                index_to_delete = candidates[0][0]
                removed_p = patterns.pop(index_to_delete)
                await manager.save_fp_patterns(patterns)
                await ctx.send(f"Pattern deleted for Bot `{target_bot_id}`.", delete_after=10)
                return
            
            else:
                msg_lines = [f"**Found {len(candidates)} patterns for `{target_bot_id}`.**", "Write the number to delete (or 'cancel'):\n"]
                
                for idx, (orig_idx, p) in enumerate(candidates):
                    summary = []
                    if p.get("title"): summary.append(f"Title: {p['title']}")
                    if p.get("content_match"): summary.append(f"Content: {p['content_match'][:20]}..")
                    if p.get("footer_text"): summary.append(f"Footer: {p['footer_text']}")
                    if p.get("buttons_list"): summary.append(f"Buttons: {p['buttons_list']}")
                    
                    details = " | ".join(summary) if summary else "(No text data)"
                    msg_lines.append(f"**{idx + 1}.** {details}")
                
                prompt_msg = await ctx.send("\n".join(msg_lines), delete_after=60)
                
                def check(m):
                    return m.author == ctx.author and m.channel == ctx.channel
                
                try:
                    reply = await bot.wait_for('message', check=check, timeout=30.0)
                    content = reply.content.lower().strip()
                    try: await reply.delete(); 
                    except: pass
                    
                    if content == 'cancel':
                        await ctx.send("Operation cancelled.", delete_after=5)
                        return
                    
                    if not content.isdigit():
                        await ctx.send("That's not a number.", delete_after=5)
                        return
                    
                    choice = int(content)
                    if 1 <= choice <= len(candidates):
                        index_to_delete = candidates[choice - 1][0]
                        
                        patterns = await manager.load_fp_patterns()
                        
                        if index_to_delete < len(patterns):
                            removed_p = patterns.pop(index_to_delete)
                            await manager.save_fp_patterns(patterns)
                            await ctx.send(f"Pattern #{choice} deleted successfully.", delete_after=10)
                        else:
                            await ctx.send("Synchronization error. Try again.", delete_after=5)
                    else:
                        await ctx.send("Invalid number.", delete_after=5)

                except asyncio.TimeoutError:
                    await ctx.send("Timeout.", delete_after=5)
                finally:
                    try: await prompt_msg.delete()
                    except: pass
            return

        elif action == "add" and len(parts) == 2:
            message_id_str = parts[1]

            if message_id_str not in manager.history:
                await ctx.send(f"ID `{message_id_str}` not found in history.", delete_after=15)
                return
                
            history_entry = manager.history[message_id_str]
            embed_data = history_entry.get("embed_data") or {}

            def clean_pattern_input(text):
                if not text: return ""
                return re.sub(r'\d+', '{{#}}', text.lower().strip())[:80]

            p_title = clean_pattern_input(embed_data.get("title"))
            p_author = clean_pattern_input(embed_data.get("author", {}).get("name"))
            p_footer = clean_pattern_input(embed_data.get("footer", {}).get("text"))
            p_content = clean_pattern_input(history_entry.get("message_content", ""))
            p_description = clean_pattern_input(embed_data.get("description", ""))
            
            raw_fields = embed_data.get("fields", [])
            p_field_names = []
            for f in raw_fields:
                clean_name = clean_pattern_input(f.get("name", ""))
                if clean_name: 
                    p_field_names.append(clean_name)

            # button_labels is stored as a list of strings by record_joined_giveaway
            raw_button_labels = history_entry.get("button_labels", [])
            p_buttons_list = [clean_pattern_input(lbl) for lbl in raw_button_labels if lbl]

            p_bot_id = history_entry.get("bot_id", "")

            if not any([p_title, p_author, p_footer, p_content, p_description, p_buttons_list, p_field_names]):
                await ctx.send(f"The message does not have enough data.", delete_after=10)
                return

            new_pattern = {
                "bot_id": p_bot_id,
                "title": p_title, 
                "author_name": p_author, 
                "footer_text": p_footer,
                "content_match": p_content,
                "description_match": p_description,
                "buttons_list": p_buttons_list,
                "field_names": p_field_names
            }
            
            patterns = await manager.load_fp_patterns()
            if new_pattern in patterns:
                await ctx.send(f"This pattern already exists.", delete_after=10); return
            
            patterns.append(new_pattern)
            await manager.save_fp_patterns(patterns)
            
            msg = f"FP Saved for Bot `{p_bot_id}`."
            if p_title: msg += f"\nTitle: `{p_title}`"
            if p_author: msg += f"\nAuthor: `{p_author}`"
            if p_footer: msg += f"\nFooter: `{p_footer}`"
            if p_content: msg += f"\nContent: `{p_content}`"
            if p_description: msg += f"\nDescription: `{p_description}`"
            if p_buttons_list: msg += f"\nButtons: `{', '.join(p_buttons_list)}`"
            if p_field_names: msg += f"\nFields: `{', '.join(p_field_names)}`"
            
            await ctx.send(msg, delete_after=20)
        else:
            await ctx.send("Invalid command. Use `gw add <id>`, `embedgw <id>`, `gw remove <bot_id>`, `gw list` or `gw undo`", delete_after=15)

    @bot.command(name="embedgw", description="Replicate a giveaway embed from history by message ID for debug.")
    async def embed_command(ctx, message_id: str = None):
        try: await ctx.message.delete()
        except: pass

        manager = getattr(bot, '_giveaway_joiner_manager', None)
        if not manager:
            await ctx.send("Manager not initialized.", delete_after=10)
            return

        if not message_id or not message_id.isdigit():
            await ctx.send("Usage: `[p]embedgw <message_id>`", delete_after=10)
            return

        entry = manager.history.get(message_id)
        if not entry:
            await ctx.send(f"Message ID `{message_id}` not found in giveaway history.", delete_after=15)
            return

        embed_data = entry.get("embed_data")
        if not embed_data:
            await ctx.send(f"No embed data stored for `{message_id}`.", delete_after=10)
            return

        bot_id = entry.get("bot_id", "Unknown")
        channel_id = entry.get("channel_id", "Unknown")
        guild_id = entry.get("guild_id")
        prize = entry.get("prize", "Unknown")
        accounts = ", ".join(entry.get("joined_accounts", []))
        jump_url = f"https://discord.com/channels/{guild_id}/{channel_id}/{message_id}" if guild_id else f"https://discord.com/channels/@me/{channel_id}/{message_id}"

        # Build buttons text from stored components_data
        components_data = entry.get("components_data", [])
        buttons_lines = []
        for row in components_data:
            for btn in row:
                label = btn.get("label") or ""
                custom_id = btn.get("custom_id") or ""
                style = btn.get("style")
                disabled = btn.get("disabled", False)
                emoji = btn.get("emoji") or {}
                emoji_str = emoji.get("name") or ""
                style_map = {1: "Primary", 2: "Secondary", 3: "Success", 4: "Danger", 5: "Link"}
                style_name = style_map.get(style, str(style) if style else "?")
                display = f"`{label}`" if label else f"`{emoji_str}`" if emoji_str else "`?`"
                dis_tag = " ~~disabled~~" if disabled else ""
                buttons_lines.append(f"• {display} — ID: `{custom_id}` | Style: {style_name}{dis_tag}")

        # Build reactions text
        reactions_data = entry.get("reactions_data", [])
        total_reaction_count = entry.get("total_reaction_count", 0)
        reactions_lines = []
        for r in reactions_data:
            emoji_name = r.get("emoji_name") or "?"
            emoji_id = r.get("emoji_id")
            count = r.get("count", 0)
            me = r.get("me", False)
            bot_reacted = r.get("bot_reacted", False)
            emoji_display = f"`:{emoji_name}:`" if emoji_id else f"`{emoji_name}`"
            tags = []
            if me: tags.append("you reacted")
            if bot_reacted: tags.append("bot reacted")
            tag_str = f" — {', '.join(tags)}" if tags else ""
            reactions_lines.append(f"• {emoji_display} — {count} reactions{tag_str}")

        webhook_url = manager.config.get("webhook_url", "")
        if not webhook_url:
            await ctx.send("No webhook URL configured. Set it in the Giveaway Joiner settings.", delete_after=15)
            return

        head_text = (
            f"-# embedgw debug · `{message_id}`\n"
            f"## Captured giveaway\n"
            f"### {str(prize)[:200]}"
        )
        details_text = (
            f"**Bot ID** · `{bot_id}`\n"
            f"**Channel ID** · `{channel_id}`\n"
            f"**Accounts** · {accounts or '—'}"
        )
        extra = []
        if buttons_lines:
            extra.append("**Buttons**\n" + "\n".join(buttons_lines))
        if reactions_lines:
            extra.append(f"**Reactions** · {total_reaction_count} total\n" + "\n".join(reactions_lines))
        extra_text = "\n\n".join(extra)[:2500]

        inner = [{"type": 10, "content": head_text}, {"type": 14, "divider": True, "spacing": 1},
                 {"type": 10, "content": details_text}]
        if extra_text:
            inner += [{"type": 14, "divider": True, "spacing": 1}, {"type": 10, "content": extra_text}]
        inner += [
            {"type": 14, "divider": True, "spacing": 2},
            {"type": 10, "content": f"-# Giveaway Joiner V{__version__} · by {__author__} · original embed below"},
            {"type": 1, "components": [{"type": 2, "style": 5, "label": "Jump to message", "url": jump_url}]},
        ]
        info_payload = {
            "username": "Giveaway Joiner",
            "flags": 1 << 15,
            "components": [{"type": 17, "accent_color": 0x8B5CF6, "components": inner}],
            "allowed_mentions": {"parse": []},
        }
        info_url = webhook_url if "with_components=" in webhook_url else f"{webhook_url}{'&' if '?' in webhook_url else '?'}with_components=true"

        try:
            safe_embed_data = json.loads(json.dumps(embed_data, default=lambda o: int(o) if hasattr(o, '__int__') else str(o)))
            async with manager.session.post(info_url, json=info_payload, timeout=aiohttp.ClientTimeout(total=10.0)) as response:
                if response.status not in (200, 204):
                    await ctx.send(f"Webhook returned status `{response.status}`.", delete_after=10)
                    return
            # The captured embed is sent as-is (V2 messages can't carry embeds)
            async with manager.session.post(webhook_url, json={"username": "Giveaway Joiner", "embeds": [safe_embed_data]}, timeout=aiohttp.ClientTimeout(total=10.0)) as response:
                if response.status in (200, 204):
                    await ctx.send(f"Embed for `{message_id}` sent to your webhook.", delete_after=10)
                else:
                    await ctx.send(f"Webhook returned status `{response.status}`.", delete_after=10)
        except Exception as e:
            await ctx.send(f"Failed to send embed: `{e}`", delete_after=15)

DEFAULT_FP_PATTERNS = [
    {
    "bot_id": "742231542209708103",
    "title": "you won!",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "congratulations! you won the giveaway for",
    "buttons_list": [],
    "field_names": []
    },
    {
    "bot_id": "742231542209708103",
    "title": "your giveaway for",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "you have **",
    "buttons_list": [],
    "field_names": []
    },
    {
    "title": "moderation statistics",
    "author_name": "",
    "bot_id": "155149108183695360"
    },
    {

        "title": "join and leave members server stats",
        "author_name": "",
        "bot_id": "720351927581278219"
    },

    {
        "title": "command:",
        "author_name": "",
        "bot_id": "155149108183695360"
    },
    {

        "title": "",
        "author_name": "member left",
        "bot_id": "155149108183695360"
    },
    {

        "title": "gracias por tu mejora",
        "author_name": "",
        "bot_id": "429457053791158281"
    },

    {

        "title": "invite tracker's help page",
        "author_name": "",
        "bot_id": "720351927581278219"
    },
    {
        "title": "",
        "author_name": "bump reminder",
        "bot_id": "302050872383242240"
    },
    {
    "title": "<a:nk:1263663997668819024> recordatorio registrado",
    "author_name": "",
    "bot_id": "429457053791158281"
    },
    {
    "title": "",
    "author_name": "member joined",
    "bot_id": "1099852260630085713"
    },
    {
    "bot_id": "155149108183695360",
    "title": "",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "<:dynoerror:314691684455809024> please use a valid limit less then 14 days. ex 3",
    "buttons_list": [],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "dice champs",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "> who's got the best rng? let's find out.\n> hit the button below to roll a d100 ",
    "buttons_list": [
        "sunbeard20"
    ],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "boss battle",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "> oh shit a boss spawned!\n> we need 2-5 people to send \"i'm ready\" to fight this",
    "buttons_list": [],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "daily coins",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "> \u23e3 102,160 was placed in your wallet!",
    "buttons_list": [
        "more rewards here"
    ],
    "field_names": [
        "base",
        "streak bonus",
        "donor bonus",
        "next daily",
        "next item reward",
        "streak"
    ]
    },
    {
    "bot_id": "593921296224747521",
    "title": "hwisnotgood (@imstrongerboy6)",
    "author_name": "squirrell",
    "footer_text": "roblox",
    "content_match": "",
    "description_match": "",
    "buttons_list": [],
    "field_names": [
        "**created**",
        "**last online**",
        "**badges (2)**",
        "**id**",
        "**following**",
        "**followers**"
    ]
    },
    {
    "bot_id": "270904126974590976",
    "title": "zayan8610",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "",
    "buttons_list": [],
    "field_names": [
        "level",
        "coins",
        "items",
        "commands",
        "pets",
        "showcase"
    ]
    },
    {
    "bot_id": "270904126974590976",
    "title": "robbable users in \ud83e\udeb7 \u0192\u03b1erie \ud80c\udc83 \u0741\u208a \u27e1 decor\u318dgames \u318dgiveaways  \u27e1 \u0741\u208a",
    "author_name": "",
    "footer_text": "your wishlist is gone now bub",
    "content_match": "",
    "description_match": "` \u23e3 13,618,723 ` <@959817610541805699> (ario.zona_)\n` \u23e3 12,013,781 ` <@809213412",
    "buttons_list": [
        "ario.zona_",
        "2radikal",
        "ruthielette",
        "hiali._",
        "mocha797"
    ],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "luka's daily coins",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "> \u23e3 102,160 was placed in your wallet!",
    "buttons_list": [
        "more rewards here"
    ],
    "field_names": [
        "base",
        "streak bonus",
        "donor bonus",
        "next daily",
        "next item reward",
        "streak"
    ]
    },
    {
    "bot_id": "270904126974590976",
    "title": "robbable users in \uff61\u02da\u0cc0 berry \u2601 guild tags\ufe52emojis\ufe52giveaways\ufe52social",
    "author_name": "",
    "footer_text": "your wishlist is gone now bub",
    "content_match": "",
    "description_match": "` \u23e3 3,795,253 ` <@1357847405688656132> (sirenoftheflame)\n` \u23e3 2,675,819 ` <@95618",
    "buttons_list": [
        "sirenoftheflame",
        "kofi.zx",
        "yahjenni",
        "vie7777",
        "spicy_er"
    ],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "\ud83c\udf8a store sale \ud83c\udf8a",
    "author_name": "",
    "footer_text": "",
    "content_match": "<@557496556270387201>",
    "description_match": "**-80%** for **dragon bucket bundle**\n-# until <t:1764374400:f>\n\n**-72%** for **",
    "buttons_list": [
        "view store"
    ],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "flasherz - free spirit",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "<a:omega2:901598549735784479> **omega 2**\n<:prestige3:573151027411419136> **pres",
    "buttons_list": [],
    "field_names": [
        "level",
        "gems",
        "showcase",
        "pets",
        "commands",
        "robbing",
        "collector",
        "fish",
        "friends"
    ]
    },
    {
    "bot_id": "270904126974590976",
    "title": "voting",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "> *check </advancements vote:1011560371041095694> to see the vote level rewards*",
    "buttons_list": [
        "discordbotlist",
        "top.gg",
        "freemium"
    ],
    "field_names": [
        "vote level"
    ]
    },
    {
    "bot_id": "899899858981371935",
    "title": "\ud83d\udcca server information",
    "author_name": "\u0b68\u0b67 \u318d/winnie\u0c68  social & giveaway",
    "footer_text": "requested by luminexwasgoat",
    "content_match": "",
    "description_match": "\ufe50               /winnie\ufe52\u0a6d\u09ce\ufe52\2661\ufe52\ufe55       gws  social  tag\ufe52          join for your da",
    "buttons_list": [],
    "field_names": [
        "\ud83d\udcdc general info",
        "\ud83d\udc65 members & roles",
        "\ud83d\udc8e boost status",
        "\ud83d\udcc1 channels"
    ]
    },
    {
    "bot_id": "824119071556763668",
    "title": "time difference",
    "author_name": "",
    "footer_text": "showing difference between given id and command message id",
    "content_match": "",
    "description_match": "9.47 seconds",
    "buttons_list": [],
    "field_names": [
        "1443994122846212197",
        "1443994083143061627"
    ]
    },
    {
    "bot_id": "429457053791158281",
    "title": "recordatorio predefinido creado",
    "author_name": "luxed",
    "footer_text": "",
    "content_match": "",
    "description_match": "el preset `ba\u00f1ar` ha sido creado.",
    "buttons_list": [],
    "field_names": [
        "tiempo"
    ]
    },
    {
    "bot_id": "270904126974590976",
    "title": "daily quest completed",
    "author_name": "",
    "footer_text": "",
    "content_match": "<@{{#}}>",
    "description_match": "**<:cy:{{#}}> successfully work {{#}} times**\nit took you {{#}} hours to complet",
    "buttons_list": [],
    "field_names": []
    },
    {
    "bot_id": "270904126974590976",
    "title": "daily coins",
    "author_name": "",
    "footer_text": "",
    "content_match": "",
    "description_match": "> \u23e3 {{#}},{{#}} was placed in your wallet!",
    "buttons_list": [],
    "field_names": [
        "base",
        "streak bonus",
        "donor bonus",
        "next daily",
        "next item reward",
        "streak"
    ]
    }
]

DEFAULT_BLACKLISTED_BOTS = [
    "719806770133991434", # EpicFreeGames
]

DEFAULT_BLACKLISTED_BOT_NAMES = [
    "nighty.one",
]

giveaway_Joiner()