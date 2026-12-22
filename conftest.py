import os

# Force SQLite for the suite unless explicitly opted into DATABASE_URL.
# Must run before Django settings are imported by pytest-django.
if os.environ.get("PYTEST_USE_DATABASE_URL", "").lower() not in {"1", "true", "yes"}:
	os.environ["DATABASE_URL"] = ""

import pytest


@pytest.fixture(autouse=True)
def isolate_test_media(settings, tmp_path):
	settings.MEDIA_ROOT = tmp_path / "media"
	# Always use local filesystem storage during tests — never hit Cloudinary.
	settings.STORAGES = {
		"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
		"staticfiles": {
			"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
		},
	}
	settings.DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"
	# Never hit the live Telegram bot or mailbox from the test suite.
	settings.TELEGRAM_BOT_TOKEN = ""
	settings.RESEND_API_KEY = ""
	settings.EMAIL_HOST_USER = ""
	settings.EMAIL_HOST_PASSWORD = ""
	settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
