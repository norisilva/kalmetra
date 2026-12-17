import argparse
import sys

from kalmetra_dashboard.server import LOOPBACK, DashboardServer, built_site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kalmetra-dashboard", description="The Kalmetra dashboard.")
    parser.add_argument("--port", type=int, default=8730, help="%(default)s")
    parser.add_argument("--api-port", type=int, default=8720, help="%(default)s")
    arguments = parser.parse_args(argv)
    try:
        server = DashboardServer(arguments.port, arguments.api_port, built_site())
    except OSError as error:
        print(f"kalmetra-dashboard: cannot listen on port {arguments.port}: {error.strerror or error}", file=sys.stderr)
        return 1
    print(f"kalmetra-dashboard: http://{LOOPBACK}:{arguments.port} (API: http://{LOOPBACK}:{arguments.api_port})", flush=True)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
