import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import yaml
from jsonschema import Draft7Validator


REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_SPEC = importlib.util.spec_from_file_location(
    "build_index", REPO_ROOT / "scripts" / "build-index.py"
)
BUILD_INDEX = importlib.util.module_from_spec(MODULE_SPEC)
MODULE_SPEC.loader.exec_module(BUILD_INDEX)


class AgentCardUrlBuildTest(unittest.TestCase):
    def write_yaml(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")

    def add_agent(self, root, name, agent_card_url=None):
        agent_dir = root / "developers" / "example" / "agents" / name
        identity = {
            "developer": "example",
            "name": name,
            "description": f"Test agent {name}",
            "container_image": f"example/{name}",
        }
        if agent_card_url is not None:
            identity["agent_card_url"] = agent_card_url
        self.write_yaml(agent_dir / "agent.yaml", identity)
        self.write_yaml(
            agent_dir / "versions.yaml",
            {"latest_version": "1.0.0", "listed_versions": ["1.0.0"]},
        )
        self.write_yaml(
            agent_dir / "1.0.0.yaml",
            {"version": "1.0.0", "model_dependencies": []},
        )

    def test_agent_card_url_is_preserved_only_when_declared(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.write_yaml(
                root / "developers" / "example" / "profile.yaml",
                {"name": "Example", "developer": "example"},
            )
            card_url = "https://example.com/.well-known/agent-card.json"
            self.add_agent(root, "with-card", card_url)
            self.add_agent(root, "without-card")

            BUILD_INDEX.IndexBuilder(root).build()

            with_card = json.loads(
                (root / "dist" / "@example" / "with-card" / "metadata.json").read_text()
            )
            without_card = json.loads(
                (root / "dist" / "@example" / "without-card" / "metadata.json").read_text()
            )
            index_agents = {
                agent["name"]: agent
                for agent in json.loads((root / "dist" / "index.json").read_text())["agents"]
            }

            self.assertEqual(with_card["agent_card_url"], card_url)
            self.assertEqual(index_agents["with-card"]["agent_card_url"], card_url)
            self.assertNotIn("agent_card_url", without_card)
            self.assertNotIn("agent_card_url", index_agents["without-card"])

    def test_agent_card_url_schema_accepts_present_and_absent_values(self):
        schema = json.loads(
            (REPO_ROOT / "schema" / "agent-identity.schema.json").read_text()
        )
        validator = Draft7Validator(schema)
        identity = {
            "developer": "example",
            "name": "test-agent",
            "description": "Test agent",
            "container_image": "example/test-agent",
        }

        self.assertEqual(list(validator.iter_errors(identity)), [])
        identity["agent_card_url"] = "https://example.com/.well-known/agent-card.json"
        self.assertEqual(list(validator.iter_errors(identity)), [])


if __name__ == "__main__":
    unittest.main()
