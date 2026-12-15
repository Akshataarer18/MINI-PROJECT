SYNCGUARD - UPDATED COLLABORATION TOOLBARS

1. Extract this ZIP into a folder.
2. Open Command Prompt / terminal in that folder.
3. Create and activate a virtual environment (recommended):
   python -m venv venv
   Windows: venv\Scripts\activate
   macOS/Linux: source venv/bin/activate
4. Install packages:
   pip install -r requirements.txt
5. Run:
   python app.py
6. Open http://127.0.0.1:5000

WHAT'S INCLUDED IN THIS UPDATE
- Temporary flash notifications: messages fade after about 3.8 seconds.
- Easy-to-remember sequential session IDs: new sessions start at 101, then 102, 103, etc.
- The current session ID is shown in the navigation bar and the Sessions page.
- A first collaboration toolbar with Share, active member profile initials, and Chat.
- Active member presence refreshes every 15 seconds; users are treated as offline after 45 seconds without a heartbeat.
- A second, separate Quill formatting toolbar for document editing.
- Member-only document chat, refreshed every 2.5 seconds.
- Created by / Last edited by metadata.
- Existing login, registration, document sharing, roles, activity and session pages are retained.

CUSTOMIZING VISIBLE TEXT AND DESIGN
- Edit labels, button text, headings and helper messages directly in templates/*.html.
- The document editor has comments marking TOOLBAR 1 and TOOLBAR 2 in templates/document.html.
- Edit colors, spacing, toolbar appearance, avatars and chat panel styles in static/style.css.
- Change the temporary notification delay in the small script near the bottom of templates/base.html.
- Change presence refresh timing and stale-user timing in app.py / templates/document.html if needed.

IMPORTANT
- This update keeps Flask + SQLite. Existing syncguard.db is included to preserve your current project data.
- Back up syncguard.db before replacing your working project.
- The app adds the required presence and chat tables automatically and safely adds the last-editor columns to an older database.
- Existing random session IDs remain as they are. Newly created sessions use numeric IDs beginning at 101.
- The rich text editor uses Quill 2 from a CDN, so internet access is needed for the editor toolbar.
- The Flask server is still a development server. Do not expose it directly to the public internet for production use.


DOCUMENT TEMPLATES
------------------
The Create a document page now offers six editable starting layouts:
- Blank document
- Meeting minutes
- Project report
- Research paper
- Project proposal
- Weekly status report

Choose a layout and enter a document title before creating it. The starter headings,
paragraphs, lists and tables are loaded into the existing Quill editor. Users with
Owner or Editor permission can change, add, reorder or delete any of that content.
The selected template key is stored with the document.

To change template wording or sections, edit DOCUMENT_TEMPLATES in app.py. To change
the template chooser cards and their labels, edit templates/create_document.html.
To change the card appearance, edit the Document template chooser section in
static/style.css.
