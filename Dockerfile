# Use the official Python image from the Docker Hub. The only place the Python
# version is set (ADR-025): CI's Django checks and the locks' --python-version
# (requirements/base.in) follow it.
FROM python:3.13-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
# The image runs production settings (ADR-028). Stated explicitly rather than
# inherited from manage.py's default, so the deployed module is visible here.
ENV DJANGO_SETTINGS_MODULE bakery.settings.base

# Set work directory
WORKDIR /code

# Install dependencies from the production lock (ADR-029). uv is build tooling,
# pinned here by version and digest, never a requirement. --require-hashes fails
# the build on any artifact that does not match the lock instead of shipping it.
# Only prod.txt is copied, so editing the other locks leaves this layer cached.
COPY --from=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f /uv /bin/uv
COPY requirements/prod.txt /code/requirements/
RUN uv pip install --system --no-cache --require-hashes -r requirements/prod.txt

# Copy project
COPY . /code/

# Collect static files. base.py requires these variables, so the build supplies
# placeholders for this one command (ADR-049). Keep them inline on this RUN line:
# through ENV they would persist into the running image, and a host that forgot a
# real value would boot on a placeholder instead of failing. They are public
# (`docker history`), so each is useless outside the build: a fake key, an
# .invalid host. bakery/tests.py fails if one moves to ENV or ARG.
RUN SECRET_KEY=build-only-placeholder \
    DATABASE_URL=postgres://build:build@build.invalid:5432/build \
    ALLOWED_HOSTS=build.invalid \
    DEBUG=False \
    python manage.py collectstatic --noinput

# Expose the port the app runs on
EXPOSE 8000

# Run the application
CMD ["sh", "-c", "python manage.py migrate && gunicorn --bind 0.0.0.0:8000 bakery.wsgi:application"]