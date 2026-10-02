"""
Production settings for the Project-Yatra.
"""

from .base import *

DEBUG = False
ALLOWED_HOSTS = []

SECRET_KEY = "django-insecure-zkw0)jt)ne$i*7%vm(kxtqgo#%6vk)hs1kqoa-a&g66u3$#ola"
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'yatra_db',
        'USER': 'yatra_user',
        'PASSWORD': 'yatra_pass',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}