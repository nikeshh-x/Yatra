# Yatra

Multi-vendor tourism booking platform for Nepal.

> *Your journey, our path.*

## Structure

- `backend/` — Django REST API

## Stack

Django · DRF · PostgreSQL · Redis · Celery · Khalti · OpenAI

## Local Development

```bash
cd backend
uv sync
uv run python manage.py migrate
uv run python manage.py runserver