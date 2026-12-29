# WatchMate

A Django REST Framework API for a movie/show watchlist platform. Users can browse streaming platforms, view watchlisted titles, and leave one review per title with a 1–5 star rating. Authentication uses DRF Token authentication for registration, login, protected requests, and logout.

## Tech Stack

- **Python** 3.13
- **Django** 6.0
- **Django REST Framework** 3.17
- **SQLite** (default dev database)
- **Token Authentication** (`rest_framework.authtoken`) — the project-wide default authentication class
- **JWT Authentication** (`djangorestframework-simplejwt`) — available as dependency code but currently disabled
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
└── user_app/                      # Auth app: registration, login, logout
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
| POST   | `/account/register/`          | `Content-Type: application/json`                      | Register a user (`username`, `email`, `password`, `password2`) and return a DRF auth token |
| POST   | `/account/login/`             | `Content-Type: application/json`                      | Obtain a DRF auth token (username/password) |
| POST   | `/account/logout/`            | `Authorization: Token <token>`                       | Delete the user's current DRF auth token |

Registration fails if the passwords don't match or the email is already in use. A successful registration returns a DRF auth token in the `token` field. A DRF token is also created automatically for every new user via a `post_save` signal (`user_app/models.py`). Logging out deletes `request.user.auth_token`, so the deleted token can no longer authenticate requests.

### Watchlist — `/watch/`

| Method | Endpoint                    | Required headers | Description |
|--------|-----------------------------|------------------|-------------|
| GET    | `/watch/list/`              | None             | List all watchlist entries |
| POST   | `/watch/list/`              | `Authorization: Token <token>` (staff); `Content-Type: application/json` | Create a watchlist entry |
| GET    | `/watch/detail/<id>/`       | None             | Retrieve a watchlist entry |
| PUT    | `/watch/detail/<id>/`       | `Authorization: Token <token>` (staff); `Content-Type: application/json` | Update a watchlist entry |
| DELETE | `/watch/detail/<id>/`       | `Authorization: Token <token>` (staff) | Delete a watchlist entry |
| GET    | `/watch/`                   | None             | DRF router API root (links to `stream/`) |
| GET    | `/watch/stream/`            | None             | List stream platforms |
| POST   | `/watch/stream/`            | `Authorization: Token <token>` (staff); `Content-Type: application/json` | Create a stream platform |
| GET    | `/watch/stream/<id>/`       | None             | Retrieve a stream platform |
| PUT/PATCH | `/watch/stream/<id>/`     | `Authorization: Token <token>` (staff); `Content-Type: application/json` | Update a stream platform |
| DELETE | `/watch/stream/<id>/`       | `Authorization: Token <token>` (staff) | Delete a stream platform |
| POST   | `/watch/<id>/review-create/` | `Authorization: Token <token>`; `Content-Type: application/json` | Create a review for a watchlist entry |
| GET    | `/watch/<id>/review/`       | `Authorization: Token <token>` | List reviews for a watchlist entry (authentication required) |
| GET    | `/watch/review/<id>/`       | None             | Retrieve a review |
| PUT/PATCH | `/watch/review/<id>/`     | `Authorization: Token <token>` (owner or staff); `Content-Type: application/json` | Update a review |
| DELETE | `/watch/review/<id>/`       | `Authorization: Token <token>` (owner or staff) | Delete a review |

Stream platforms are served by a `ModelViewSet` registered on a `DefaultRouter`, so list/detail routes share one viewset. Write operations on watchlist and stream-platform endpoints require a staff user. Review detail reads are public; updating or deleting a review requires its owner or a staff user. `Content-Type: application/json` is needed when sending a JSON request body; `Accept: application/json` may be sent to explicitly request JSON responses. DRF also provides `HEAD` and `OPTIONS` on these API routes.

## Permissions

- **`IsAdminOrReadOnly`** — anyone can read; only staff users can write (watchlist and stream platform endpoints).
- **`IsReviewUserOrReadOnly`** — anyone can read; only the review's author (or a staff user) can update/delete it (object-level permission).
- **`IsAuthenticated`** — required to create a review and to list the reviews of a watchlist entry.

## Authentication

The project-wide default (`REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES']` in `settings.py`) is **DRF Token authentication**. Obtain a token from `/account/register/` or `/account/login/`, then send it on protected requests:

```
Authorization: Token <token>
```

JWT authentication and JWT refresh-token settings are commented out in `settings.py` and `user_app/api/urls.py`. They are not active unless explicitly uncommented.

### Switching from JWT to DRF Token authentication

The project is currently configured for DRF Token authentication. If JWT was previously enabled, switch back by updating these files:

