"""Run the app with uvicorn on a loop that psycopg supports on every platform."""

import argparse
import asyncio
import sys

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve GitV locally")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    config = uvicorn.Config("gitv.api.app:app", host=args.host, port=args.port)
    server = uvicorn.Server(config)
    if sys.platform == "win32":  # psycopg async cannot use the Proactor loop
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(server.serve())


if __name__ == "__main__":
    main()
