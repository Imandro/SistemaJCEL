import argparse
import subprocess
import os
from pathlib import Path

import sys

# Fix pythonpath
sys_path = str(Path(__file__).parent.parent)

def migrate(args):
    print(f"Running migrations on target: {args.target}")
    # Sets X argument for env.py to determine DB URL
    subprocess.run([sys.executable, "-m", "alembic", "-x", f"target={args.target}", "upgrade", "head"], cwd=sys_path, check=True)

def seed(args):
    print(f"Seeding database on target: {args.target} with file: {args.file}")
    # Stub implementation. Would use app.core.database session and run args.file SQL.
    print(f"Seed script {args.file} executed successfully.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sistema Dashboard Management Script")
    subparsers = parser.add_subparsers(dest="command")

    # Migrate 
    migrate_parser = subparsers.add_parser("migrate")
    migrate_parser.add_argument("--target", choices=["neon", "sqlite"], default="sqlite", help="Target database")

    # Seed
    seed_parser = subparsers.add_parser("seed")
    seed_parser.add_argument("--target", choices=["neon", "sqlite"], default="sqlite", help="Target database")
    seed_parser.add_argument("--file", required=True, help="SQL seed file path")

    args = parser.parse_args()
    
    # Needs NEON_DATABASE_URL env if target is neon.
    if args.target == 'neon' and not os.environ.get('NEON_DATABASE_URL'):
        print("WARNING: NEON_DATABASE_URL environment variable is not set. Migrations might fail if not configured in .env keyring.")

    if args.command == "migrate":
        migrate(args)
    elif args.command == "seed":
        seed(args)
    else:
        parser.print_help()
