# Application tracker in Django

The `/api/v1/applications` endpoint of Job Copilot, written a second time with Django and Django REST framework. It
answers like [the FastAPI router](../backend/src/job_copilot_api/routers/applications.py), reads the same environment
variables, and uses the same table, so the two can run next to each other on one database.

```bash
cd apps/backend-django
pip install -e .
python manage.py migrate --fake-initial      # adopts the table if FastAPI has created it already
uvicorn jobtracker.asgi:application --port 8001
```

## How I know it behaves the same

[`apps/contract-tests`](../contract-tests) starts both servers and sends them the same HTTP requests. A test does not
know which server answers.

```bash
pip install -e "apps/backend[dev]" -e apps/backend-django
pytest apps/contract-tests                                        # 111 tests, SQLite
CONTRACT_POSTGRES_URL=postgresql://user:pw@localhost:5432/scratch \
  pytest apps/contract-tests                                      # 222 tests, SQLite and PostgreSQL
```

The second command drops and recreates the `public` schema of that database. Use an empty UTF-8 database.

The suite covers creating, listing, updating and deleting, every validation limit, token checks (expired, wrong
audience, wrong key, unsigned, wrong algorithm), records of other users, and the cross-origin rules for the extension.
One test runs both servers on one database at the same time.

## What needed work to match

| Django default | What the extension expects | Where |
|---|---|---|
| Validation errors are status 400, keyed by field | Status 422 with a `detail` list | `applications/errors.py` |
| A missing token is status 403 | Status 401 | `applications/auth.py` |
| Text is trimmed, and `5` becomes `"5"` | Text is stored as sent, and a number is an error | `applications/serializers.py` |
| SQLAlchemy URLs are unknown | `JOB_COPILOT_DATABASE_URL` works unchanged | `jobtracker/database.py` |

## Where it differs on purpose

| Request | FastAPI | Django |
|---|---|---|
| `?limit=-1` | SQLite: every row, past the maximum of 200. PostgreSQL: status 500 | Status 422 |
| A null character in a text | SQLite: stored. PostgreSQL: status 500 | Status 422 |
| `filled_at` on SQLite | No time zone, so a browser reads it as local time | Ends in `Z` |
| Reason a token was refused | Includes the text of the internal error | A fixed sentence |

Only the application tracker is ported. Profiles, form mapping and the model calls stay in FastAPI.
