"""
Development settings for the Project-Yatra.
"""

from .base import *

DEBUG = True
ALLOWED_HOSTS = ['*']

SECRET_KEY = "h-jl2zad^o@u^j&a+*&iex@$!5=gfllpmb$x56^pb9)ldr0tq+"

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}