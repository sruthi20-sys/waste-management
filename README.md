# Waste2Worth — Waste-to-Resource Marketplace

A runnable hackathon MVP built with HTML, CSS, JavaScript, Python Flask and SQLite.

## Features
- Supplier, buyer and combined account registration/login
- Password hashing
- Create and browse material listings
- Search listings by keyword, location or category
- Buyer material requests with quantity validation
- Supplier accept/reject workflow
- Buyer or supplier can mark accepted exchanges completed
- Dashboard for listings and requests
- Impact dashboard based on completed exchange quantities
- Responsive layout for desktop and mobile
- Demo accounts and sample listings created automatically

## Run on Windows

1. Install Python 3.10 or newer.
2. Extract the ZIP file.
3. Open the `Waste2Worth` folder in VS Code.
4. Open Terminal in VS Code and run:

```bash
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
py app.py
```

5. Open this address in your browser:

`http://127.0.0.1:5000`

## Demo login
- Supplier: `supplier@Waste2Worth.demo`
- Buyer: `buyer@Waste2Worth.demo`
- Password for both: `demo123`

You can also register your own accounts.

## Important notes
- The SQLite database file `Waste2Worth.db` is created automatically on first run.
- To reset the demo data, stop the app and delete `Waste2Worth.db`, then run `py app.py` again.
- This is a local hackathon MVP, not a production deployment. Before public deployment, set a strong `SECRET_KEY`, add CSRF protection, HTTPS, email verification, stronger validation, rate limiting and appropriate privacy/security controls.
- The impact dashboard deliberately reports completed quantities as entered by users. It does not claim verified landfill diversion or avoided emissions. Units are not combined because kg, litres, pieces and metres are not directly comparable.
- Matching is currently performed through category, keyword and location filters. A future enhancement can add a ranked compatibility score based on category, quality, quantity and distance.
