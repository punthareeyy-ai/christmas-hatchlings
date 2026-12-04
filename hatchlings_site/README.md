# Christmas Hatchlings 2.0

## Try the game
Open the standalone HTML in a regular browser. Select **Try the full game now** to test all December days, or **Begin your journey** for actual date-locked play. The standalone file saves locally by email on the same browser; it does not authenticate email or synchronize across devices. Use a test email when evaluating. Preview data is separate and never published.

## Run the account and village server
Requires Python 3.10+ and no external packages. Open a terminal in this folder and run:

    python3 server.py

Open http://localhost:8000. Create an account with an email and a password of at least 8 characters. Sign in from a different browser to retrieve progress. The server uses SQLite with PBKDF2-SHA256 salted password hashes and expiring random session tokens; email stays private. Save is automatic after each answer and feeding. This is a development server, not a production-grade authentication service. It does not verify email or send password-reset emails. Local preview progress is separate from hosted progress. Server data is stored in `hatchlings.sqlite3` (or `HATCHLINGS_DB` environment path), which should be backed up and not publicly exposed.

## Public release
Deploy behind an HTTPS-capable production reverse proxy with persistent storage; configure `HOST`, `PORT` and `HATCHLINGS_DB` as needed. Add verified email, password recovery, robust rate limits, secure session cookies, privacy notice and deletion workflows before a broad public launch. The shared village uses opt-in pet sharing and server-side calendar/result validation. Do not expose the SQLite file. The server uses Thailand time and December 2026. After 25 December, all past doors remain available. Use preview for early full game testing.

## Contents
- Approved Christmas cover and elf scene, 49 cropped animal profile designs.
- 24 daily stories and 72 four-choice questions, including the revised six chaotic days.
- All stats hidden; one elemental answer per day (position varies), 2 personality answers. Bear replaces cow with the nurturing/guardian trait.
- Date-locked calendar, animated egg, feeding, hatch, profile and village.
- Each profile uses the primary element artwork; secondary element remains a text tag.
- Intro is an animated still; Town Square uses moving profile-card badges against the Christmas village background rather than individual walk-cycle sprites. Nursery and food icons are CSS/SVG prototypes.
- This version starts a fresh journey; older quiz answers are not migrated because the scoring changed.

## Files
`index.html`, `style.css`, `assets.js`, `quizzes.js`, `game.js`: browser application. `quizzes.json` and `quiz_bank.txt`: editable source content and mappings. `server.py`: local backend. If editing quiz data, keep `quizzes.js` and `quizzes.json` synchronized. Do not put secrets in client-side code.
