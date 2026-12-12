"""The test suite is a package so one place can set what every module (and every CLI subprocess it starts) runs under."""
import os

# H29a (spec §12.12, doctor B13): a file Sentinel wrote under 1_sources/ is a WARN for a user and a FAIL in the tests.
os.environ.setdefault("SENTINEL_STRICT_LAYOUT", "1")
