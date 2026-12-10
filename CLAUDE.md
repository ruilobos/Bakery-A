# CLAUDE.md

Bakery is a Django app (originally an MSc prototype) that tracks a bakery's raw materials,
suppliers and products, and computes per-product cost and margin from recipe ingredients. It is
being hardened to production quality, and redesigned (features, GDPR, stack) along the way.

## Where things live

- **[`PLAN.md`](PLAN.md)** — the plan ([ADR-057](docs/decisions.md)): milestones, and the current
  wave's tasks (`W1.3` = wave 1, task 3) in order, plus an Inbox. **The only source of work**;
  short, so read it whole. Reference task IDs in plans, commits, PRs.
- **`docs/archive/`** — the old 326-row backlog (Epics 1–19, IDs like `3.58`), **frozen**: never a
  source of work, never edited (CI fails the PR), never read whole. ADRs still cite its IDs; a
  wave row that takes one over says `from 3.58`, and `docs_lookup old 3.58` prints that row.
- **`docs/`** — requirements, tech stack, the ADR log, open questions, the wave reviews. Read
  [`docs/README.md`](docs/README.md) before any *planning* work.
- **Never read the docs whole. Look up the piece you need** ([ADR-051](docs/decisions.md)):

```bash
python -m scripts.docs_lookup next              # the current wave's next task
python -m scripts.docs_lookup task W1.3         # a wave row, verbatim, with its branch
python -m scripts.docs_lookup adr 37 41         # ADR entries in full
python -m scripts.docs_lookup roadmap 11.1      # an open question
python -m scripts.docs_lookup req "User roles"  # a requirements section (`stack <heading>` for tech_stack.md)
```

- Work that waits on an open question in `docs/roadmap.md` is never put in a wave: make and log
  the ADR first. Settled questions are not re-opened; check an ADR's **Rejected** first.
- Docs state intent; the **code states fact**. Re-measure any number or constraint from a doc
  before it sets a task's scope (ADR-040).

## Workflow

- **`/next-task` executes a task** (ADR-038, ADR-051, ADR-057): the current wave's first open
  row, one task = one branch `w<wave>.<n>-<slug>` from updated `main` = one PR (ADR-037),
  squash-merged by the human. Plan Mode approval only for risky tasks (models/migrations,
  auth/security, >~5 files). It never merges or promotes. Confirm which task a change belongs to
  before broad work.
- **`/plan-wave` closes a wave and plans the next** (ADR-057): when every row is `Done` or
  `Dropped`, it writes the review into `docs/wave_reviews.md`, triages the Inbox, updates the
  milestones and drafts the next wave — always through Plan Mode, as one PR.
- `main` integrates; `production` is what's deployed (ADR-010). A release is its own PR from
  `main`, titled `Release vX.Y.Z` (ADR-042), merged with a merge commit (ADR-041);
  `.github/workflows/release.yml` tags it. Until 12.5, a `0.y.z` release PR records local
  verification of the `main` it promotes (ADR-050).
- `.claude/` holds procedure and pointers only, never the *why* (cite the ADR). Guard hooks:
  `.claude/settings.json` runs `scripts/guard_hooks.py` (task 1.15).
- Run `/clear` between tasks.

## Commands

```bash
# Host-side commands need Python 3.13, the image's (ADR-025): Django 5.2 will not install on 3.9
pip install -r requirements/dev.txt   # app + dev tooling, hashed (ADR-029); the image installs prod.txt
                                      # edit only requirements/*.in (UTF-8, never in Word), then
                                      # recompile all three with the uv commands in base.in's header
                                      # (CI: Lock drift fails a PR whose locks do not match)
cp .env.example .env                  # then fill it in: secrets come only from the environment (2.1)

python scripts/launch_local.py        # pull main, rebuild, migrate, serve :8000 beside postgres:17
                                      # --no-pull launches the checkout as it is
# Host-side dev server (reaches compose's postgres through .env's localhost DATABASE_URL):
DJANGO_SETTINGS_MODULE=bakery.settings.local python manage.py runserver            # bash
$env:DJANGO_SETTINGS_MODULE="bakery.settings.local"; python manage.py runserver    # PowerShell

python manage.py makemigrations && python manage.py migrate
pytest                                         # app tests, under bakery.settings.test; django_db needs postgres
python -m unittest discover -s scripts -t .    # scripts/ tooling tests (CI: "Tooling tests")
ruff check . && ruff format --check .          # lint + format (CI runs both)
python -m scripts.check_static_refs            # every template static path resolves (CI: Django checks)
python manage.py collectstatic --noinput
docker compose up --build                      # production image (DEBUG=False): rebuild after changes
```

