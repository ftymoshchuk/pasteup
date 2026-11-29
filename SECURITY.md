# Security

## Pasteup is a local tool

Pasteup reads and writes files at whatever paths it is given — that is its job.
It has no accounts and no authentication, so run it only on your own machine,
bound to `127.0.0.1` (the default):

```bash
pasteup                  # fine: only this machine can reach it
pasteup --host 0.0.0.0   # don't: anyone on your network can read and write your files
```

Three guards back that up:

- **Host check.** Requests are only answered when addressed to `localhost` or
  `127.0.0.1`. That stops a web page that points its own domain at your machine
  (DNS rebinding) from driving the app through your browser. If you deliberately
  serve the app under another name, list it in `PASTEUP_ALLOWED_HOSTS`
  (comma-separated).
- **Bounded requests.** Output files stay inside the output folder you chose, and
  page size and video length are capped, so a single request cannot overwrite
  files elsewhere or exhaust memory.
- **Desktop actions for this computer only.** **Browse…** opens a folder
  window, and **Open in Finder** (or File Explorer) a file manager, on the
  computer Pasteup runs on. So both answer only a browser on that computer
  (`127.0.0.1` or `::1`), and only JSON requests, which a page on another site
  can't send without your browser asking first. Only folders are ever opened,
  never files, which would start the program they belong to. On macOS, where
  an app is a folder too, a folder with a suffix such as `Calculator.app` is
  shown in Finder, not opened.

## Reporting a vulnerability

Please report privately rather than in a public issue: use **Report a
vulnerability** on the repository's Security tab (GitHub private vulnerability
reporting). Include what an attacker needs, what they get, and a minimal
reproduction.
