import sqlite3

db = sqlite3.connect("nutrition.db")
db.row_factory = sqlite3.Row

rules = db.execute("""
    SELECT * FROM rules
    WHERE enabled = 1 AND category = 'safety'
    ORDER BY priority DESC, rule_id
""").fetchall()

for rule in rules:
    print(f"\nRULE: {rule['name']}")

    conditions = db.execute("""
        SELECT fact_name, operator, expected_value
        FROM rule_conditions WHERE rule_id = ?
    """, (rule["rule_id"],)).fetchall()

    for c in conditions:
        print(f"  IF {c['fact_name']} {c['operator']} {c['expected_value']}")

    actions = db.execute("""
        SELECT action_type, output_value
        FROM rule_actions WHERE rule_id = ?
    """, (rule["rule_id"],)).fetchall()

    for a in actions:
        print(f"  THEN {a['action_type']}: {a['output_value']}")

db.close()






