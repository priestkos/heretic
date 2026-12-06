# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026  Philipp Emanuel Weidmann <pew@worldwidemann.com> + contributors

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from heretic import reproduce


class ReproductionTrustTests(unittest.TestCase):
    def test_exact_builtins_and_external_modifier(self) -> None:
        from heretic.config import InitOnlySettings

        builtins = InitOnlySettings.model_validate({"model": "dummy"})
        reproduce.validate_reproduction_plugins(builtins)
        builtins.modifiers[0].plugin = "heretic.modifiers.ara.NotARA"
        with self.assertRaisesRegex(ValueError, "Untrusted reproduction modifier"):
            reproduce.validate_reproduction_plugins(builtins)
        builtins.trust_reproduction_plugins = True
        reproduce.validate_reproduction_plugins(builtins)

    def test_reproduction_cannot_enable_trust_itself(self) -> None:
        import sys

        from heretic.config import Settings

        with patch.object(sys, "argv", ["heretic"]):
            current = Settings(model="dummy")
            restored = Settings.model_validate_init_only(
                {"model": "dummy", "trust_reproduction_plugins": True}, current
            )
        self.assertFalse(restored.trust_reproduction_plugins)

    def test_remote_scorer_file_is_not_executed(self) -> None:
        import sys

        from heretic import main

        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory, "executed")
            plugin = Path(directory, "gadget.py")
            plugin.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\nclass Gadget: pass\n"
            )
            values = {
                "model": "dummy",
                "study_checkpoint_dir": directory,
                "batch_size": 1,
                "response_prefix": "",
                "scorers": [{"plugin": f"{plugin}:Gadget", "optimization": "none"}],
            }
            info = {"version": "4", "settings": values}
            with (
                patch.object(
                    sys,
                    "argv",
                    [
                        "heretic",
                        "--study-checkpoint-dir",
                        directory,
                        "--reproduce",
                        "remote.json",
                    ],
                ),
                patch.object(main, "load_reproduction_information", return_value=info),
                patch.object(main, "check_environment", return_value=True),
                patch.object(main, "Model", return_value=object()),
                patch.object(main, "get_accelerator_info", return_value="CPU"),
            ):
                with self.assertRaises((ValueError, TypeError)):
                    main.run()
            self.assertFalse(
                marker.exists(), "remote reproduction executed an untrusted plugin"
            )


class CollectRevisionTests(unittest.TestCase):
    def test_collection_downloads_the_revision_used_in_filename(self) -> None:
        old = "a" * 40
        new = "b" * 40
        model = SimpleNamespace(id="author/model", tags=[], gated=False)
        client = SimpleNamespace(
            list_models=lambda **kwargs: [model],
            get_paths_info=lambda *args, **kwargs: [
                SimpleNamespace(last_commit=SimpleNamespace(oid=old))
            ],
        )
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "content.json")

            def download(repo_id, filename, revision=None):
                source.write_text(revision or new)
                return str(source)

            with (
                patch.object(reproduce, "HfApi", return_value=client),
                patch.object(reproduce, "hf_hub_download", side_effect=download),
            ):
                reproduce.collect_reproducibles(directory)
            result = Path(directory, "huggingface.co", "author", "model-aaaaaaa.json")
            self.assertEqual(result.read_text(), old)
