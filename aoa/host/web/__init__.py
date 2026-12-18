"""The host's read-only web dashboard: who is playing, the leaderboard and how to join.

    snapshot.py   what the page shows, from the status file and leaderboard.json
                  (the JSON served at /api/status.json; its shape is documented there)
    page.py       the HTML page, every value escaped
    serve.py      a small GET-only HTTP server on fixed routes, in a daemon thread
    dashboard.css, dashboard.js
                  the page's style and its refresh script (the page works without it)

The feature that starts it is aoa/host/features/dashboard.py.
"""
