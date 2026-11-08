"""Generate local credentials without changing the existing server .env."""
from pathlib import Path
import secrets
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=18080)
args = parser.parse_args()
if not 1024 <= args.port <= 65535:
    parser.error("port must be between 1024 and 65535")

path = Path(__file__).with_name(".env")
if path.exists():
    raise SystemExit("local-stack/.env already exists; keeping existing credentials")
values = {
    "SIMSTACK_PORT": str(args.port),
    "SIMSTACK_PUBLIC_URL": f"http://localhost:{args.port}",
    "SIMSTACK_MONGO_PASSWORD": secrets.token_hex(24),
    "SIMSTACK_S3_ACCESS_KEY_ID": "simstack-local",
    "SIMSTACK_S3_SECRET_ACCESS_KEY": secrets.token_hex(24),
    "SECRET_KEY": secrets.token_hex(32),
    "RUNNER_TOKEN_SECRET": secrets.token_hex(32),
    "ADMIN_EMAIL": "demo@example.org",
}
path.touch(mode=0o600)
path.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
print("Created local-stack/.env with private local credentials")
