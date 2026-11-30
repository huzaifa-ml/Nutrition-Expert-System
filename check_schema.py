import sqlite3

db = sqlite3.connect("nutrition.db")

for table in ["rules", "rule_conditions", "rule_actions"]:
    print("\nTABLE:", table)
    columns = db.execute(
        "PRAGMA table_info(" + table + ")"
    ).fetchall()

    for column in columns:
        print(f"{column[1]} ({column[2]})")

db.close()
