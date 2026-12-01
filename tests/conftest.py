import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dbuji  # noqa: E402


def pytest_sessionfinish(session, exitstatus):
    dbuji.hapus_semua()          # buang semua database uji sementara
