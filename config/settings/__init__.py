"""Select the settings module for the current environment.

Production must be opted into explicitly with ``DJANGO_ENV=production``;
everything else falls back to the development settings.
"""

import os

_environment = os.environ.get("DJANGO_ENV", "development").strip().lower()

if _environment in ("production", "prod"):
    from .prod import *  # noqa: F401,F403
else:
    from .dev import *  # noqa: F401,F403
