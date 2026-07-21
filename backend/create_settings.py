import asyncio
from databases import Database
from app.core.config import settings

async def main():
    db = Database(settings.get_database_url())
    await db.connect()
    await db.execute('''
        CREATE TABLE IF NOT EXISTS system_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            setting_key VARCHAR(100) UNIQUE NOT NULL,
            setting_value TEXT,
            description VARCHAR(255),
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    await db.disconnect()
    print("Table created successfully")

if __name__ == "__main__":
    asyncio.run(main())
