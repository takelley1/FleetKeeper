# Path: simplectl/simplectl/wsgi.py
# Description: Provide the WSGI application entry point for the Simplectl Django project.
"""WSGI config for simplectl project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "simplectl.settings")

application = get_wsgi_application()
