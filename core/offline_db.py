import sqlite3

class OfflineDB:
    def __init__(self):
        self.conn = sqlite3.connect("kiosk.db")

    def save(self, service, data):
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS queue (service TEXT, data TEXT)"
        )
        self.conn.execute(
            "INSERT INTO queue VALUES (?, ?)",
            (service, data)
        )
        self.conn.commit()
