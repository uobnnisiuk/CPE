"""Known E24 reproduction and synthetic safety checks. No model process or blind tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cpe import stock
from cpe.generative import plugins, runtime, transfer, verify
from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, decode, digest, encode, read, version

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT/"records/e24/acquisition/edition.json"
APPROVED = "18db3581e2fcc5dfb73725127f8671a503e51ac8e7293751dff378ee3a7c3a8e"
SURVEY = ROOT/"examples/e24/survey.json"


class Transfer(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.plant = Plant(self.root)
        self.active = self.root/"stock.json"
        self.qa = self.root/"assurance.json"
        self.bind(SURVEY, decode(read(SURVEY.parent/"checks"/SURVEY.name)))
        self.model = Local("q40")
        self.no_inference = patch.object(self.model, "count", side_effect=AssertionError("unexpected inference"))
        self.no_inference.start()
        self.addCleanup(self.no_inference.stop)

    def bind(self, src, checks):
        self.src = src
        self.request = decode(read(src))["request"]
        self.qa.write_bytes(encode(dict(contract="examples/1", attachment=digest(read(src)), policy=checks)))

    def submit(self, name, **overrides):
        settings = dict(selection=plugins.Selection(harness="reuse"), route="single", assurance=self.qa,
                        expected_assurance=digest(read(self.qa)), expected_stock=APPROVED)
        settings.update(overrides)
        stats = runtime.submit(self.plant, name, self.request, self.src, self.model, **settings)
        self.assertEqual((stats["calls"], stats["input_tokens"], stats["output_tokens"]), (0, 0, 0))
        path = self.plant.lookup(name)
        for output in ("gate.json", "permit.json", "delivery.zip"):
            self.assertEqual((path/output).exists(), stats["status"] == "Delivered")
        return stats, path

    def test_known_full_match_and_revocation(self):
        stock.install(self.plant, BOOK, APPROVED)
        stats, path = self.submit("known")
        self.assertEqual(stats["status"], "Delivered", stats)
        self.assertEqual(read(path/"delivery.zip"), read(ROOT/"records/e24/products/menu-survey.zip"))
        self.assertEqual(decode(read(path/"evidence.json"))["result"]["checked"], 17)
        graph, = decode(read(path/"g2.json"))["revisions"]
        self.assertEqual(graph["assets"]["stock"], APPROVED)
        self.assertEqual(set(graph["assets"]["selected"]), {"net", "travel", "peak"})
        self.assertEqual(verify.verify(path, self.src, self.request, self.qa, self.active)["status"], "Verified")

        key, = graph["assets"]["selected"]["net"]["ids"]
        revoked = stock.edition(decode(read(BOOK)), {}, version("retired"), [key])
        update = self.root/"withdrawal.json"
        update.write_bytes(encode(revoked))
        stock.install(self.plant, update, version(revoked))
        self.assertEqual(self.submit("stale")[0]["status"], "Blocked")
        with self.assertRaises(Halt):
            verify.verify(path, self.src, self.request, self.qa, self.active)
        archive = self.root/"editions"/APPROVED
        self.assertEqual(verify.verify(path, self.src, self.request, self.qa, archive)["status"], "Verified")
        api = decode(read(self.src))["interface"]
        self.assertNotIn("net", transfer.match(api, revoked)["selected"])
        pins = runtime.Inputs(self.src, self.qa, self.active)
        for term in (graph["terms"]["net"], f"plus({graph['terms']['net']},0)"):
            with self.assertRaises(Halt):
                transfer.exclusions(api, pins, {"net": term})

    def test_withdrawal_during_matching_prevents_dispatch(self):
        stock.install(self.plant, BOOK, APPROVED)
        inspect = transfer.inspect

        def withdraw_after_observation(meter, api):
            matches = inspect(meter, api)
            dead = matches["selected"]["net"]["ids"]
            revoked = stock.edition(decode(read(BOOK)), {}, version("suspend"), dead)
            amendment = self.root/"amendment.json"
            amendment.write_bytes(encode(revoked))
            stock.install(self.plant, amendment, version(revoked))
            return matches

        with patch.object(transfer, "inspect", side_effect=withdraw_after_observation):
            stats, path = self.submit("race")
        self.assertEqual((stats["status"], stats["reason"]), ("Blocked", "stale stock"))
        self.assertFalse((path/"g3.json").exists())

    def test_no_implicit_install_or_unapproved_substitution(self):
        with self.assertRaises(Halt):
            self.submit("missing")
        stock.install(self.plant, BOOK, APPROVED)
        for i, overrides in enumerate((
            dict(expected_stock=None), dict(expected_stock="f"*64),
            dict(expected_assurance=None), dict(expected_assurance="a"*64),
            dict(assurance=None, expected_assurance=None), dict(selection=plugins.Selection()),
        )):
            with self.subTest(i=i):
                self.assertEqual(self.submit("refuse-"+str(i), **overrides)[0]["status"], "Blocked")

    def test_match_is_not_qa(self):
        # The public examples never reach the cap. Every additional example exceeds it.
        def case(xs):
            return dict(args=[xs], expected=dict(payout=min(50, sum(xs)),
                        activity=sum(map(abs, xs)), largest=max(map(abs, xs), default=0)))

        public = [case(xs) for xs in ([], [-3], [0, 0, 0], [1, -5, 12, -24], [4, 6, 7, -11, 1, -2])]
        api = dict(name="credits", args=["amounts"], spec="Signed integer adjustments.",
                   fields=dict(payout="Net, capped at 50.", activity="Total magnitude.",
                               largest="Largest magnitude, zero if empty."), tests=public)
        src = self.root/"cap.json"
        src.write_bytes(encode(dict(request="Report adjusted credits.", interface=api)))
        self.bind(src, [case([61+i, -1]) for i in range(12)])
        stock.install(self.plant, BOOK, APPROVED)
        stats, path = self.submit("cap")
        self.assertEqual((stats["status"], stats["reason"]), ("Blocked", "QA denied"))
        self.assertEqual(decode(read(path/"instance.json"))["nodes"]["assembly"], "Accepted")
        self.assertEqual(decode(read(path/"evidence.json"))["result"]["verdict"], "Fail")

    def test_ambiguous_examples_do_not_silently_pick_a_recipe(self):
        api = decode(read(SURVEY))["interface"]
        api["tests"] = [dict(args=[[i]], expected=dict(net=i, travel=i, peak=i)) for i in range(1, 6)]
        matches = transfer.match(api, decode(read(BOOK)))
        self.assertGreater(matches["fits"]["net"], 1)
        self.assertFalse(matches["selected"])
