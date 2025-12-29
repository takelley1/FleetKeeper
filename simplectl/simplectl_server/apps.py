# Path: simplectl/simplectl_server/apps.py
# Description: Configure the Simplectl server Django application settings.
"""Django app config for the Simplectl server."""

from django.apps import AppConfig

from simplectl_server.database import register_sqlite_pragmas


class SimplectlServerConfig(AppConfig):
    """Main app configuration for Simplectl Server."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "simplectl_server"

    def ready(self) -> None:
        """Register database connection pragmas when the app loads."""
        super().ready()
        register_sqlite_pragmas()
