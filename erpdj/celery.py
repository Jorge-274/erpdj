from __future__ import absolute_import, unicode_literals
import os
from celery import Celery
from django.conf import settings

from .settings import CELERY_BROKER_URL

broker_connection_retry_on_startup = True

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'yaguaretesystem.settings')

app = Celery('x', broker=CELERY_BROKER_URL, include=['core.tasks', 'contabilidad.tasks'])

# Configure Celery using settings from Django settings.py.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load tasks from all registered Django app configs.
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)


