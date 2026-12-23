# HireLocal AI

**AI-powered recruitment operations and HR assistant for real estate sales and marketing.**

**For clients:** [Host it on one small server](docs/HOSTING.md) · [Take a client from first call to daily use](docs/CLIENT_ONBOARDING.md) · [Client demo in 30 minutes](docs/DEMO_SCRIPT.md) · [Launch checklist](docs/LAUNCH_CHECKLIST.md) · [Redundant setup for larger clients](docs/PRODUCTION_PLAN.md)

The rest of this page is about the demo on your own computer.

Open [HR operations](http://127.0.0.1:8000/) and sign in. Start with [Integrations](http://127.0.0.1:8000/hr/integrations/) or [HR copilot](http://127.0.0.1:8000/hr/copilot/). [Careers](http://127.0.0.1:8000/careers/) is optional. Existing applicants use private invitations without another registration.

[Import instructions](docs/CANDIDATE_IMPORT_GUIDE.md) · [Integration tests](docs/INTEGRATION_TEST_REPORT.md) · [Voice and telecom feasibility](docs/VOICE_AND_COMMUNICATIONS.md)

CSV and XLSX are operational. Board connections and automatic outreach are off. Local English intent matching powers the copilot. Model-driven speech is unavailable until separately installed, reviewed and validated.

Windows local evaluation build for synthetic recruitment only. Run **demo.cmd** from this directory. Use separate browser profiles for HR and invitation recipients. Username **demo**, random password in .private/demo.txt. Do not share that file. Stop the server with Ctrl+C. If the current demo is running, use it directly.

On a fresh Windows checkout install Python 3.13 with the py launcher and pip first. The script creates a virtual environment, installs requirements, migrates and seeds an empty database once. The prepared workspace already contains a local interpreter and dependencies. Rebuild the environment after moving the directory. Edge is required only for the browser test. No API key or model is needed.

From PowerShell

    .\.venv\Scripts\python.exe manage.py test
    .\.venv\Scripts\python.exe manage.py test tests.browser
    .\.venv\Scripts\python.exe manage.py retention

[HR guide](docs/USER_GUIDE_HR.md) · [Candidate guide](docs/USER_GUIDE_CANDIDATE.md) · [Results](docs/FINAL_REPORT.md) · [Launch gates](docs/KNOWN_LIMITATIONS.md)

In this local demo the website and QR destinations are loopback only. Use a mobile viewport on this computer. Do not publish local links or load actual applicant exports.