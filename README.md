<div align="center">

# Nighty Giveaway Joiner

Detects giveaways across your Discord servers and joins them from every account you add, with a live dashboard in Nighty.

[![script version](https://img.shields.io/badge/script%20version-1.0.1-5865F2?style=flat-square)](./giveaway_joiner.py)
[![NightyScript](https://img.shields.io/badge/NightyScript-5.1-111827?style=flat-square)](https://github.com/aboveproof/nighty-docs)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white)](https://github.com/aboveproof/nighty-docs/blob/main/docs/python-runtime.md)
[![License](https://img.shields.io/badge/license-MIT-227c57?style=flat-square)](./LICENSE)

</div>

## About

Giveaway Joiner adds a **Giveaway Joiner** tab to Nighty. It watches messages from the giveaway bots you choose, decides whether each one is a real, still-running giveaway, and joins it by clicking the entry button or adding the entry reaction. The account Nighty is logged into is always used; extra accounts can be added by token and join alongside it.

A message is only treated as a giveaway when it has a real way to join (a join button, a react-to-enter instruction or a giveaway link) **and** giveaway structure (an end time, a winner count, the word giveaway, or a drop). Link previews, finished giveaways, winner announcements, level-ups and moderation logs are rejected.

> [!WARNING]
> Nighty is a Discord selfbot. Running a user token in an automated client can violate Discord's Terms of Service and may put accounts at risk. This project is not affiliated with Discord or Nighty. You are responsible for how you use it.

## Features

| Area | What it does |
| --- | --- |
| Dashboard | Live status, Start/Stop and Scan buttons, lifetime stat tiles with today's change, and a recent-activity feed. |
| Accounts | Your Nighty account plus any number of extra tokens, or import the logins saved in Nighty. |
| Giveaway bots | Pick which bots are watched. Optional auto-discovery adds bots that post high-confidence giveaways. Bots you remove are never re-added. |
| Joining | Random join delay, instant drops, optional "wait for a ping before joining" humanization, and a prize keyword blacklist. |
| Missed giveaways | Scan your servers for giveaways that are still running, on demand or at startup. Incomplete scans resume. |
| Win detection | Needs an actual mention of your account next to a win phrase. The prize is taken from the joined giveaway. |
| Prize claiming | After a win, watches for ticket or DM instructions and can open the ticket, send a message or DM the host. |
| Entry checks | An entry only counts as joined if the bot doesn't reject it within 8 seconds: a private reply, a public reply that pings you, a DM, or removing your reaction all log Entry Denied instead. |
| Captchas | When a giveaway asks for captcha verification, you get a webhook alert with the verify link (and an optional ping) so you can solve it yourself. |
| Exclusions | Ignore chosen servers and channels. |
| Webhook logs | Joins, wins, captchas and problems are sent to a channel as Discord Components V2 cards. |

### Webhook logs

Each log is a Components V2 card: an accent colour per event, the bot's avatar as a thumbnail, labelled detail lines (ends, entries, win chance, server, channel, host) and a **Jump to giveaway** button. If Discord rejects the V2 layout, the same log is sent as a classic embed. You can choose which events ping you.

## Requirements and installation

1. Use a working [Nighty](https://nighty.one/) installation with scripting enabled. The script runs inside Nighty's Python runtime, not as a standalone Python program.
2. Download [`giveaway_joiner.py`](./giveaway_joiner.py) and place it in `%APPDATA%\nighty selfbot\data\scripts\` on Windows.
3. Load or reload the script in Nighty and open the **Giveaway Joiner** tab.
4. Add the giveaway bots you want watched, optionally add a webhook, and press **Start joiner**.

### Updates

Once per load, the script makes an unauthenticated request to read `SCRIPT_VERSION` from the `main` branch of [xmimiez/Nighty-Giveaway-Joiner](https://github.com/xmimiez/Nighty-Giveaway-Joiner). A newer version opens a notice showing both versions, with **Later** and **Open repository** actions. Updates are manual: nothing is installed or executed from GitHub. If the repository is unreachable, the joiner still works without update notices.

## Commands

| Command | What it does |
| --- | --- |
| `[p]gw help` | Show all features. |
| `[p]gw add <message_id>` | Mark a logged message as not a giveaway (adds a false-positive pattern). |
| `[p]gw list` | List false-positive patterns by bot. |
| `[p]gw remove <bot_id>` | Remove false-positive patterns for a bot. |
| `[p]gw undo` | Undo the last added pattern. |
| `[p]embedgw <message_id>` | Send a logged giveaway and its original embed to your webhook (debug). |

## Local data

Giveaway Joiner creates these files under Nighty's scripts directory:

```
json/GIVEAWAY_JOINER/giveaway_config.json        Settings
json/GIVEAWAY_JOINER/giveaway_tokens.json        Extra account tokens
json/GIVEAWAY_JOINER/giveaway_stats.json         Totals and recent activity
json/GIVEAWAY_JOINER/giveaway_history.json       Joined giveaways
json/GIVEAWAY_JOINER/giveaway_fp_patterns.json   False-positive patterns
logs/giveaway.log                                Debug log
```

An existing `json/gw_joiner` folder from an older version is moved to `json/GIVEAWAY_JOINER` automatically the first time V1.0 loads.

Do not commit or share these files. `giveaway_tokens.json` contains usable Discord account tokens in plain text.

## Behavior and limits

- Detection depends on how each bot formats its giveaways. A bot that changes its layout can be missed or misread until it is handled; use `gw add` for false positives and turn on debug logging to see why a message was or wasn't joined.
- Entry requirements (roles, levels, account age) are set by the giveaway bot. Denied entries are logged, not bypassed.
- The dashboard header, stat tiles and activity feed are custom (CUI) elements. On Nighty's mobile app they may not render; all settings still work there.
- The script depends on private Nighty and Discord behavior. Client or API updates can break individual features.

## Security

- Treat every Discord token as a password.
- Keep Nighty's script-data directory private.
- Never post `giveaway_tokens.json` or your webhook URL in an issue or support channel.
- Review the script before loading updates from a fork.

## Credits

- [xMimiez](https://github.com/xMimiez) (`Mime | @n0_.q3`)

The update workflow is inspired by [Nighty VC Manager](https://github.com/aboveproof/Nighty-VC-Manager). See also the [NightyScript documentation](https://github.com/aboveproof/nighty-docs).

## License

Nighty Giveaway Joiner is licensed under the [MIT License](./LICENSE).
