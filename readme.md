# WatchMate

A Django REST Framework API for a movie/show watchlist platform. Users can browse streaming platforms, view watchlisted titles, and leave one review per title with a 1–5 star rating. JWT access/refresh authentication is provided via `djangorestframework-simplejwt`, including JWT issuance during registration. The project also retains a DRF login endpoint for legacy DRF tokens.

## Tech Stack

- **Python** 3.13
- **Django** 6.0
- **Django REST Framework** 3.17
- **SQLite** (default dev database)
- **JWT Authentication** (`djangorestframework-simplejwt`) — the project-wide default authentication class
- **Token Authentication** (`rest_framework.authtoken`) — used by the legacy `/account/login/` endpoint and retained in the database for existing token-auth clients
- **python-dotenv** for environment variable management

## Project Structure

```
watchmate/
├── manage.py                      # Django management entrypoint
├── requirements.txt               # Python dependencies
├── .env                            # Environment variables (SECRET_KEY, etc.)
├── db.sqlite3                     # SQLite database (dev)
│
├── watchmate/                     # Project configuration
│   ├── __init__.py
│   ├── settings.py                # Installed apps, DRF config, DB config
│   ├── urls.py                    # Root URL routing
│   ├── asgi.py
│   └── wsgi.py
│
├── watchlist_app/                 # Core app: platforms, watchlist, reviews
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py                  # StreamPlatform, WatchList, Review
│   ├── views.py
│   ├── urls.py
│   ├── tests.py
│   ├── migrations/
│   └── api/
│       ├── serializers.py         # ReviewSerializer, WatchlistSerializer (nests reviews), StreamPlatformSerializer (nests watchlist)
│       ├── views.py                # StreamPlatformVS (ModelViewSet), WatchListAV/DetailsAV, ReviewCreate/List/Details
│       ├── permissions.py         # IsAdminOrReadOnly, IsReviewUserOrReadOnly
│       └── urls.py                # /watch/ routes (DefaultRouter for stream platforms)
│
└── user_app/                      # Auth app: registration, login/logout, JWT
    ├── __init__.py
    ├── admin.py
    ├── apps.py
    ├── models.py                  # post_save signal: auto-creates an auth Token for every new User
    ├── views.py
    ├── tests.py
    ├── migrations/
    └── api/
        ├── serializers.py         # RegistrationSerializer
        ├── views.py               # registration_view, logout_view
        └── urls.py                 # /account/ routes
```

## Data Models

**StreamPlatform** (`watchlist_app/models.py`)
- `name`, `about`, `website`
- Has many `WatchList` entries (`related_name='watchlist'`)

**WatchList**
- `title`, `storyline`
- `platform` — FK to `StreamPlatform`
- `avg_rating`, `number_rating` — updated automatically when a review is created
- `created`, `active`

**Review**
- `review_user` — FK to `User`
- `rating` (1–5, validated), `description`
- `watchlist` — FK to `WatchList` (`related_name='reviews'`)
- `active`, `created`, `updated`
- One review per user per watchlist entry is enforced in `ReviewCreate`
- In API responses `review_user` is shown as the username (read-only) and the `watchlist` field is omitted

**Nested responses** — `WatchList` responses include their `reviews`, and `StreamPlatform` responses include their `watchlist` entries (each with its reviews).

## API Endpoints

### Auth — `/account/`

| Method | Endpoint                      | Required headers                                      | Description |
|--------|-------------------------------|-------------------------------------------------------|-------------|
| POST   | `/account/register/`          | `Content-Type: application/json`                      | Register a user (`username`, `email`, `password`, `password2`); returns user details plus a JWT access/refresh pair |
| POST   | `/account/login/`             | `Content-Type: application/json`                      | Obtain a legacy DRF auth token (username/password) |
| POST   | `/account/logout/`            | Optional `Authorization: Bearer <access_token>`        | Return a logout acknowledgement; JWTs are not revoked and legacy DRF tokens are not deleted |
| POST   | `/account/api/token/`         | `Content-Type: application/json`                      | Obtain a JWT access + refresh pair (username/password) |
| POST   | `/account/api/token/refresh/` | `Content-Type: application/json`                      | Exchange a refresh token for a new access token (refresh tokens are rotated) |

Registration fails if the passwords don't match or the email is already in use. A successful registration returns a JWT pair in the `token.refresh` and `token.access` fields. A DRF token is still created automatically for every new user via a `post_save` signal (`user_app/models.py`), but protected API endpoints use JWT authentication by default.
Send the refresh token in the JSON body of the refresh endpoint; it does not require an `Authorization` header. The current logout endpoint only returns `"Logout successful!"`; it does not revoke the supplied JWT or delete the user's DRF token.

### Watchlist — `/watch/`

