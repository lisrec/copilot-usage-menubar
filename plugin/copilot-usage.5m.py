#!/usr/bin/env python3
# <xbar.title>GitHub Copilot Usage</xbar.title>
# <xbar.version>v0.2.0</xbar.version>
# <xbar.author>Krzysztof Palka</xbar.author>
# <xbar.desc>Displays GitHub Copilot quota from the OpenCode auth token.</xbar.desc>
# <xbar.dependencies>python3</xbar.dependencies>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideSwiftBar>true</swiftbar.hideSwiftBar>

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_URL = "https://api.github.com/copilot_internal/user"
BILLING_URL = "https://github.com/settings/copilot"
DEFAULT_AUTH_PATH = Path.home() / ".local" / "share" / "opencode" / "auth.json"
DEFAULT_CACHE_PATH = Path.home() / ".cache" / "copilot-usage-menubar" / "last.json"

# Adaptive light,dark colors for macOS NSMenu
COLOR_PRIMARY = "#111827,#F9FAFB"
COLOR_SECONDARY = "#4B5563,#9CA3AF"
COLOR_MUTED = "#9CA3AF,#6B7280"

COLOR_OK_ICON = "#16A34A,#4ADE80"
COLOR_WARN_ICON = "#D97706,#FBBF24"
COLOR_WARN_TEXT = "#B45309,#FDE68A"
COLOR_CRIT_ICON = "#DC2626,#F87171"
COLOR_CRIT_TEXT = "#B91C1C,#FCA5A5"


def format_compact_count(value: int) -> str:
    if value < 1000:
        return str(value)
    if value < 1_000_000:
        scaled = value / 1000.0
        if scaled >= 100 or abs(scaled - round(scaled)) < 0.05:
            return f"{int(round(scaled))}k"
        return f"{scaled:.1f}k"
    scaled = value / 1_000_000.0
    if abs(scaled - round(scaled)) < 0.05:
        return f"{int(round(scaled))}M"
    return f"{scaled:.1f}M"


def parse_reset_date(raw: str | None) -> dt.date | None:
    if not raw or not isinstance(raw, str):
        return None
    date_part = raw.split("T", 1)[0].strip()
    try:
        return dt.date.fromisoformat(date_part)
    except ValueError:
        return None


def make_progress_bar(used_pct: float, width: int = 14) -> str:
    """Render a clean Unicode progress bar without ANSI escapes."""
    clamped = max(0.0, min(100.0, used_pct))
    filled = int(round((clamped / 100.0) * width))
    if clamped > 0 and filled == 0:
        filled = 1
    return ("▰" * filled) + ("▱" * (width - filled))


