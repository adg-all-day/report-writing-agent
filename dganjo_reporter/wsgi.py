"""WSGI config for dganjo_reporter."""
from __future__ import annotations

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "dganjo_reporter.settings")

application = get_wsgi_application()
