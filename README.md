# X Cars Mart | Development-ready full-stack marketplace

Premium responsive car marketplace prototype with SQLite database, FastAPI backend, and vanilla HTML/CSS/JavaScript frontend.

## Run locally

1. Install Python 3.11+.
2. In this folder run `python -m pip install -r requirements.txt`.
3. Set an administrator account using `python app.py create-admin`, and choose your own **strong** password (none is included in the source).
4. Run `python app.py`.
5. Open `http://127.0.0.1:8000` in a browser. The web app and API must run through the server, not by double-clicking the HTML file.
6. Register a normal buyer/seller to try the car submission and moderation workflow. Use the administrator account to sign in to the admin dashboard, approve a pending listing, and see it in public search.

## Features
- Mobile-first navy / silver design, supplied X Cars Mart brand image, published company phone and Gmail.
- Full registration and login, salted scrypt password hashes, secure server-side session IDs, CSRF checks, admin role enforcement.
- Vehicle submissions with 1-5 JPG/PNG/WebP photos; restricted access before approval.
- Admin review: approve, reject, or delete listings; view users and private enquiries.
- Server-side filtering and sorting, vehicle detail pages, private logged-in buyer enquiries, seller inbox.
- Clearly marked demonstration cars only. These are *not* real offers and cannot receive enquiries.
- Public API does not expose seller emails or phone numbers. Seller name alone is shown on approved vehicles; enquiries are sent inside the app.
- Company WhatsApp button connects to `+91 90594 54250`, **not** to a private seller phone number.
- No commission, no payment or paid listing flow, no sensitive document upload workflow.

## IMPORTANT: before deploying publicly

This is a locally runnable application, **not a production security certification**. Before launching to untrusted public traffic, use a professionally configured HTTPS host/reverse proxy, set `XCM_HTTPS=1` to enable secure cookies, implement authentication rate limits and abuse/bot protection, add email/phone ownership verification, password reset, support/privacy/terms/consent and data deletion procedures, audit logs, backup/restore, monitoring, image scanning, stronger operational controls and security review. Ensure database & upload directories are on persistent storage and kept **outside the web server static root**. Use server-managed secrets and enforce appropriate file/system access controls. For higher-scale production, migrate from SQLite to a managed database and use a private object store for uploads.

Uploads and SQLite files are local in `uploads/` and `data/`. These directories are excluded from the distribution ZIP: the app creates the SQLite DB at first startup. For storage location overrides, set `XCM_DATA_DIR` and `XCM_UPLOAD_DIR`.

The **four illustrative car entries and their visual assets are synthetic**. They are deliberately labelled `DEMO · NOT FOR SALE`, and no genuine vehicle availability or inspection has been claimed. Remove the demo entries once real approved listings are available.

Phone number and Gmail supplied by X Cars Mart: +91 90594 54250 and varunreddy7093@gmail.com. Confirm these contacts before publicly launching. Business city/address has not been supplied and has not been invented.

**Visual source attribution:** Visual in this file was generated with Microsoft Copilot. The automotive images are crops of a generated visual design; the X Cars Mart logo is from the user-supplied image.

## Visual source
The premium hero visual in this project was generated with Microsoft Copilot. Visual in this file was generated with Microsoft Copilot.
