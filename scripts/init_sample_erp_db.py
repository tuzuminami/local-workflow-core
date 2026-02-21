"""Initialize sample ERP SQLite DB for workflow demos."""

from __future__ import annotations

import argparse
import sys

from local_workflow_core.runtime.sample_data import init_sample_erp_db


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db-path", default="examples/data/erp_sample.db")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    db_path = init_sample_erp_db(args.db_path)
    print(f"ERP_DB_READY:{db_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

