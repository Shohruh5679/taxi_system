"""Build and seed the loopback-only development stack."""

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import subprocess

from prepare_routing import prepare


ROOT = Path(__file__).resolve().parents[1]


def compose(*args, capture=False, env=None):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE if capture else None, env=env,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--passenger", default="demo-passenger")
    parser.add_argument("--driver", choices=["demo-driver-1", "demo-driver-2"], default="demo-driver-1")
    parser.add_argument("--android-emulator", action="store_true")
    parser.add_argument("--fixture-routing", action="store_true", help="Use built-in route fixtures for offline tests.")
    args = parser.parse_args()
    if not re.fullmatch(r"demo-[A-Za-z0-9_-]{1,120}", args.passenger) or args.passenger.startswith("demo-driver-"):
        parser.error("Use a synthetic passenger name, such as demo-passenger.")

    environment = ROOT / ".env"
    try:
        with environment.open("x", encoding="utf-8") as env:
            env.write(f"POSTGRES_PASSWORD={secrets.token_hex(24)}\n")
            env.write(f"DJANGO_SECRET_KEY={secrets.token_hex(32)}\n")
    except FileExistsError:
        pass

    routing_mode = "fixture" if args.fixture_routing else "osrm"
    compose_env = {**os.environ, "KHIVA_ROUTING_PROVIDER": routing_mode}
    if not args.fixture_routing:
        prepare()
        compose("up", "-d", "--wait", "router", env=compose_env)
    compose("up", "-d", "--build", "--wait", "db", "backend", env=compose_env)
    compose("exec", "-T", "backend", "python", "manage.py", "migrate", "--noinput", env=compose_env)
    token = compose(
        "exec", "-T", "backend", "python", "manage.py", "seed_booking_demo",
        "--passenger", args.passenger, capture=True, env=compose_env,
    ).stdout.strip()
    driver_token = compose(
        "exec", "-T", "backend", "python", "manage.py", "seed_booking_demo",
        "--passenger", args.passenger, "--driver", args.driver, capture=True, env=compose_env,
    ).stdout.strip()
    if not all(re.fullmatch("[0-9a-f]{40}", value) for value in (token, driver_token)):
        raise RuntimeError("Unexpected demo token output.")
    compose("up", "-d", "--wait", "dispatch", env=compose_env)
    host = "10.0.2.2" if args.android_emulator else "127.0.0.1"
    config = {
        "KHIVA_API_URL": f"http://{host}:8000",
        "KHIVA_DEMO_TOKEN": token,
        "KHIVA_DEMO_DRIVER_TOKEN": driver_token,
    }
    (ROOT / "mobile" / ".local-booking.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8",
    )
    print("Demo ready. Flutter configuration saved in mobile/.local-booking.json.")


if __name__ == "__main__":
    main()