1. **`watchmate/settings.py`**
   - Enable `rest_framework.authentication.TokenAuthentication`:
     ```python
     'DEFAULT_AUTHENTICATION_CLASSES': [
         'rest_framework.authentication.TokenAuthentication',
     ],
     ```
   - Comment out `rest_framework_simplejwt.authentication.JWTAuthentication` in `DEFAULT_AUTHENTICATION_CLASSES`.
   - Comment out `SIMPLE_JWT` if JWT-specific settings are not needed.
   - Global throttling classes are currently disabled. Review endpoints define their own throttle classes; see [Throttling](#throttling) below.

2. **`user_app/api/views.py`**
   - Import `rest_framework.authtoken.models.Token`.
   - In `registration_view`, create/get the user's DRF token and return `token.key`.
   - In `logout_view`, delete `request.user.auth_token`.
   - Uncomment `@permission_classes([IsAuthenticated])` on `logout_view` if logout should require authentication.

3. **`user_app/api/urls.py`**
   - Keep or uncomment the `rest_framework.authtoken.views.obtain_auth_token` import.
   - Keep `/account/login/` connected to `obtain_auth_token`.
   - Keep `/account/register/` and `/account/logout/` routes enabled.
   - Comment out the JWT `TokenObtainPairView` and `TokenRefreshView` routes.

4. **`user_app/models.py`**
   - Keep the `post_save` signal active so every new user receives a DRF token automatically.

After switching, protected requests must use:

```http
Authorization: Token <token>
```

JWT routes and imports should remain commented until JWT authentication is enabled again.

### Switching from DRF Token authentication back to JWT

Reverse the configuration above:

1. In `watchmate/settings.py`, disable `rest_framework.authentication.TokenAuthentication` and enable `rest_framework_simplejwt.authentication.JWTAuthentication`. Keep only one authentication class in `DEFAULT_AUTHENTICATION_CLASSES` unless Basic or mixed authentication is intentionally desired. Uncomment `SIMPLE_JWT` to configure refresh-token behavior.
2. In `user_app/api/urls.py`, uncomment the `rest_framework_simplejwt.views` imports and both `/account/api/token/` routes:
   ```python
   path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
   path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
   ```
3. In `user_app/api/views.py`, import `RefreshToken`, then return `refresh` and `access` in the registration response instead of `token.key`. The JWT response shape is:
   ```python
   data['token'] = {
       'refresh': str(refresh),
       'access': str(refresh.access_token),
   }
   ```
4. For JWT logout, remove `request.user.auth_token.delete()` and implement refresh-token revocation or blacklisting if required. Note that access tokens remain valid until expiration unless a separate blacklist mechanism is added.
5. Protected requests then use `Authorization: Bearer <access_token>`.

### Throttling

Global throttling is disabled because `DEFAULT_THROTTLE_CLASSES` is commented out in `watchmate/settings.py`. Rate values still exist, and individual review endpoints enable throttling locally:

| Endpoint | Throttle | Limit |
|---|---|---|
| `POST /watch/<id>/review-create/` | `ReviewCreateThrottle` (`UserRateThrottle`) | 2 requests/day per authenticated user |
| `GET /watch/<id>/review/` | `ReviewListThrottle` (`UserRateThrottle`) | 15 requests/day per authenticated user |
| `GET /watch/<id>/review/` | `AnonRateThrottle` | 5 requests/day per client IP |
| `/watch/review/<id>/` | `ScopedRateThrottle`, scope `review_detail` | 5 requests/day per authenticated user or anonymous client IP |

The review-list view permits anonymous requests through its permission check so the anonymous throttle can count them, then rejects them as unauthenticated. Thus the first five anonymous requests normally return `401 Unauthorized` with `"Authentication credentials were not provided."`; subsequent requests in that window return `429 Too Many Requests`. These limits use Django REST Framework's cache-backed throttling and are approximate request-rate controls, not a security boundary.

To throttle all API views by default, uncomment and configure `DEFAULT_THROTTLE_CLASSES` in `watchmate/settings.py`. That would additionally apply the configured `anon` (`5/day`) and `user` (`10/day`) limits to views that do not override throttling locally.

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

The response contains the new user's `username` and `email`, plus a DRF auth token:

```json
{
  "token": "<token>"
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

### Logout

```bash
curl -X POST http://127.0.0.1:8000/account/logout/ \
  -H "Authorization: Token <token>"
```

Logout deletes the authenticated user's DRF token. The token cannot be reused after this request.

### Create a stream platform (staff only)

```bash
curl -X POST http://127.0.0.1:8000/watch/stream/ \
  -H "Authorization: Token <token>" \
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
  -H "Authorization: Token <token>" \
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
  -H "Authorization: Token <token>" \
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

### Create a stream platform (staff only)

- Method: `POST`
- URL: `http://127.0.0.1:8000/watch/stream/`
- Headers:
  - `Authorization: Token <token>`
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
  - `Authorization: Token <token>`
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
  - `Authorization: Token <token>`
  - `Content-Type: application/json`
- Body:

```json
{
  "rating": 5,
  "description": "Excellent production quality and storytelling."
}
```

For protected routes in Postman, set the Authorization type to `Token` and paste the DRF auth token. If the request is a `PUT` or `PATCH`, use the same JSON structure as the corresponding create payload and send it in the request body.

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

- If `401 Unauthorized` errors appear when creating reviews or watchlist entries, ensure you send a valid DRF token in the `Authorization` header:
  ```http
  Authorization: Token <token>
  ```
- If `/account/login/` fails, verify the username and password and ensure the user was created successfully.
- If authentication packages fail to import, reinstall dependencies from the project root:
  ```bash
  pip install -r requirements.txt
  ```
- If database migration errors occur, run `python manage.py migrate` after pulling new code or changing models.
- If the admin or protected endpoints do not work as expected, confirm that the app is running with the same virtual environment and that `.env` contains the expected `SECRET_KEY`.

## Notes

- `DEBUG` is currently hardcoded to `True` in `settings.py` — set this to `False` and configure `ALLOWED_HOSTS` before deploying.
- `/account/register/` returns a DRF auth token. `/account/logout/` deletes `request.user.auth_token`, and JWT authentication is currently disabled.
- `user_app` is not currently registered in `INSTALLED_APPS`, but the token-creation signal still loads because `user_app/api/views.py` imports `user_app.models`; if this app is expanded, consider registering it explicitly and keeping the signal initialization clear.
- Watchlist rating logic (`avg_rating`) currently averages only the incoming rating with the existing average, not a true running mean across all reviews.
- This project currently uses SQLite in development; if the app is extended for production, consider switching to PostgreSQL or another multi-user database backend.
