"""GTI AI V2.0 — Vietnam-first trade intelligence platform.

The package is additive: the existing v1 demo (`app.py`, `analytics.py`, `web/`)
keeps running unchanged. New capabilities live under the `gti` namespace and are
exposed through the versioned `/v1` API.

Layout:
    gti/config.py        country configuration centre (JSON, validated)
    gti/db.py            connection helper + migration runner
    gti/geo.py           entity name normalisation and match scoring
    gti/repo.py          read model behind /v1
    gti/api.py           FastAPI router mounted at /v1
    gti/datasets/        synthetic dataset builders (VN demo)
    gti/migrations/      ordered python migrations (up/down)
"""

__version__ = "2.0.0-phase1"
