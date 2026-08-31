from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from cosmetic_hub.importers.desktop_import import _application_desktop_dirs


class DesktopDiscoveryTests(unittest.TestCase):
    def test_application_dirs_follow_xdg_environment(self) -> None:
        environment = {
            "XDG_DATA_HOME": "/tmp/test-user-data",
            "XDG_DATA_DIRS": "/opt/share:/srv/desktop-data:/opt/share",
        }
        with patch.dict(os.environ, environment, clear=False):
            self.assertEqual(
                _application_desktop_dirs(),
                [
                    Path("/tmp/test-user-data/applications"),
                    Path("/opt/share/applications"),
                    Path("/srv/desktop-data/applications"),
                ],
            )


if __name__ == "__main__":
    unittest.main()
