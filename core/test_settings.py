from core.settings import *  # noqa: F403


DATABASES = {
    "default": {
        # Django creates this isolated in-memory database for each test run,
        # applies migrations to it, and destroys it when the tests finish.
        # The local PostgreSQL database and its migration history are untouched.
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