| Method | Endpoint                    | Required headers | Description |
|--------|-----------------------------|------------------|-------------|
| GET    | `/watch/list/`              | None             | List all watchlist entries |
| POST   | `/watch/list/`              | `Authorization: Bearer <access_token>` (staff); `Content-Type: application/json` | Create a watchlist entry |
| GET    | `/watch/detail/<id>/`       | None             | Retrieve a watchlist entry |
| PUT    | `/watch/detail/<id>/`       | `Authorization: Bearer <access_token>` (staff); `Content-Type: application/json` | Update a watchlist entry |
| DELETE | `/watch/detail/<id>/`       | `Authorization: Bearer <access_token>` (staff) | Delete a watchlist entry |
| GET    | `/watch/`                   | None             | DRF router API root (links to `stream/`) |
| GET    | `/watch/stream/`            | None             | List stream platforms |
| POST   | `/watch/stream/`            | `Authorization: Bearer <access_token>` (staff); `Content-Type: application/json` | Create a stream platform |
| GET    | `/watch/stream/<id>/`       | None             | Retrieve a stream platform |
| PUT/PATCH | `/watch/stream/<id>/`     | `Authorization: Bearer <access_token>` (staff); `Content-Type: application/json` | Update a stream platform |
| DELETE | `/watch/stream/<id>/`       | `Authorization: Bearer <access_token>` (staff) | Delete a stream platform |
| POST   | `/watch/<id>/review-create/` | `Authorization: Bearer <access_token>`; `Content-Type: application/json` | Create a review for a watchlist entry |
| GET    | `/watch/<id>/review/`       | `Authorization: Bearer <access_token>` | List reviews for a watchlist entry (authentication required) |
| GET    | `/watch/review/<id>/`       | None             | Retrieve a review |
| PUT/PATCH | `/watch/review/<id>/`     | `Authorization: Bearer <access_token>` (owner or staff); `Content-Type: application/json` | Update a review |
| DELETE | `/watch/review/<id>/`       | `Authorization: Bearer <access_token>` (owner or staff) | Delete a review |

Stream platforms are served by a `ModelViewSet` registered on a `DefaultRouter`, so list/detail routes share one viewset. Write operations on watchlist and stream-platform endpoints require a staff user. Review detail reads are public; updating or deleting a review requires its owner or a staff user. `Content-Type: application/json` is needed when sending a JSON request body; `Accept: application/json` may be sent to explicitly request JSON responses. DRF also provides `HEAD` and `OPTIONS` on these API routes.

## Permissions

- **`IsAdminOrReadOnly`** — anyone can read; only staff users can write (watchlist and stream platform endpoints).
- **`IsReviewUserOrReadOnly`** — anyone can read; only the review's author (or a staff user) can update/delete it (object-level permission).
- **`IsAuthenticated`** — required to create a review and to list the reviews of a watchlist entry.

## Authentication

The project-wide default (`REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES']` in `settings.py`) is **JWT**. Registration already returns a token pair, or you can obtain one from `/account/api/token/`; send the access token on requests:

```
Authorization: Bearer <access_token>
```

`SIMPLE_JWT` is configured with `ROTATE_REFRESH_TOKENS = True`. The DRF Token and Basic authentication options are left commented out in `settings.py`. `/account/login/` continues to issue a legacy DRF token and `/account/register/` now issues JWT tokens, while protected endpoints will not accept `Authorization: Token <token>` unless `TokenAuthentication` is re-enabled in settings.

## Setup

1. Clone the repo and create a virtual environment:
   - For Mac
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```
   - For Windows
     ```
     python3 -m venv venv
     ./venv/bin/Scripts/activate
     ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a `.env` file in the project root with:
   ```
   SECRET_KEY=your-django-secret-key
   ```
4. Apply migrations:
   ```bash
   python manage.py migrate
   ```
5. Create a superuser (needed to manage platforms/watchlist via admin):
   ```bash
   python manage.py createsuperuser
   ```
6. Run the development server:
   ```bash
   python manage.py runserver
   ```

The API will be available at `http://127.0.0.1:8000/`, and the Django admin at `/admin/`.

## Example API Requests

### Register a user

```bash
curl -X POST http://127.0.0.1:8000/account/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "alice",
    "email": "alice@example.com",
    "password": "StrongPass123",
    "password2": "StrongPass123"
  }'
```

The response contains the new user's `username` and `email`, plus:

```json
{
  "token": {
    "refresh": "<refresh_token>",
    "access": "<access_token>"
  }
}
```

### Login with DRF token

```bash
curl -X POST http://127.0.0.1:8000/account/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "alice",
    "password": "StrongPass123"
  }'
```

### Get JWT access + refresh tokens

```bash
curl -X POST http://127.0.0.1:8000/account/api/token/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "alice",
    "password": "StrongPass123"
  }'
```

### Create a stream platform (staff only)

```bash
curl -X POST http://127.0.0.1:8000/watch/stream/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Netflix",
    "about": "Streaming platform",
    "website": "https://www.netflix.com"
  }'
```

