# Lab Asset API

A local JSON service for tracking fictional college lab devices. It is a Python standard-library demo: SQLite stores rows between runs, and an HTTP API lets clients manage them. No packages or accounts are required.

## Demo in Windows PowerShell

Extract the ZIP and open PowerShell in this folder. Use Python 3.10 or newer.

```powershell
py -3 app.py
```

Open a second PowerShell window:

```powershell
$base = 'http://127.0.0.1:8000/assets'
$device = @{tag='LAB-01'; name='Desktop'; location='Network Lab'; status='available'}
Invoke-RestMethod -Method Post -Uri $base -ContentType 'application/json' -Body ($device | ConvertTo-Json)
Invoke-RestMethod -Uri "${base}?status=available"
$device.status = 'repair'
Invoke-RestMethod -Method Put -Uri "$base/LAB-01" -ContentType 'application/json' -Body ($device | ConvertTo-Json)
Invoke-RestMethod -Uri "$base/LAB-01"
Invoke-RestMethod -Method Delete -Uri "$base/LAB-01"
```

If `py` is unavailable, use `python`. Stop the server with Ctrl+C. On a fresh run, creation returns **201**; a duplicate returns **409**. Deleting returns **204** with no body. Try changing the status to `unknown` to see a safe validity check return **400**. Use fake data only. Run `py -3 -m unittest -v` to exercise the API against a temporary database.

## Explain it in an interview

- **What happens on POST?** The handler reads a short JSON body, checks the fields, inserts the row using bound SQLite parameters, commits, and responds with JSON.
- **What keeps tags unique?** The asset tag is the primary key. The database enforces uniqueness, not just the interface.
- **PUT or PATCH?** The demo uses PUT to replace the full asset record. It keeps the tag unchanged so URLs are stable.
- **Can it go into production?** Not as written. It listens only on loopback. It has no login, access controls or production server setup. It is a local demo, not a service to expose publicly.
- **Make it yours:** Add a fourth status such as `retired`, update the tests, and explain what you changed and verified. Describe it as an AI-assisted project until you can show your own changes.
