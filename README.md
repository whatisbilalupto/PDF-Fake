# PDF-Fake — Indian PhD Thesis Forensic Index (Starter)

A transparent, open-source starter kit for indexing Indian PhD thesis metadata from **Shodhganga** and running **deterministic forensic checks** on PDFs, published via **GitHub Pages + GitHub Actions**.

## Legal & Design Principle
- **Never auto-publish raw AI flags:** On GitHub Free, Pages requires a public repo. Any raw scan committed to Git stays permanently in commit history.
- **Two-stage workflow:**
  1. `analyze_batch.yml` downloads/scans a PDF temporarily, discards the raw PDF, and uploads the **unverified** report as an expiring workflow artifact (or writes to local `staging/`, which is gitignored).
  2. Only **human-verified** findings with neutral, reproducible wording are promoted into `data/verified/*.json`.
- **Metadata only:** Store only metadata and audit results, linking back to the official Shodhganga handle URL instead of re-hosting full PDFs.

## Quick Start (Local)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run an audit on a local PDF (writes to gitignored staging/)
python scripts/run_audit.py --pdf path\to\thesis.pdf --title "Sample Title" --university "Sample University" --year 2025 --handle "<OFFICIAL_HANDLE_URL>"

# Rebuild the static site index from data/verified/*.json
python scripts/build_index.py
```

Preview locally:
```powershell
python -m http.server 8000 --directory site
```

## GitHub Pages Setup
1. Push this repo to GitHub.
2. Go to **Settings -> Pages -> Build and deployment -> Source** and select **GitHub Actions**.
3. Every push to `main` touching `data/verified/**` or `site/**` runs `.github/workflows/deploy_pages.yml` and publishes `site/`.
4. Use **Actions -> Analyze Single Thesis PDF -> Run workflow** to audit a PDF URL and download the unverified JSON artifact for manual review.
