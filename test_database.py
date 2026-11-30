
from src.nutrition_expert.database.db_manager import DatabaseManager

database = DatabaseManager()

database.initialize_database()

with database.get_connection() as connection:
    cursor = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
    """)

    tables = cursor.fetchall()

    print("\nDatabase tables:")

    for table in tables:
        print("-", table["name"])

    print("\nTotal tables:", len(tables))
