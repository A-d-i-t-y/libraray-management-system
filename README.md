# Library Management System

A full-stack Library Management System built with Django, Django REST Framework, JWT authentication, and a vanilla HTML/CSS/JS frontend.

## Features
- Two roles: **Author** and **Member**, each with a dedicated dashboard and enforced permissions at the API level.
- Authors manage their own books (create/update/delete), and view stats + borrowing activity for their catalogue.
- Members browse/search/filter books, borrow and return books, and view their borrowing history and overdue items.
- JWT authentication (SimpleJWT) with register/login/refresh endpoints.
- Business rules: copy-count validation, active/inactive members, duplicate-borrow prevention, overdue detection, race-condition-safe borrow/return using `select_for_update`.
- Search, filter (`category`, `author`), ordering, and pagination (10/page) on the Books API.
- Swagger/OpenAPI docs via drf-spectacular.
- Postman collection included.
- Automated tests (23 tests) covering auth, books, borrowing, returning, overdue, and permissions.

## Technology Stack
Python 3, Django 6.1, Django REST Framework, djangorestframework-simplejwt, django-filter, drf-spectacular, SQLite, HTML/CSS/vanilla JS.

## Architecture
- `accounts/` — custom `User` model (email login, `role` field: AUTHOR/MEMBER)
- `library/` — domain models: `Author`, `Book`, `Member`, `BorrowRecord`; admin config; `seed_data` command; tests
- `api/` — DRF serializers, views, permissions, urls, custom exception handler
- `templates/` + `static/` — server-rendered frontend pages that talk to the REST API via `fetch`

## Installation

```bash
python -m venv venv
```

Activate it:
- **Windows (PowerShell):** `venv\Scripts\Activate.ps1`  (or `venv\Scripts\activate.bat` in cmd.exe)
- **macOS/Linux:** `source venv/bin/activate`

Then install and run (run each line separately — don't chain with `&&` in PowerShell):

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

Then open http://127.0.0.1:8000/

## Demo Credentials
| Role   | Email                    | Password    |
|--------|---------------------------|-------------|
| Admin  | admin@example.com         | Admin@123   |
| Author | author@example.com        | Author@123  |
| Author | george.orwell@example.com | Author@123  |
| Member | member@example.com        | Member@123  |
| Member | bob.smith@example.com     | Member@123  |

## API Endpoints
- `POST /api/auth/register/`, `POST /api/auth/login/`, `POST /api/auth/token/refresh/`, `GET /api/auth/me/`
- `GET/POST /api/authors/`, `GET/PUT/PATCH/DELETE /api/authors/<id>/`
- `GET/POST /api/books/` (supports `?search=`, `?category=`, `?author=`, `?ordering=`), `GET/PUT/PATCH/DELETE /api/books/<id>/`
- `GET/POST /api/members/`, `GET/PUT/PATCH/DELETE /api/members/<id>/`
- `POST /api/borrow/`, `POST /api/borrow/<id>/return/`, `GET /api/borrow/overdue/`
- `GET /api/members/<id>/borrow-history/`
- `GET /api/dashboard/` (role-specific stats)

Use header `Authorization: Bearer <access_token>` on protected endpoints.

## Swagger / API Docs
- Swagger UI: http://127.0.0.1:8000/api/docs/
- OpenAPI schema: http://127.0.0.1:8000/api/schema/

## Postman
Import `postman/Library_Management_System.postman_collection.json`. Set `base_url` and `access_token` collection variables (obtained from the Login request).

## Running Tests
```bash
python manage.py test
```
23 tests covering authentication, book CRUD/ownership/validation, borrowing, returning, overdue detection, and role-based permissions.

## Role / Permission Summary
- **Author**: manage own books only; cannot borrow/return; cannot see member borrowing details beyond their own books' activity.
- **Member**: browse/borrow/return books; cannot create/edit/delete books; cannot view other members' history.
- Enforced via DRF permission classes (`IsAuthor`, `IsMember`, `IsOwnerAuthor`, `IsOwnerMember`, `ReadOnlyOrIsAuthor`), not just the frontend.

## Business Logic
- Borrow: blocked if no available copies, member inactive, or an active borrow record already exists for that book+member. Decrements `available_copies`, sets `due_date` = now + 14 days.
- Return: only the borrowing member can return; blocked if already returned; increments `available_copies`.
- Overdue: `BORROWED` records with `due_date` in the past and no `returned_date` are flagged `OVERDUE` (checked lazily on dashboard/overdue endpoint access).
- Book validation: unique ISBN, `total_copies >= 1`, `0 <= available_copies <= total_copies`, cannot reduce `total_copies` below currently-borrowed count.

## Project Structure
```
library_management_system/
├── manage.py, requirements.txt, README.md, .gitignore
├── library_project/        # settings, urls, wsgi/asgi
├── accounts/                # custom User model
├── library/                  # Author/Book/Member/BorrowRecord models, admin, seed_data, tests
├── api/                       # serializers, views, permissions, urls
├── templates/                # login, register, author/member dashboards
├── static/css/, static/js/
└── postman/
```