def read_auth_token(auth_path: Path) -> str:
    if not auth_path.exists():
        raise RuntimeError(f"Auth file not found: {auth_path}")
    try:
        data = json.loads(auth_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read auth file: {exc.__class__.__name__}") from exc

    copilot = data.get("github-copilot")
    token = copilot.get("refresh") if isinstance(copilot, dict) else None
    if not token or not isinstance(token, str):
        raise RuntimeError("Missing github-copilot.refresh in OpenCode auth file")
    return token


def fetch_copilot_usage(token: str, timeout: float = 5.0) -> dict[str, Any]:
    req = urllib.request.Request(
        API_URL,
        headers={
            "Authorization": f"token {token}",
            "Accept": "application/json",
            "Editor-Version": "vscode/1.99.0",
            "User-Agent": "GitHubCopilotChat/0.26.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"GitHub API HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc
    except (TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Request failed: {exc.__class__.__name__}") from exc


def extract_snapshot(payload: dict[str, Any], now: dt.datetime | None = None) -> dict[str, Any]:
    now = now or dt.datetime.now().astimezone()
    snapshots = payload.get("quota_snapshots") or {}
    premium = snapshots.get("premium_interactions")
    if not isinstance(premium, dict):
        raise RuntimeError("Response missing quota_snapshots.premium_interactions")

    unlimited = bool(premium.get("unlimited", False))
    entitlement = int(premium.get("entitlement") or 0)
    remaining = int(premium.get("remaining") or 0)
    used = max(0, entitlement - remaining)
    if "percent_remaining" in premium and premium["percent_remaining"] is not None:
        used_pct = max(0.0, min(100.0, 100.0 - float(premium["percent_remaining"])))
    elif entitlement > 0:
        used_pct = max(0.0, min(100.0, (used / entitlement) * 100.0))
    else:
        used_pct = 0.0

    other_quotas: dict[str, str] = {}
    for key, val in snapshots.items():
        if key == "premium_interactions" or not isinstance(val, dict):
            continue
        if val.get("unlimited"):
            other_quotas[key] = "Unlimited"
        else:
            ent = int(val.get("entitlement") or 0)
            rem = int(val.get("remaining") or 0)
            other_quotas[key] = f"{max(0, ent - rem):,} / {ent:,}"

    return {
        "login": str(payload.get("login") or "unknown"),
        "plan": str(payload.get("copilot_plan") or "unknown"),
        "reset_date": payload.get("quota_reset_date") or payload.get("quota_reset_date_utc"),
        "premium": {
            "unlimited": unlimited,
            "entitlement": entitlement,
            "remaining": remaining,
            "used": used,
            "used_pct": round(used_pct, 1),
            "overage_permitted": bool(premium.get("overage_permitted", False)),
            "overage_count": int(premium.get("overage_count") or 0),
        },
        "other_quotas": other_quotas,
        "updated_at": now.isoformat(timespec="seconds"),
    }


def save_cache(cache_path: Path, snapshot: dict[str, Any]) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = cache_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        os.chmod(tmp_path, 0o600)
        tmp_path.replace(cache_path)
    except OSError:
        pass


def load_cache(cache_path: Path) -> dict[str, Any] | None:
    try:
        if not cache_path.exists():
            return None
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def format_bar_label(snapshot: dict[str, Any], style: str) -> str:
    prem = snapshot["premium"]
    if prem["unlimited"]:
        return "Copilot ∞"

    used = prem["used"]
    entitlement = prem["entitlement"]
    remaining = prem["remaining"]
    pct_int = int(round(prem["used_pct"]))
    overage = prem["overage_count"]

    if overage > 0:
        if style == "compact":
            return f"100% (+{overage})"
        return f"{format_compact_count(used)}/{format_compact_count(entitlement)} (+{overage})"

    if style == "compact":
        return f"{pct_int}%"
    if style == "remaining":
        return f"{format_compact_count(remaining)} left"
    return f"{format_compact_count(used)}/{format_compact_count(entitlement)} ({pct_int}%)"


def pick_severity(snapshot: dict[str, Any], warn_pct: float, crit_pct: float, stale: bool) -> str:
    if stale:
        return "stale"
    prem = snapshot["premium"]
    if prem["unlimited"]:
        return "ok"
    if prem["overage_count"] > 0 or prem["used_pct"] >= crit_pct:
        return "crit"
    if prem["used_pct"] >= warn_pct:
        return "warn"
    return "ok"


def format_copy_summary(snapshot: dict[str, Any]) -> str:
    plan = snapshot["plan"].capitalize()
    login = snapshot["login"]
    prem = snapshot["premium"]
    if prem["unlimited"]:
        return f"GitHub Copilot ({plan}, {login}): unlimited"
    return (
        f"GitHub Copilot ({plan}, {login}): "
        f"{prem['used']:,}/{prem['entitlement']:,} ({prem['used_pct']:.1f}%), "
        f"remaining {prem['remaining']:,}, reset {snapshot.get('reset_date') or 'n/a'}"
    )


def detect_refresh_interval(plugin_path: str | None = None) -> str:
    """Extract SwiftBar refresh interval (e.g. '1m', '5m') from plugin filename."""
    raw = plugin_path or os.environ.get("SWIFTBAR_PLUGIN_PATH") or sys.argv[0]
    parts = Path(raw).name.split(".")
    if len(parts) >= 3 and parts[-2]:
        return parts[-2]
    return "5m"


def render_snapshot(
    snapshot: dict[str, Any],
    *,
    style: str = "balanced",
    warn_pct: float = 70.0,
    crit_pct: float = 90.0,
    stale_error: str | None = None,
    today: dt.date | None = None,
    interval: str | None = None,
) -> str:
    today = today or dt.date.today()
    stale = stale_error is not None
    label = format_bar_label(snapshot, style)
    if stale:
        label = f"{label} !"

    severity = pick_severity(snapshot, warn_pct, crit_pct, stale)
    if severity == "stale":
        header_params = ["sfimage=exclamationmark.triangle", f"sfcolor={COLOR_MUTED}", f"color={COLOR_MUTED}"]
        bar_color = COLOR_MUTED
    elif severity == "crit":
        header_params = ["sfimage=sparkles", f"sfcolor={COLOR_CRIT_ICON}", f"color={COLOR_CRIT_TEXT}"]
        bar_color = COLOR_CRIT_ICON
    elif severity == "warn":
        header_params = ["sfimage=sparkles", f"sfcolor={COLOR_WARN_ICON}", f"color={COLOR_WARN_TEXT}"]
        bar_color = COLOR_WARN_ICON
    else:
        header_params = ["sfimage=sparkles", f"sfcolor={COLOR_OK_ICON}"]
        bar_color = COLOR_OK_ICON

    lines = [f"{label} | {' '.join(header_params)}", "---"]

    plan = snapshot["plan"].capitalize()
    login = snapshot["login"]
    lines.append(f"**GitHub Copilot** | md=true size=13 color={COLOR_PRIMARY} badge={plan}")
    lines.append(f"Account: {login} · opencode auth | size=11 color={COLOR_SECONDARY}")

    if stale_error:
        lines.append(f"Offline / stale: {stale_error} | color={COLOR_WARN_ICON} size=11")

    lines.append("---")

    prem = snapshot["premium"]
    if prem["unlimited"]:
        lines.append(f"**Premium requests** | md=true size=13 color={COLOR_PRIMARY} badge=Unlimited")
    else:
        used = prem["used"]
        ent = prem["entitlement"]
        pct = prem["used_pct"]

        lines.append(f"**Premium: {used:,} / {ent:,}** | md=true size=13 color={COLOR_PRIMARY} badge={pct:.1f}%")

        reset_d = parse_reset_date(snapshot.get("reset_date"))
        bar_params = [f"color={bar_color}", "size=15"]
        if reset_d:
            days_left = (reset_d - today).days
            if days_left > 0:
                reset_badge = f"Reset {reset_d.strftime('%b %d')} ({days_left}d)"
            elif days_left == 0:
                reset_badge = "Reset today"
            else:
                reset_badge = f"Reset {reset_d.isoformat()}"
            bar_params.append(f'badge="{reset_badge}"')
        lines.append(f"{make_progress_bar(pct)} | {' '.join(bar_params)}")

        overage_badge = f"Permitted ({prem['overage_count']})" if prem["overage_permitted"] else "Disabled"
        lines.append(f'Overage | size=11 color={COLOR_SECONDARY} badge="{overage_badge}"')

    other = snapshot.get("other_quotas") or {}
    if other:
        vals = set(other.values())
        if len(vals) == 1:
            keys_label = " / ".join(k.capitalize() for k in sorted(other.keys()))
            lines.append(f'{keys_label} | size=11 color={COLOR_SECONDARY} badge="{next(iter(vals))}"')
        else:
            for k, v in sorted(other.items()):
                lines.append(f'{k.capitalize()} | size=11 color={COLOR_SECONDARY} badge="{v}"')

    lines.append("---")
    lines.append("Refresh now | refresh=true sfimage=arrow.clockwise shortcut=CMD+R")
    lines.append(f"Open GitHub Copilot Settings | href={BILLING_URL} sfimage=arrow.up.right.square")
    script_path = Path(__file__).resolve()
    lines.append(
        f"Copy summary | bash={script_path} param1=--copy terminal=false sfimage=doc.on.doc"
    )

    updated = str(snapshot.get("updated_at") or "")
    time_part = updated.split("T", 1)[1][:5] if "T" in updated else updated
    if time_part:
        interval_label = interval or detect_refresh_interval()
        lines.append("---")
        lines.append(f"Updated: {time_part} · auto every {interval_label} | size=11 color={COLOR_MUTED}")

    return "\n".join(lines) + "\n"


def render_error(message: str) -> str:
    lines = [
        f"Copilot ! | sfimage=exclamationmark.triangle sfcolor={COLOR_MUTED} color={COLOR_MUTED}",
        "---",
        f"**GitHub Copilot** | md=true size=13 color={COLOR_PRIMARY}",
        f"Error: {message} | color={COLOR_WARN_ICON} size=11",
        "---",
        "Refresh now | refresh=true sfimage=arrow.clockwise shortcut=CMD+R",
        f"Open GitHub Copilot Settings | href={BILLING_URL} sfimage=arrow.up.right.square",
    ]
    return "\n".join(lines) + "\n"


def copy_summary_to_clipboard(auth_path: Path, cache_path: Path, timeout: float) -> int:
    snapshot = load_cache(cache_path)
    if snapshot is None:
        token = read_auth_token(auth_path)
        snapshot = extract_snapshot(fetch_copilot_usage(token, timeout=timeout))
        save_cache(cache_path, snapshot)
    summary = format_copy_summary(snapshot)
    subprocess.run(["pbcopy"], input=summary.encode("utf-8"), check=True)
    return 0


def main() -> int:
    auth_path = Path(os.environ.get("OPENCODE_AUTH", str(DEFAULT_AUTH_PATH))).expanduser()
    cache_path = Path(os.environ.get("COPILOT_CACHE_FILE", str(DEFAULT_CACHE_PATH))).expanduser()
    style = os.environ.get("COPILOT_BAR_STYLE", "balanced").strip().lower()
    warn_pct = float(os.environ.get("COPILOT_WARN_PCT", "70"))
    crit_pct = float(os.environ.get("COPILOT_CRIT_PCT", "90"))
    timeout = float(os.environ.get("COPILOT_TIMEOUT_SEC", "5"))

    if "--copy" in sys.argv[1:]:
        try:
            return copy_summary_to_clipboard(auth_path, cache_path, timeout)
        except Exception:  # noqa: BLE001
            return 1

    try:
        token = read_auth_token(auth_path)
        payload = fetch_copilot_usage(token, timeout=timeout)
        snapshot = extract_snapshot(payload)
        save_cache(cache_path, snapshot)
        sys.stdout.write(
            render_snapshot(snapshot, style=style, warn_pct=warn_pct, crit_pct=crit_pct)
        )
        return 0
    except Exception as exc:  # noqa: BLE001 — never crash SwiftBar with a traceback
        err_msg = str(exc) or exc.__class__.__name__
        cached = load_cache(cache_path)
        if cached:
            sys.stdout.write(
                render_snapshot(
                    cached,
                    style=style,
                    warn_pct=warn_pct,
                    crit_pct=crit_pct,
                    stale_error=err_msg,
                )
            )
            return 0
        sys.stdout.write(render_error(err_msg))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
