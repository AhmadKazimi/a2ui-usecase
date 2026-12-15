"""Manual client for the restaurant agent: one turn per run.

  python scripts/chat_cli.py "give me restaurants nearby"
  python scripts/chat_cli.py --tap r3
  python scripts/chat_cli.py "any offers today?"
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone

import websockets

# The app's one catalog (server app/catalogs.py CATALOG_ID, app RESTAURANT_CATALOG_ID).
CATALOG_ID = "https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"


def with_capabilities(frame: dict) -> dict:
    """Adds the capabilities the app sends in every frame."""
    frame["a2uiClientCapabilities"] = {"v0.9": {"supportedCatalogIds": [CATALOG_ID]}}
    return frame


def first_frame(args: argparse.Namespace) -> dict:
    return with_capabilities(_frame(args))


def _frame(args: argparse.Namespace) -> dict:
    if args.tap:
        return {
            "type": "userAction",
            "sessionId": args.session,
            "action": {
                "name": "show_details",
                "surfaceId": "cli",
                "sourceComponentId": "cli",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "context": {"restaurantId": args.tap},
            },
        }
    return {"type": "userMessage", "sessionId": args.session, "text": args.text}


async def main(args: argparse.Namespace) -> None:
    async with websockets.connect(args.url) as ws:
        await ws.send(json.dumps(first_frame(args)))
        async for raw in ws:  # ends when the server closes after turnCompleted
            frame = json.loads(raw)
            if frame["type"] == "keepWaiting":
                print(".", end="", flush=True)
            else:
                print(json.dumps(frame, ensure_ascii=False) if args.raw else summarize(frame), flush=True)


def summarize(frame: dict) -> str:
    if frame["type"] != "a2ui":
        return json.dumps(frame, ensure_ascii=False)
    msg = frame["message"]
    kind = "createSurface" if "createSurface" in msg else "updateComponents" if "updateComponents" in msg else "?"
    body = msg.get(kind, {})
    names = [f'{c["component"]}({c.get("name", "")})'.replace("()", "") for c in body.get("components", [])]
    return f'{{"type":"a2ui", {kind} {body.get("surfaceId")}: {", ".join(names)}}}  (--raw for full JSON)'


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("text", nargs="?", default="give me restaurants nearby")
    p.add_argument("--tap", metavar="RESTAURANT_ID", help="send a card tap (show_details) instead of text")
    p.add_argument("--session", default="cli")
    p.add_argument("--url", default="ws://localhost:8000/ws")
    p.add_argument("--raw", action="store_true", help="print a2ui frames as full JSON")
    if not sys.argv[1:]:
        print(__doc__)
    asyncio.run(main(p.parse_args()))
