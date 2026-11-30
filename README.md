# Circuit-Breaker Cloud Travel Service (P24)

Complete Python 3.12/FastAPI implementation of the SRS. Components: Gateway, Flights, Hotels, Payments, PostgreSQL and Redis.

```mermaid
flowchart LR
 U[Traveler/Admin] --> G[Gateway :8000]
 G -->|Circuit Breaker| F[Flights :8001]
 G -->|Circuit Breaker| H[Hotels :8002]
 G -->|Circuit Breaker| P[Payments :8003]
 G --> DB[(PostgreSQL)]
 G --> R[(Redis breaker state + cache)]
```

## Run
```bash
docker compose up --build -d
docker compose ps
```
Swagger: Gateway `http://localhost:8000/docs`; providers on ports 8001-8003.

Seeded credentials: traveler `varnika / traveler-pass`; admin `admin / admin-pass`.

## Demo
```bash
docker compose exec redis redis-cli flushall
python demo.py
```
The demo primes the cache, creates an idempotent booking, injects Hotels failure, trips the breaker after 3 failures, demonstrates the fast cached fallback on the 4th request, restores Hotels, waits 30 seconds and demonstrates HALF_OPEN -> CLOSED recovery.

## Payments degradation
```bash
docker compose stop payments
# POST /bookings now returns 202 PENDING_PAYMENT
docker compose start payments
# POST /bookings/{id}/retry-payment completes it
```

## Evidence
```bash
docker compose exec db psql -U ct -d ct -c "select * from bookings;"
docker compose exec db psql -U ct -d ct -c "select * from dependency_calls order by id desc limit 10;"
docker compose exec db psql -U ct -d ct -c "select * from breaker_events order by id desc;"
docker compose logs gateway | tail -50
python loadtest.py
```

## Cloud VM
Install Docker + Compose, copy/clone this folder, set a strong `JWT_SECRET`, then run `docker compose up --build -d`. Expose port 8000 only for the public gateway; provider ports can remain private for a stricter deployment.

## Web frontend

The gateway now serves a demonstration dashboard at **http://localhost:8000/** while Swagger remains at **http://localhost:8000/docs**.

- Traveler view: login, trip search, cached-fallback indicator, booking creation and booking history.
- Admin view: breaker states, failure counts, chaos controls (OK/SLOW/DOWN), metrics and breaker events.
- No Node.js or extra container is required; FastAPI serves the static HTML/CSS/JavaScript.

### Demo accounts

- Traveler: `varnika` / `traveler-pass`
- Admin: `admin` / `admin-pass`

## GitHub

The repository includes `.gitignore` and `.env.example`. Do not commit real secrets. Before a public/cloud deployment, replace the demonstration `JWT_SECRET` and database credentials with environment/secret-store values.
