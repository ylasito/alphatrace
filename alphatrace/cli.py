import argparse
import json
from dataclasses import asdict

from sqlalchemy.exc import SQLAlchemyError

from alphatrace.providers import FixtureProvider
from alphatrace.services import ingest
from alphatrace.storage import make_engine


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest AlphaTrace synthetic fixtures")
    subparsers = parser.add_subparsers(dest="command", required=True)
    fixture = subparsers.add_parser("ingest-fixtures")
    fixture.add_argument("--chain-id", type=int, default=1)
    args = parser.parse_args()

    try:
        engine = make_engine()
    except KeyError:
        parser.exit(1, "DATABASE_URL is required\n")
    try:
        print(json.dumps(asdict(ingest(engine, FixtureProvider(), args.chain_id))))
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    except SQLAlchemyError:
        parser.exit(
            1, "Database ingestion failed. Check connectivity and migrations.\n"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