CI: `.github/workflows/ci.yml` on every PR into `main`/`production`, its `Tests` job running
`pytest` against a `postgres:17` service (W1.1); `release.yml` tags releases. Every `ci.yml` job,
and `release.yml`'s `Validate release PR` on `production`, is a required check in the branch
rulesets (W1.6): renaming or adding a job means changing the ruleset too.

## Settings (ADR-028)

- `bakery/settings/base.py` **is production** and the default for `manage.py`, `wsgi.py`, `asgi.py`
  and the `Dockerfile`. Values come from the environment via `django-environ`. There is no
  `production.py`.
- `local.py` — `DEBUG = True`; must be requested via `DJANGO_SETTINGS_MODULE`.
- `test.py` — fast hasher, plain static storage; `pytest` uses it (`pyproject.toml`).
- `SECRET_KEY`, `DATABASE_URL` (2.1), `ALLOWED_HOSTS` and `DEBUG` (2.19) have **no default**: a
  missing one raises `ImproperlyConfigured` at boot. Locally they come from `.env`, even under
  `local.py`/`test.py`, which import `base.py` first; compose's `web` fixes its own `DEBUG` and
  `ALLOWED_HOSTS`; CI and the image build use public placeholders. `collectstatic` runs at image
  build on placeholders set **inline on the `Dockerfile`'s `RUN` line, never `ENV`** (ADR-049).
- `base.py` is **HTTPS-only** (2.4): it redirects plain HTTP and sets Secure cookies and HSTS.
  `local.py` and `test.py` turn the redirect off; compose's `web` alone sets `INSECURE_LOCAL_HTTP`.
- Database: PostgreSQL 17 (compose `postgres` service, published on `127.0.0.1` only).

## Code map and known quirks

- Apps: `core` (landing page), `accounts` (a custom `user_login` that **logs submitted passwords via
  `print()`** — a tracked issue, not a pattern), `control` (everything else, all in one
  `control/views.py`, routed under `/control/`).
- Model chain: `Supplier` (PK = `name`) → `RawMaterial` → `Bs_Ingredients` (→ `BaseRecipe`) and
  `Recipe_Ingredients` (→ `Product`).
- The Django admin runs on `bakery/admin.py`'s `BakeryAdminSite`, installed by `bakery/apps.py`:
  superusers only, and each page showing a model's rows logs an `admin_view` audit event (2.15).
  Each admin write is mirrored into `bakery.audit`, and the admin refuses to delete a `User`,
  while `control`'s user delete view deactivates it (W1.4): until 11.9, accounts are
  deactivated (2.27, ADR-054). `/admin/autocomplete/` returns 404, so
  `autocomplete_fields` stays unused until that endpoint logs its reads (2.28).
- Cost math lives in model `@property`s **and** is re-implemented inline with `float()` in
  `Dashboard`, `Base_recipe`, `Product_List`; margins exist only in the views. Change both until
  M3's costing service consolidates them.
- **Deliberate quirks, don't fix as a drive-by** (the guard hook blocks it): `categorie`,
  `Bs_Ingredients`, `Recipe_Ingredients` stay until a wave row that says `from 3.73` or `from 3.74`
  deletes them, in M3 (ADR-039);
  `Supplier.phone` is an `IntegerField`, `RawMaterial.quantity` a `CharField`.
- Views are generic CBVs with `fields = '__all__'`, no ModelForms; CSV exports are hand-built in
  views. Every view needs a login (`LoginRequiredMiddleware`, 2.17) unless marked
  `@login_not_required`, and `bakery/tests.py` pins that list. Each `control` view also carries its
  own guard, `LoginRequiredMixin` or `@login_required` (2.6): `control/tests.py` drops the
  middleware and expects every route still closed. The four user views also carry
  `SuperuserRequiredMixin` or `@superuser_required`, so a signed-in non-superuser gets 403 there
  (W1.3, ADR-058); M2 removes that check rather than layering roles on it. **Any signed-in user
  reaches every other `control` view** until M2 scopes them by bakery and role. Don't patch
  them as a drive-by.
- Templates per app (`APP_DIRS = True`); shared static in `bakery/static/`, no bundler.
