# Changelog

All notable changes to AdminLM are documented here. The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- **Streamlit Home page heading** — Removed the literal `Customer` token from the page title. Heading now reads `AdminLM v1.0 — <customer_name>` instead of the awkward pre-rebrand `AdminLM v1.0 — Customer <customer_name>`. 1-line edit to `streamlit-ui-stack/streamlit-app/Home.py` line 43; dynamic `settings.customer_name` interpolation preserved. Pick up with the next `adminlm-upgrade` run (or `git pull` + `docker compose restart streamlit-ui`). (BACKLOG #89 / GitHub #62, fix commit `1d07648`, merge `d705c3d` on main.)

## [v1.0.0] - 2025-XX-XX (AdminLM rebrand milestone)

### Changed
- **AdminLM rebrand** (BACKLOG #78) — Renamed from AIAMSBS; repo path, container names, mount paths, profile paths, and docs-vault paths all migrated to the `adminlm` / `AdminLM` naming. See BACKLOG #78 for the full sweep list.

[Older AIAMSBS history retained in `BACKLOG.md` cross-references; pre-rebrand changelog not migrated forward.]
