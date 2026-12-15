# SyncGuard – commented source guide

This folder is a commented copy of the supplied SyncGuard project. The application logic and page content are intended to remain the same; comments explain where to customize the code.

## Main files
- `app.py` – Flask backend: routes, login/registration, SQLite operations, document access roles, templates, activity, sessions, presence and chat.
- `syncguard.db` – SQLite database used by the app. Keep a backup before changing database-related code.
- `requirements.txt` – Python packages needed to run the project.
- `static/style.css` – colors, layout, buttons, cards, editor styling and responsive design.
- `templates/` – HTML/Jinja pages listed below.

## Template pages
- `base.html` – shared page shell, navigation and flash messages.
- `home.html` – dashboard and recent documents.
- `register.html` / `login.html` – account creation and sign-in forms.
- `documents.html` – list of documents available to the user.
- `create_document.html` – document title and template selection.
- `document.html` – document editor, collaboration toolbar, sharing, active users and chat.
- `activity.html` – document activity history.
- `sessions.html` – session history.
- `search_session.html` – lookup of the user's own session ID.
- `error.html` – error display.

## Safe editing workflow
1. Make a backup of your working project folder and `syncguard.db`.
2. Change one file at a time.
3. Keep form `name` values and Flask `url_for(...)` endpoint names aligned with `app.py`.
4. When changing database columns or SQL, update the related database initialization/migration logic carefully.
5. Run `python app.py` and test the changed page before moving to another file.

Comments beginning with `PAGE`, `FUNCTION GUIDE`, or `TOOLBAR` explain the intended area to customize. Comments do not change the application's behaviour.
