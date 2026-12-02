# Header and language switcher fix

Updated files:
- `frontend/src/ui.jsx`: split the header brand (`Дастархон`) from the page/role heading (`Администратор`, cashier, waiter, kitchen, or table/order title) into separate semantic elements.
- `static/app.css`: added responsive spacing and typography for the separated header, plus accessible high-contrast language buttons on both dark green headers and the light login header.

The language switch still uses the existing `pick()` handler and the same `tg` / `ru` values. No cashier, admin, API, or language-state logic was changed.

Run `./start.sh` to rebuild `static/app.js` from the updated React source before starting the application.
