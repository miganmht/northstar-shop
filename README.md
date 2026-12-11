# Northstar shopping website

A working learning project inspired by Amazon and Digikala, with an original storefront design. Separate frontend and Django/Python backend. No agents are implemented.

## Project definition

**Goal:** let a shopper discover products, create a username/password account, and maintain a private shopping cart.

**Included:** signup, login/logout, password hashing and validation, searchable product catalog, category filters, sorting, pagination, product details, adding products, changing quantities, removing products, and a cart that survives logout and server restarts. Prices and totals are calculated in the backend using decimal arithmetic. Stock and quantity limits are enforced server-side. Carts do not reserve stock.

**Not included:** checkout, orders, payments, shipping, password recovery, seller accounts, or AI agents. This is a local development application, not a production marketplace.

## Run on Windows

Requires Python 3.12 or later. From this folder:

```powershell
.\start.ps1
```

The script creates a virtual environment if needed, installs Django, applies migrations, imports the bundled catalog, and runs both servers. Open **http://127.0.0.1:8001**. Keep the terminal open; Ctrl+C stops the app. Use one launcher at a time; ports 8000 and 8001 must be free. Create an account in the website; there are no preset credentials.

Alternatively, set up once:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements-lock.txt
cd backend
..\.venv\Scripts\python manage.py migrate
..\.venv\Scripts\python manage.py seed_products
```

Run backend in one terminal from `shopping-site/backend`:

```powershell
..\.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

Run frontend in another terminal from `shopping-site`:

```powershell
.\.venv\Scripts\python frontend/dev_server.py
```

## Structure

```text
shopping-site/
  backend/
    config/                  Django settings, URLs, WSGI entry point
    shop/
      models.py              Products and per-user cart items
      services.py            Cart business rules, reusable by future tools
      views.py               JSON API, authentication, catalog queries
      migrations/            Database schema history
      management/commands/seed_products.py
      data/products.json     Bundled public sample catalog
      tests.py               Authentication, isolation, search, cart, CSRF tests
  frontend/
    index.html               Semantic storefront and dialogs
    styles.css               Responsive visual design
    app.js                   UI and API integration; no build step
    dev_server.py            Local static server + /api proxy
  start.ps1                  Windows development launcher
```

The browser talks to the frontend on port 8001. Its local server forwards `/api/` to Django on port 8000, keeping cookies and CSRF protection on the same browser origin. Frontend assets and backend logic are separate. SQLite stores accounts, imported products, sessions, and carts in `backend/db.sqlite3` (ignored by Git).

## Product source

The bundled catalog contains 194 sample products across 24 categories from [DummyJSON Products](https://dummyjson.com/docs/products), fetched December 7, 2026. Data comes from `https://dummyjson.com/products?limit=0`. These are fictional sample listings, not live retailer inventory. Prices are treated as USD. Imported thumbnail URLs are displayed directly; images require internet and have a fallback when unavailable. Google Fonts is optional; system fonts work offline.

The bundled JSON lets setup and catalog browsing work without contacting the product API. Import is repeatable: existing products are updated by source ID, rather than duplicated. `seed_products` does not delete existing products. Refresh from the online API from the backend folder:

```powershell
..\.venv\Scripts\python manage.py seed_products --online
```

If the online service is unavailable, the command uses the bundled snapshot. Refreshing does not rewrite the bundled snapshot.

## API contract

All paths have trailing slashes. Request and response bodies are JSON. Product prices, ratings, line totals, and subtotals are decimal strings. Mutations require the `X-CSRFToken` header, obtained from `GET /api/auth/session/`, plus browser session cookies. Signup/login rotate the token; use the new token returned in their responses. Validation failures return `{"error": "..."}`; Django CSRF/method errors can use HTML responses.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/api/auth/session/` | Current user or null, and `csrfToken` |
| POST | `/api/auth/signup/` | `{username, password}`; creates account and signs in |
| POST | `/api/auth/login/` | `{username, password}`; signs in |
| POST | `/api/auth/logout/` | Signs out; cart remains in database |
| GET | `/api/products/` | `q`, `category`, `sort`, `page`; 24 products/page |
| GET | `/api/cart/` | Current user's items, count, subtotal |
| POST | `/api/cart/` | `{product_id, quantity: 1}`; increments quantity |
| PATCH | `/api/cart/items/<product_id>/` | `{quantity}`; replaces quantity |
| DELETE | `/api/cart/items/<product_id>/` | Removes only this user's item |

Sort values: `featured` (highest rating), `price-asc`, `price-desc`, `name`. Quantities must be integers from 1 to 99 and cannot exceed product stock. Cart endpoints require login. Removing an absent item is safe to repeat.

## Verification

From the backend folder:

```powershell
..\.venv\Scripts\python manage.py check
..\.venv\Scripts\python manage.py makemigrations --check --dry-run
..\.venv\Scripts\python manage.py test
```

From the frontend folder, if Node.js is installed:

```powershell
node --check app.js
```

Manual acceptance: create account, search for a product, add it, change quantity in the cart, reload and check persistence, remove it, sign out, and sign in again. A second account must have its own cart.

Verified during implementation: 13 Django tests passed, system and migration checks passed, JavaScript/Python syntax checks passed, and the complete browser acceptance flow passed. Browser checks also covered product details, empty search results, category filtering, price sorting, and responsive layouts. The Windows launcher was exercised with both servers serving successfully. See `desktop-preview.png` and `mobile-preview.png` for visual previews.

Optional Django admin on **http://127.0.0.1:8000/admin/**; create your own admin using `manage.py createsuperuser`.

## Future agents

An agent can later search the product API and invoke the authenticated cart operations. `shop/services.py` holds cart rules so future tools can reuse them. Tool calls must derive the user from an authenticated session, never a model-supplied user ID. A future request such as “add two lamps” should resolve the product, ask for clarification when ambiguous, and invoke the same stock-checked cart operation. Agent tools, chat UI, model providers, and background tasks are intentionally not implemented.

## Before production

Replace the local frontend proxy and Django development server with a production reverse proxy and WSGI/ASGI deployment. Set `DJANGO_DEBUG=0`, a private `DJANGO_SECRET_KEY`, and `DJANGO_ALLOWED_HOSTS`; configure HTTPS, production CSRF origins, a production database, static assets, backups, request throttling for authentication, and operational monitoring. Run Django's deployment checks and address their findings. The included launcher and settings default to local development.
