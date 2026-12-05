"""Explicit, one-message cross-post to an approved Telegram or Discord channel.
No automatic forwarding, history collection, private-message mirroring or retries.
"""
import argparse
import os
import re
import sys
import httpx
from .events import Event, Traffic

def destination(platform):
    if platform == "telegram":
        token = os.environ.get("VORTEX_TELEGRAM_TOKEN", "")
        chat = os.environ.get("VORTEX_TELEGRAM_CHAT_ID", "")
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"-?[0-9]+", chat):
            raise ValueError("Set Telegram bot token and numeric chat ID")
        return f"https://api.telegram.org/bot{token}/sendMessage", {"chat_id": chat}
    url = os.environ.get("VORTEX_DISCORD_WEBHOOK", "")
    if not re.fullmatch(r"https://discord\.com/api/webhooks/[0-9]+/[A-Za-z0-9_-]+", url):
        raise ValueError("Set an official Discord webhook URL")
    return url, {}

def publish(platform, event, client):
    if event.kind != Traffic.NOTICE:
        raise ValueError("Only explicitly selected public notices can be cross-posted")
    if len(event.text.encode("utf-16-le")) // 2 > 1800:
        raise ValueError("Notice exceeds 1800 UTF-16 code units")
    url, payload = destination(platform)
    if platform == "telegram":
        payload["text"] = event.text
        payload["link_preview_options"] = {"is_disabled": True}
    else:
        payload["content"] = event.text
        payload["allowed_mentions"] = {"parse": []}
    try:
        response = client.post(url, json=payload)
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f"Platform returned HTTP {response.status_code}")
        if platform == "telegram" and response.json().get("ok") is not True:
            raise RuntimeError("Telegram rejected the request")
    except (httpx.HTTPError, ValueError):
        raise RuntimeError("Platform request failed") from None

def main():
    parser = argparse.ArgumentParser(description="Publish one approved public VORTEX notice")
    parser.add_argument("platform", choices=["telegram", "discord"])
    parser.add_argument("--send", action="store_true", help="Actually publish; otherwise preview")
    args = parser.parse_args()
    try:
        event = Event.new(Traffic.NOTICE, input("Public notice: "))
        if not args.send:
            print(event.serialize())
            return
        if input("Publish to configured channel? Type YES: ") != "YES":
            return
        with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
            publish(args.platform, event, client)
        print("Published")
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