### Create a watchlist entry

```bash
curl -X POST http://127.0.0.1:8000/watch/list/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "The Crown",
    "storyline": "A political drama set in the British monarchy.",
    "platform": 1,
    "active": true
  }'
```

### Create a review

```bash
curl -X POST http://127.0.0.1:8000/watch/1/review-create/ \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "rating": 5,
    "description": "Excellent production quality and storytelling."
  }'
```

## Postman Examples

Use the same payloads shown above in Postman by setting the request method, URL, and then opening the `Body` tab and selecting `raw` → `JSON`.

### Register a user

- Method: `POST`
- URL: `http://127.0.0.1:8000/account/register/`
- Body:

```json
{
  "username": "alice",
  "email": "alice@example.com",
  "password": "StrongPass123",
  "password2": "StrongPass123"
}
```

### Login with DRF token

- Method: `POST`
- URL: `http://127.0.0.1:8000/account/login/`
- Body:

```json
{
  "username": "alice",
  "password": "StrongPass123"
}
```

### Get JWT tokens

- Method: `POST`
- URL: `http://127.0.0.1:8000/account/api/token/`
- Body:

```json
{
  "username": "alice",
  "password": "StrongPass123"
}
```

### Refresh JWT token

- Method: `POST`
- URL: `http://127.0.0.1:8000/account/api/token/refresh/`
- Body:

```json
{
  "refresh": "<refresh_token>"
}
```

### Create a stream platform (staff only)

- Method: `POST`
- URL: `http://127.0.0.1:8000/watch/stream/`
- Headers:
  - `Authorization: Bearer <access_token>`
  - `Content-Type: application/json`
- Body:

```json
{
  "name": "Netflix",
  "about": "Streaming platform",
  "website": "https://www.netflix.com"
}
```

### Create a watchlist entry

- Method: `POST`
- URL: `http://127.0.0.1:8000/watch/list/`
- Headers:
  - `Authorization: Bearer <access_token>`
  - `Content-Type: application/json`
- Body:

```json
{
  "title": "The Crown",
  "storyline": "A political drama set in the British monarchy.",
  "platform": 1,
  "active": true
}
```

### Create a review

- Method: `POST`
- URL: `http://127.0.0.1:8000/watch/1/review-create/`
- Headers:
  - `Authorization: Bearer <access_token>`
  - `Content-Type: application/json`
- Body:

```json
{
  "rating": 5,
  "description": "Excellent production quality and storytelling."
}
```

For all protected routes in Postman, set the Authorization type to `Bearer Token` and paste the JWT access token in the token field. If the request is a `PUT` or `PATCH`, use the same JSON structure as the corresponding create payload and send it in the request body.

## Testing and Validation

Run the project checks before committing changes:

```bash
python manage.py check
python manage.py test
```

If you update models, also validate migrations before applying them:

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate
```

## Production Checklist

Before deploying this project beyond local development:

- Set `DEBUG = False` in `watchmate/settings.py`
- Configure a strong `SECRET_KEY` via environment variables
- Set `ALLOWED_HOSTS` and, if needed, `CSRF_TRUSTED_ORIGINS`
- Use a production-grade database instead of SQLite for multi-user workloads
- Serve the app behind HTTPS with a reverse proxy or cloud platform
- Collect static files before deployment:
  ```bash
  python manage.py collectstatic
  ```
- Review permission rules and authentication settings for production access control

## Troubleshooting

- If `401 Unauthorized` errors appear when creating reviews or watchlist entries, ensure you send a valid JWT in the `Authorization` header:
  ```http
  Authorization: Bearer <access_token>
  ```
- If `/account/api/token/` fails, verify the user was created successfully via `/account/register/` and that the credentials are correct.
- If `djangorestframework-simplejwt` import errors occur, reinstall dependencies from the project root:
  ```bash
  pip install -r requirements.txt
  ```
- If database migration errors occur, run `python manage.py migrate` after pulling new code or changing models.
- If the admin or protected endpoints do not work as expected, confirm that the app is running with the same virtual environment and that `.env` contains the expected `SECRET_KEY`.

## Notes

- `DEBUG` is currently hardcoded to `True` in `settings.py` — set this to `False` and configure `ALLOWED_HOSTS` before deploying.
- Registration (`/account/register/`) now returns both JWT `access` and `refresh` tokens. `/account/logout/` is currently an acknowledgement-only endpoint: it does not revoke JWTs or delete the user's DRF token.
- `user_app` is not currently registered in `INSTALLED_APPS`, but the token-creation signal still loads because `user_app/api/views.py` imports `user_app.models`; if this app is expanded, consider registering it explicitly and keeping the signal initialization clear.
- Watchlist rating logic (`avg_rating`) currently averages only the incoming rating with the existing average, not a true running mean across all reviews.
- This project currently uses SQLite in development; if the app is extended for production, consider switching to PostgreSQL or another multi-user database backend.
