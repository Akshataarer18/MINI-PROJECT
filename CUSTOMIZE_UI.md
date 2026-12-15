# Customize SyncGuard text and design

You can change the wording without changing the Python backend.

## Text / labels

Open `templates/document.html` and edit the visible labels inside the marked sections:
- `TOOLBAR 1: Collaboration controls`
- `TOOLBAR 2: Document formatting`
- `Chat drawer`

Examples: change `Share` to `Invite`, `Chat` to `Team chat`, or `In this document` to `Working now`.

Other pages are in `templates/` (for example `register.html`, `login.html`, and `home.html`). Edit their headings and button text directly.

## Colors / layout

Open `static/style.css`. The main theme colors are at the top under `:root`. The collaboration toolbar, avatars, and chat styles are in the section named `Collaboration workspace` near the bottom.

## Notification duration

Open `templates/base.html`. Near the bottom, change `3800` to the number of milliseconds you want the notification to remain visible.

## Session ID starting number

New numeric session IDs start at `101`. The counter is stored in the SQLite `session_sequence` table. Existing session IDs are not rewritten.

## Document templates

Open `app.py` and find `DOCUMENT_TEMPLATES`. Each template has:
- `name`: the title shown in the template chooser
- `description`: the short explanation shown on the card
- `category`: the category badge
- `content`: the starter HTML loaded into the editor
- `sections`: the section names shown in the chooser card

To add or remove wording, edit the template's `content`. To add a new template, add another entry with a unique key, for example `"minutes_v2"`, and fill in all five fields. Use basic HTML tags such as `<h1>`, `<h2>`, `<p>`, `<ul>`, `<ol>`, `<li>` and `<table>`.

Open `templates/create_document.html` to change the chooser page labels. The visual template cards are styled in `static/style.css` under `Document template chooser`. After a document is created, its content is editable in the existing Quill editor; users with Owner or Editor access can add, change, move or delete sections and text.
