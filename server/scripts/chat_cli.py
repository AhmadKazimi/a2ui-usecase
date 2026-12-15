"""Manual client for the restaurant agent: one turn per run.

  python scripts/chat_cli.py "give me restaurants nearby"
  python scripts/chat_cli.py --tap r3
  python scripts/chat_cli.py --catalog rev2 "any offers today?"   # app on catalog rev 2
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone

import websockets

CATALOGS = {
    "rev1": "https://example.com/catalogs/restaurant/v0_9/catalog.json",
    "rev2": "https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json",
}


def with_capabilities(frame: dict, catalog: str) -> dict:
    """`--catalog none` sends no capabilities, like today's app build (the server then uses rev 1)."""
    if catalog != "none":
        frame["a2uiClientCapabilities"] = {"v0.9": {"supportedCatalogIds": [CATALOGS[catalog]]}}
    return frame


def first_frame(args: argparse.Namespace) -> dict:
    return with_capabilities(_frame(args), args.catalog)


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
    p.add_argument("--catalog", choices=["none", *CATALOGS], default="rev2",
                   help="catalog the fake app advertises (default rev2; none = today's app)")
    if not sys.argv[1:]:
        print(__doc__)
    asyncio.run(main(p.parse_args()))
