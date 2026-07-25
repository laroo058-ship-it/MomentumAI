"""A possible future single-class orchestrator for the scanner.

Today, "the scanner" is composed rather than a class: `app.scanner.pipeline`'s
`build_scan_stages()` returns a plain list of `Stage` objects that plug into
`app.core.pipeline.Pipeline`. This file reserves space for a `ScannerEngine`
wrapper, if one turns out to be wanted. Not yet implemented.
"""
