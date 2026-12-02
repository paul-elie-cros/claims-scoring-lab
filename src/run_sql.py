"""Run the exploratory SQL files and print the results."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "claims.db"

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)

if __name__ == "__main__":
    with sqlite3.connect(DB) as con:
        for f in sorted((ROOT / "sql").glob("0[123]_*.sql")):
            print(f"\n== {f.name}")
            print(pd.read_sql(f.read_text(), con).to_string(index=False))
