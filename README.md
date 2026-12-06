# Gym Membership and Appointment Management

**DSC5003 · Storing and Retrieving Data · Track 1: Database Application Development**

[Final project report (PDF, 9 pages)](docs/DSC5003-report.pdf) · [Recorded demonstration (Google Drive)](https://drive.google.com/file/d/1Q_ou2Beylm5xd3keT_4OapGo8d8Sn_6Z/view?usp=sharing)

This application manages class bookings, attendance and room use for a single gym. When two members request the last place in a class, the server checks availability inside a PostgreSQL transaction. A failed rescheduling request leaves the member’s original booking intact. The interface is built with Vue 3 and TypeScript, and the API uses Django REST Framework.

## Workflows

| Role | What the user can do |
| --- | --- |
| Member | Check membership eligibility, browse available classes, book a place, reschedule or cancel, and review booking history. |
| Trainer | View assigned sessions and their rosters, mark attendance, and correct a previous entry. |
| Administrator | Manage rooms, schedules and memberships, then review bookings, attendance and room utilisation by date. |

## Database evaluation

| Question | Recorded result |
| --- | --- |
| Can two requests claim the last place? | In each of three HTTP test rounds, eight members competed for one place and exactly one booking succeeded. |
| Do candidate indexes speed up the search for sessions with no bookings? | On a synthetic dataset of 100,000 bookings, median SQL execution time fell from 0.466 ms to 0.223 ms. |
| How does pagination affect the class report? | In a separate test with 5,000 sessions, median response time fell from 415.4 ms to 33.7 ms. The first page retained totals for the full date range. |

See the [experiment procedure](docs/member-f-reproduction.md), [measurement logs and query plans](validation/member-f/) and [SQL used to check report totals](sql/reporting-queries.sql).

## Run locally

Use Python 3.13, Node.js 24 and Docker Compose with the Docker engine running. Compose starts PostgreSQL 17 on local port 55432. Run the following from the repository root.

**macOS or Linux**

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt
cp -n backend/.env.example backend/.env
docker compose up -d --wait db
python backend/manage.py migrate
python backend/manage.py seed_demo
npm --prefix frontend ci
python backend/manage.py runserver 127.0.0.1:8000
```

<details>
<summary>Windows PowerShell commands</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
docker compose up -d --wait db
.\.venv\Scripts\python.exe backend/manage.py migrate
.\.venv\Scripts\python.exe backend/manage.py seed_demo
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

</details>

Leave the backend running. In a second terminal at the repository root, run `npm --prefix frontend run dev` (`npm.cmd --prefix frontend run dev` in PowerShell). Open the [local application](http://127.0.0.1:5173/).

### Explore the demo data

On first creation, the demo accounts below share the password `GymDemo123!`. Dates and schedules use Beijing time (UTC+8).

| Account | Local entry point |
| --- | --- |
| `member` or `member2` | [Class catalogue](http://127.0.0.1:5173/classes) |
| `trainer` | [Trainer schedule and rosters](http://127.0.0.1:5173/coach/sessions) |
| `admin` | [Operating reports](http://127.0.0.1:5173/reports) · [Django administration](http://127.0.0.1:5173/admin/) |

To verify how an attendance entry reaches the report, use the date printed by `seed_demo` and open the **舒展瑜伽** session in **出勤演示室**. On a fresh seed, one member is present, one is absent and one is unmarked. As `trainer`, mark **演示会员·小陈** present. As `admin`, refresh the attendance report. The rate rises from 50% (1 of 2 marked) to 66.7% (2 of 3 marked).

## Repository guide

| Location | Contents |
| --- | --- |
| [backend/](backend/) | Django models, migrations, business rules, API endpoints and tests |
| [frontend/](frontend/) | Vue application and browser tests |
| [sql/](sql/) | Membership eligibility, reporting and index evaluation queries |
| [scripts/](scripts/) and [validation/](validation/) | Local setup scripts, experiment runners and recorded results |
| [API reference](docs/api.md) | Endpoints and reporting metric definitions |

## Run the checks

From the repository root, use the project’s virtual environment. The backend test user needs permission to create a test database. Browser tests require Chrome, both services running and seeded demo data.

```sh
python backend/manage.py check
python backend/manage.py makemigrations --check --dry-run
python backend/manage.py test bookings.tests memberships.tests attendance.tests scheduling.tests evaluation.tests evaluation.contracts reports.tests --noinput
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

On Windows, use `.\.venv\Scripts\python.exe` for Python and `npm.cmd` for npm.
