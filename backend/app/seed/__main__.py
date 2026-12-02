import argparse

from app.db.session import SessionLocal
from app.seed.seeder import seed_database


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.seed")
    parser.add_argument(
        "--reset-demo",
        action="store_true",
        help="Wipe and reseed demo rows only (preserves non-demo users and ideas).",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        summary = seed_database(db, reset_demo=args.reset_demo)
        print("Idea2Proof seed completed:", summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
