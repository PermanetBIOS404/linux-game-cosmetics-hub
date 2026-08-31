from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from cosmetic_hub.config import load_hub_config
from cosmetic_hub.config_store import (
    ConfigValidationError,
    add_entry,
    can_remove_asset_dir,
    default_asset_dir,
    edit_entry,
    make_jar_launch_target,
    remove_entry,
    render_hub_config,
    slugify_id,
    unique_id,
    write_hub_config_atomic,
)
from cosmetic_hub.model import GameEntry, HubConfig, LaunchTarget, VisualSpec


class ConfigStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.config_path = self.base / "games.toml"
        self.cfg = HubConfig(
            title="Multipurpose Gaming Hub",
            config_path=self.config_path,
            base_dir=self.base,
            assets_root=Path("assets"),
            games=[
                self._entry(
                    "steam_demo",
                    "Steam Demo",
                    LaunchTarget(kind="steam", steam_appid=480),
                ),
                self._entry(
                    "local_tool",
                    "Local Tool",
                    LaunchTarget(
                        kind="exec",
                        exec="/opt/Tool with spaces/run",
                        args=["--profile", 'A "quoted" value', "back\\slash"],
                        working_dir=Path("/opt/Tool with spaces"),
                        env={"PROFILE_NAME": "Value with spaces", "ODD.KEY": "quoted"},
                    ),
                    category="Tools",
                    tags=["utility", "local"],
                    favorite=True,
                ),
                self._entry(
                    "desktop_app",
                    "Desktop App",
                    LaunchTarget(kind="desktop", desktop_id="org.example.App"),
                ),
            ],
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _entry(
        self,
        entry_id: str,
        name: str,
        launch: LaunchTarget,
        *,
        category: str | None = None,
        tags: list[str] | None = None,
        favorite: bool = False,
    ) -> GameEntry:
        return GameEntry(
            id=entry_id,
            name=name,
            launch=launch,
            visual=VisualSpec(
                style="phone_icon",
                accent="#4DB6AC",
                subtitle="Test",
                asset_dir=self.base / "assets" / "games" / entry_id,
            ),
            favorite=favorite,
            tags=tags,
            category=category,
            description=f"Description for {name}",
        )

    def test_slug_creation_and_unique_suffixes(self) -> None:
        self.assertEqual(slugify_id("  Java / JAR Server!  "), "java_jar_server")
        self.assertEqual(slugify_id("Pokémon Café"), "pokemon_cafe")
        self.assertEqual(slugify_id("🎮"), "item")
        self.assertEqual(unique_id("My Game", {"my_game", "my_game_2"}), "my_game_3")

    def test_duplicate_id_is_rejected_when_adding(self) -> None:
        duplicate = self._entry(
            "steam_demo",
            "Different Name",
            LaunchTarget(kind="steam", steam_appid=123),
        )
        with self.assertRaisesRegex(ConfigValidationError, "already exists"):
            add_entry(self.cfg, duplicate)

    def test_loader_rejects_duplicate_ids(self) -> None:
        self.config_path.write_text(
            """
[hub]
title = "Duplicates"
[paths]
assets_root = "assets"
[[game]]
id = "same"
name = "One"
launch_kind = "steam"
steam_appid = 1
[[game]]
id = "same"
name = "Two"
launch_kind = "steam"
steam_appid = 2
""".strip()
            + "\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "Duplicate game id"):
            load_hub_config(self.config_path)

    def test_serialization_round_trip_preserves_launch_details(self) -> None:
        text = render_hub_config(self.cfg)
        self.config_path.write_text(text, encoding="utf-8")
        loaded = load_hub_config(self.config_path)

        self.assertEqual([game.id for game in loaded.games], [game.id for game in self.cfg.games])
        tool = loaded.games[1]
        self.assertEqual(tool.launch.args, ["--profile", 'A "quoted" value', "back\\slash"])
        self.assertEqual(tool.launch.working_dir, Path("/opt/Tool with spaces"))
        self.assertEqual(
            tool.launch.env,
            {"PROFILE_NAME": "Value with spaces", "ODD.KEY": "quoted"},
        )
        self.assertEqual(tool.tags, ["utility", "local"])
        self.assertTrue(tool.favorite)

    def test_add_edit_remove_preserve_unrelated_entries_and_order(self) -> None:
        added = self._entry(
            "new_server",
            "New Server",
            LaunchTarget(kind="exec", exec="java", args=["-jar", "/srv/server.jar"]),
            category="Server",
        )
        after_add = add_entry(self.cfg, added)
        edited = replace(added, name="Renamed Server", category="Gaming Servers")
        after_edit = edit_entry(after_add, "new_server", edited)
        after_remove, removed = remove_entry(after_edit, "new_server")

        original_ids = [entry.id for entry in self.cfg.games]
        self.assertEqual([entry.id for entry in after_add.games[:-1]], original_ids)
        self.assertEqual(after_edit.games[-1].name, "Renamed Server")
        self.assertEqual(removed.name, "Renamed Server")
        self.assertEqual([entry.id for entry in after_remove.games], original_ids)
        self.assertEqual(after_remove.games, self.cfg.games)

    def test_edit_rejects_duplicate_new_id(self) -> None:
        replacement = replace(self.cfg.games[0], id="local_tool")
        with self.assertRaisesRegex(ConfigValidationError, "already exists"):
            edit_entry(self.cfg, "steam_demo", replacement)

    def test_jar_mode_serializes_as_backward_compatible_exec(self) -> None:
        launch = make_jar_launch_target(
            "/usr/bin/java",
            Path("/srv/game server/server.jar"),
            ["nogui", "--port", "25565"],
            Path("/srv/game server"),
        )
        entry = self._entry("jar_server", "JAR Server", launch, category="Server")
        updated = add_entry(self.cfg, entry)
        write_hub_config_atomic(updated, create_backup=False)
        loaded = load_hub_config(self.config_path)
        saved = loaded.games[-1]

        self.assertEqual(saved.launch.kind, "exec")
        self.assertEqual(saved.launch.exec, "/usr/bin/java")
        self.assertEqual(
            saved.launch.args,
            ["-jar", "/srv/game server/server.jar", "nogui", "--port", "25565"],
        )
        self.assertEqual(saved.launch.working_dir, Path("/srv/game server"))

    def test_atomic_write_creates_valid_backup(self) -> None:
        write_hub_config_atomic(self.cfg, create_backup=False)
        original = self.config_path.read_text(encoding="utf-8")
        changed = replace(self.cfg, title="Changed Title")
        backup = write_hub_config_atomic(changed, create_backup=True)

        self.assertIsNotNone(backup)
        assert backup is not None
        self.assertEqual(backup.read_text(encoding="utf-8"), original)
        self.assertEqual(load_hub_config(self.config_path).title, "Changed Title")
        self.assertEqual(list(self.base.glob(f".{self.config_path.name}.*.tmp")), [])

    def test_default_asset_directory_uses_config_assets_root(self) -> None:
        self.assertEqual(
            default_asset_dir(self.cfg, "new_item"),
            self.base / "assets" / "games" / "new_item",
        )

    def test_asset_removal_rejects_external_and_shared_directories(self) -> None:
        external = replace(
            self.cfg.games[0],
            visual=replace(self.cfg.games[0].visual, asset_dir=Path("/opt/external-assets")),
        )
        safe, reason = can_remove_asset_dir(self.cfg, external)
        self.assertFalse(safe)
        self.assertIn("outside", reason)

        shared = replace(
            self.cfg.games[0],
            visual=replace(
                self.cfg.games[0].visual,
                asset_dir=self.cfg.games[1].visual.asset_dir,
            ),
        )
        shared_cfg = replace(self.cfg, games=[shared, *self.cfg.games[1:]])
        safe, reason = can_remove_asset_dir(shared_cfg, shared)
        self.assertFalse(safe)
        self.assertIn("shared", reason)


if __name__ == "__main__":
    unittest.main()
