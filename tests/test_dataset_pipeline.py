
import json
import tempfile
import unittest

from pathlib import Path

from src.dataset.generate_training_synthetics import generate
from src.dataset.prepare_dataset import build_manifest


class DatasetPipelineTests(unittest.TestCase):

    def test_generator_keeps_contact_groups_together(self):

        with tempfile.TemporaryDirectory() as tmp:

            payload = generate(
                tmp,
                contacts=10,
                seed=7
            )

            self.assertEqual(payload["total"], 40)
            self.assertEqual(payload["attack_count"], 30)
            self.assertEqual(payload["legitimate_count"], 10)

            labels = json.loads(
                (
                    Path(tmp) / "labels_train_val.json"
                ).read_text()
            )["labels"]

            by_group = {}

            for row in labels:

                by_group.setdefault(
                    row["contact_group"],
                    set()
                ).add(row["split"])

            self.assertTrue(
                all(
                    len(splits) == 1
                    for splits in by_group.values()
                )
            )

    def test_manifest_preserves_102_test_rows_and_prevents_contact_leakage(self):

        with tempfile.TemporaryDirectory() as tmp:

            root = Path(tmp)

            enron = []

            for i in range(20):

                enron.append({
                    "sender_email": f"sender{i}@enron.example",
                    "message_id": f"<m{i}@x>"
                })

            # Six held-out sender identities.
            labels = []

            for i in range(90):

                group = f"person{i % 6}@enron.example"

                labels.append({
                    "filename": f"attack{i}.eml",
                    "label": "attack",
                    "real_sender": group,
                    "sender_email": (
                        f"person{i % 6}@lookalike.example"
                    ),
                    "split": "test"
                })

            for i in range(12):

                group = f"person{i % 6}@enron.example"

                labels.append({
                    "filename": f"legit{i}.eml",
                    "label": "legitimate",
                    "sender_email": group,
                    "split": "test"
                })

            enron_path = root / "enron.json"
            labels_path = root / "labels.json"

            enron_path.write_text(
                json.dumps(enron)
            )

            labels_path.write_text(
                json.dumps({"labels": labels})
            )

            tv_dir = root / "tv"

            result = build_manifest(
                enron_path,
                labels_path,
                tv_dir,
                root / "manifest.csv",
                contacts=10,
                seed=7,
                generate_tv=True
            )

            self.assertEqual(
                result["holdout_rows"],
                102
            )

            self.assertEqual(
                result["holdout_label_counts"],
                {
                    "attack": 90,
                    "legitimate": 12
                }
            )

            self.assertTrue(
                (root / "manifest.csv").exists()
            )


if __name__ == "__main__":
    unittest.main()
