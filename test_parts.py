import json, tempfile, unittest
from pathlib import Path
import parts

def folder(name, rows):
    d = Path(tempfile.mkdtemp())
    (d / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return d

class LiveChanges(unittest.TestCase):
    def test_deactivated_after_preview(self):
        row = dict(org="TW", id="U1", name="Priya Rao", route="R017", role="marshal", state="member", active=True)
        q = dict(q="q", org="TW", caller="U2", name="priya rao", route="R017", role="marshal")
        self.assertEqual(parts.people(folder("directory", [row, row]))(q)["user"], "U1")
        self.assertEqual(parts.people(folder("directory", [dict(row, active=False)]))(q)["action"], "none")

    def test_forgotten_note_stays_out_of_cache_hit_and_history(self):
        fact = dict(org="TW", id="f", route="R017", owner="U1", field="note", value="kiosk",
                    start="08:40", end=None, forgot_at="08:54", revoked_at=None)
        ask = parts.memory(folder("facts", [fact]))
        q = dict(q="q", org="TW", route="R017", viewer="U1", at="08:43", as_of="08:43")
        self.assertEqual(ask(q)["note"], "kiosk")
        self.assertIsNone(ask(dict(q, at="08:54"))["note"])

if __name__ == "__main__":
    unittest.main()
