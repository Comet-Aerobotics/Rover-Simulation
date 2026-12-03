#!/usr/bin/env python3
"""Call the configured Isaac Sim MCP server from a local Python environment."""

import argparse
import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def run(url: str, tool: str | None, arguments: dict) -> None:
    async with streamablehttp_client(url) as (reader, writer, _):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            if tool:
                result = await session.call_tool(tool, arguments)
                payload = (result.structuredContent or {}).get("result")
                if payload is not None:
                    try:
                        print(json.dumps(json.loads(payload), indent=2))
                    except (TypeError, json.JSONDecodeError):
                        print(payload)
                else:
                    print(json.dumps(result.model_dump(), indent=2))
            else:
                result = await session.list_tools()
                for item in result.tools:
                    print(f"{item.name}: {item.description.splitlines()[0] if item.description else ''}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000/mcp")
    parser.add_argument("--tool")
    parser.add_argument("--arguments", type=json.loads, default={})
    parser.add_argument("--arguments-file", help="JSON file containing tool arguments")
    parser.add_argument("--code-file", help="Python source to pass to execute_script")
    parser.add_argument("--label", help="Probe label injected into --code-file source")
    args = parser.parse_args()
    if args.code_file:
        from pathlib import Path

        if args.tool and args.tool != "execute_script":
            parser.error("--code-file requires --tool execute_script")
        args.tool = "execute_script"
        source = Path(args.code_file).read_text(encoding="utf-8")
        if args.label:
            source = f"AIAA_PROBE_LABEL = {args.label!r}\n" + source
        args.arguments = {"code": source}
    elif args.arguments_file:
        from pathlib import Path

        args.arguments = json.loads(Path(args.arguments_file).read_text(encoding="utf-8"))
    asyncio.run(run(args.url, args.tool, args.arguments))


if __name__ == "__main__":
    main()
