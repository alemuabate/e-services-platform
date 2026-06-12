import time
import requests
from offline_db import OfflineDB

class SyncEngine:
    def __init__(self):
        self.db = OfflineDB()

    def sync(self):
        print("Syncing with backend...")

    def run(self):
        while True:
            self.sync()
            time.sleep(10)

