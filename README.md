# Online Food Ordering System (Phase 2)

Flask + SQLite web application built from the Phase 1 SRS (v1.1). It follows the MVC pattern.

## Run it

```bash
pip install flask          # Python 3.10 or newer
python manage.py seed      # creates demo accounts and three restaurants
python manage.py run       # open http://127.0.0.1:5000
```

Demo accounts (created by `seed`): `admin@example.com / Admin#1234`, `customer@example.com / Customer#1234`,
`kitchen1@example.com / Kitchen#1234` (owns Nile Grill and Pasta Corner), `kitchen2@example.com / Kitchen#1234`,
`driver@example.com / Driver#1234`.

Without demo data: `python manage.py init` then `python manage.py create-admin you@example.com YourPassword`.

## Structure (MVC)

| Folder | Role |
|---|---|
| `models/` | Data access for the seven tables of SRS 6.2, plus the session cart |
| `controllers/` | One Flask blueprint per module (M1 to M9) |
| `services/` | Business rules: order states, payment (Strategy), events (Observer), delivery, admin |
| `templates/` | Views: HTML with Bootstrap, one folder per module |
| `tests/` | 66 automated test cases with SRS traceability |

## Modules (names as in SRS 6.4)

M1 Authentication and accounts, M2 Restaurant discovery, M3 Menu and cart, M4 Order management,
M5 Payment and refund, M6 Restaurant operations, M7 Delivery management, M8 Ratings, M9 Administration.

## Design patterns

* **State** - `services/order_state.py`: each order state lists the actions it allows.
* **Strategy** - `services/payment_service.py`: `OnlinePayment` and `CashPayment` share one interface.
* **Observer** - `services/events.py`: order events notify the restaurant once and write the audit log.

## Tests

```bash
python tests/run_tests.py     # runs all cases and writes docs/test_results.csv
python docs/e2e_demo.py       # drives the real pages in a browser, writes the video and screenshots (needs playwright)
```



## Assumptions to confirm (SRS open items)

* TBD-01 payment provider: a simulated provider is used (`services/payment_provider.py`). Card data never reaches the app.
* TBD-02 maximum quantity: 20 per item (`config.py`).
* Currency label: `EGP` (`config.py`).


## Team

| Member | Role / Responsibility |
|---|---|
| Hanin Hany | Phase 2 lead: design, implementation and testing |
| Jana Ahmed | SRS update, system architecture |
| Nasser Amin | Class diagram (MVC), repository |
| Kenzy Ibrahim | Front end (HTML, Bootstrap), module implementation |
| Youssef Amr | Test cases table |
| Omar Hany | Test execution video |
| Nour Haitham | Communication diagrams, discussion |
| Obay Ehab | Design patterns, module testing |
| Mariam Essam | Module implementation |
| Mohamed Metwaly | Professional Project Poster|
