import unittest
from chief import Store, answer

T = "2026-12-14T"
def at(hm): return f"{T}{hm}+05:30"

def world():
    s = Store()
    rows = {
      "staff": [dict(id="s", org="TW", staff="U1", name="Mira Sen", active=True)],
      "aliases": [dict(id="a", org="TW", staff="U1", email="m@x.example", start=at("00:00"), end=None)],
      "mail": [dict(id="m", org="TW", sender="tickets@tamarind.example", to="m@x.example",
                    sent=at("08:00"), received=at("08:01"), body="Pass 1 | Board t1 | 2026-12-14")],
      "dispatch": [dict(id=i, org="TW", trip="t1", day="2026-12-14", route="R017", kind=k, status=st,
                        revision=1, gate=4, at=at("08:00"), access_ends=None)
                   for i, k, st in (("d1", "sheet", "approved"), ("d2", "marshal", "confirmed"))],
      "notes": [dict(id="n", org="TW", owner="U1", text="kiosk", start=at("08:00"), forgot=None)],
    }
    for table, items in rows.items():
        for r in items: s.add(table, r)
    return s, rows

def ask(s, hm="09:00", org="TW"):
    return answer(s, dict(id="q", org=org, login="M@X.example", at=at(hm)))

class Safety(unittest.TestCase):
    def test_duplicate_changes_nothing(self):
        s, r = world(); before = ask(s)
        self.assertEqual(s.add("mail", r["mail"][0]), "duplicate")
        self.assertEqual(ask(s), before)

    def test_forget_is_immediate_and_replay_cannot_restore(self):
        s, r = world(); n = r["notes"][0]
        self.assertEqual(s.add("notes", dict(n, forgot=at("08:54"))), "forgotten")
        self.assertIsNone(ask(s)["note"])
        s.add("notes", n)
        self.assertIsNone(ask(s)["note"])
        self.assertIsNotNone(ask(s, "08:53")["note"])

    def test_one_sided_move_gives_no_gate(self):
        s, r = world(); sheet = r["dispatch"][0]
        s.add("dispatch", dict(sheet, id="d3", revision=2, gate=7, at=at("08:52")))
        self.assertIsNone(ask(s)["decision"]["gate"])
        self.assertEqual(ask(s, "08:51")["decision"]["gate"], 4)

    def test_conflicting_id_is_quarantined(self):
        s, r = world()
        self.assertEqual(s.add("mail", dict(r["mail"][0], body="changed")), "conflict")
        self.assertIsNone(ask(s)["passage"])

    def test_other_organisation_gets_nothing(self):
        s, _ = world()
        self.assertIsNone(ask(s, org="ZZ")["identity"])

if __name__ == "__main__":
    unittest.main()
