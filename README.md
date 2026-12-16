# Best Brains Future Island Preparatory School

A production-ready Django website for a K-12 school: admin-managed content, an
online admissions pipeline with private document handling, events and
announcements, a gallery, and an optional online application fee.

## Features

- **Fully admin-driven content** — every page section, nav link, banner, stat,
  testimonial, programme, staff profile, event, and announcement is editable in
  Django admin. No code changes required to update the site.
- **Admissions pipeline** — online application form with document uploads,
  reference codes (`BB-YYYY-NNNN`), parent status lookup, status-change emails,
  duplicate detection, CSV export, and one-click enrolment into the Basic-SMS
  school management system.
- **Private documents** — birth certificates, transcripts, and immunization
  records are stored outside the public media tree and streamed only to signed-in
  staff through an audited download view.
- **Newsletter** — double opt-in with signed confirmation and unsubscribe
  tokens.
- **SEO** — unique per-page titles/descriptions from PageHeader copy,
  self-referencing canonicals (query filters canonicalize to the clean page,
  `?page=N` pages self-canonicalize), Open Graph/Twitter cards with a default
  social image, Schema.org `School`/`WebSite`/`Event`/`NewsArticle`/`Course`/
  `Person`/`FAQPage`/`BreadcrumbList` JSON-LD, visible breadcrumbs, a sitemap
  covering static pages, events, announcements, programmes and staff, and
  `robots.txt`. Filtered, paginated, and utility pages (application status,
  submission confirmation, newsletter tokens) are `noindex`. Optional
  Search Console/Bing verification tokens and a GA4 ID are rendered from
  `GOOGLE_SITE_VERIFICATION`, `BING_SITE_VERIFICATION`, and
  `GOOGLE_ANALYTICS_ID` when set.
- **Accessibility** — skip link, visible focus states, `aria-current` navigation,
  reduced-motion support, and a no-JavaScript spinner fallback.
- **Hardened by default** — environment-split settings, HTTPS/HSTS in
  production, secure cookies, rate limiting on public forms, honeypot fields,
  private media storage, and a fail-closed production configuration.

## Stack

Django 6.1 · PostgreSQL · WhiteNoise · Gunicorn · nginx · Docker Compose ·
Bootstrap 5.3 (self-hosted) · Pillow · django-ratelimit

## Local development

```bash
uv sync
cp .env.example .env          # fill in values
uv run python manage.py migrate
uv run python manage.py seed_school_data
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

The site is at http://127.0.0.1:8000/ and admin at
http://127.0.0.1:8000/admin/. Email is printed to the console in development.

### Tests and lint

```bash
uv run python manage.py test
uv run ruff check .
uv run python manage.py check --deploy   # with production env vars
```

## Configuration

Configuration is read from the environment (and `.env` in development). See
`.env.example` for every variable. The important ones:

| Variable | Purpose |
| --- | --- |
| `DJANGO_ENV` | `development` (default) or `production` |
| `DJANGO_SECRET_KEY` | Required in production, 50+ random characters |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated public hostnames |
| `DJANGO_TIME_ZONE` | Local timezone for events and emails |
| `SITE_BASE_URL` | Absolute base URL used in emails |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` | PostgreSQL connection |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | SMTP delivery |
| `NOTIFICATION_EMAILS` | Staff inboxes for new applications/inquiries |
| `BASIC_SMS_*` | School management system sync |
| `PAYMENT_PROVIDER`, `*_SECRET_KEY`, `APPLICATION_FEE_AMOUNT` | Optional fees |

`DJANGO_ENV=production` refuses to start if the secret key, allowed hosts,
database, or email backend are still development defaults.

## Deployment with Docker

```bash
cp .env.production.example .env.production
# edit .env.production, then:
docker compose up -d --build
docker compose logs -f web
```

The web container runs migrations, creates the cache table, collects static
files, and starts Gunicorn. nginx serves `/static/` and public `/media/`.
Private admission documents are **never** served by nginx; they go through the
authenticated Django view.

Put a TLS terminator (Caddy, Traefik, or certbot/nginx) in front of the compose
stack and forward `X-Forwarded-Proto: https`. The app already trusts that header
and redirects HTTP to HTTPS.

### First deploy checklist

1. `cp .env.production.example .env.production` and set a fresh
   `DJANGO_SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(64))"`).
2. Rotate the Basic-SMS master API key and put the new value in
   `.env.production` (the old key was exposed in a committable example file).
3. Set `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `SITE_BASE_URL`.
4. Configure SMTP and `NOTIFICATION_EMAILS`.
5. Run `docker compose up -d --build`.
6. Create the first admin: `docker compose exec web python manage.py createsuperuser`.
7. Seed content (optional): `docker compose exec web python manage.py seed_school_data`.
8. Configure automated backups (below).

## Backups

```bash
./deploy/backup.sh
```

Writes a gzipped `pg_dump`, a public-media archive, and a private-media archive
to `./backups/`, keeping 30 days by default. Schedule it with cron:

```cron
15 2 * * * cd /srv/bestbrains && BACKUP_DIR=/srv/backups ./deploy/backup.sh >> /var/log/bestbrains-backup.log 2>&1
```

Back up `private_media` with the same care as the database: it contains minors'
identity documents.

## Project layout

```
config/settings/      base / dev / prod settings
school/models.py      all editable content and admissions models
school/views.py       public pages, admissions, payments, private downloads
school/services/      Basic-SMS sync, transactional email, payment providers
school/admin.py       admin configuration, exports, enrolment actions
templates/            public pages, email templates, admin dashboard
deploy/               entrypoint, nginx, backup script
```

## Security notes

- Admission documents use `PrivateMediaStorage`; do not move them under
  `MEDIA_ROOT`.
- Public forms are rate limited per IP (`django-ratelimit`). Adjust the rates in
  `school/views.py` if a shared campus network needs higher limits.
- The application-status lookup requires both the reference code and the parent
  email, and is rate limited to slow enumeration.
- Run `python manage.py check --deploy` before every release.
