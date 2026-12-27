import json
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

# 在独立进程中加载配置，避免当前进程已加载的环境变量干扰
DUMP = """
import json, django
django.setup()
from django.conf import settings
from django.db import connections
print(json.dumps({
    "engine": connections["default"].settings_dict["ENGINE"],
    "host": connections["default"].settings_dict["HOST"],
    "cacheops": settings.CACHEOPS_REDIS,
    "redis": settings.CACHES["redis"]["LOCATION"],
    "django_redis": settings.CACHES["django_redis"]["LOCATION"],
}, default=dict))
"""


class TestSettings(SimpleTestCase):
    @staticmethod
    def load(**variables) -> dict:
        env = {key: value for key, value in os.environ.items() if not key.startswith("PORSCHE_")}
        env |= {"DJANGO_SETTINGS_MODULE": "porsche.settings", "PYTHONPATH": str(settings.BASE_DIR)} | variables
        output = subprocess.run(
            [sys.executable, "-c", DUMP],
            env=env,
            cwd=settings.BASE_DIR,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(output.stdout.splitlines()[-1])

    def test_sqlite_by_default(self):
        self.assertEqual(self.load()["engine"], "django.db.backends.sqlite3")

    def test_postgres_selected_when_host_is_set(self):
        config = self.load(PORSCHE_DATABASES__postgres__HOST="db.internal")
        self.assertEqual(config["engine"], "django.db.backends.postgresql")
        self.assertEqual(config["host"], "db.internal")

    def test_redis_environment_variables_take_effect(self):
        config = self.load(
            PORSCHE_REDIS_HOST="redis.internal",
            PORSCHE_REDIS_PORT="6380",
            PORSCHE_REDIS_PASSWORD="p@ss/word",
        )
        self.assertEqual(config["cacheops"]["host"], "redis.internal")
        self.assertEqual(config["cacheops"]["port"], 6380)
        self.assertEqual(config["cacheops"]["password"], "p@ss/word")
        self.assertEqual(config["redis"], "redis://:p%40ss%2Fword" + chr(64) + "redis.internal:6380")
        self.assertEqual(config["django_redis"], "redis://@redis.internal:6380/2")
