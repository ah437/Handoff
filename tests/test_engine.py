"""Fast checks on the engine alone. No Odoo and no database."""
import datetime
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "addons" / "handoff"), str(ROOT / "tools"), str(ROOT / "addons" / "handoff" / "tests")]
import engine  # noqa: E402
from engine import values  # noqa: E402
from evaluate import RIGHT, answer_all, load, wrong  # noqa: E402
from messy_files import make  # noqa: E402

DAY = datetime.date(2027, 1, 4)
C = {"Customer No": "ref", "Customer Name": "name", "Postal Code": "postal", "Phone": "phone"}
K = {"Contract No": "ref", "Customer No": "customer_ref", "Value": "value", "Start": "start", "End": "end"}


def table(headers, *rows):
    return engine.Table(headers, [(i, dict(zip(headers, r))) for i, r in enumerate(rows, 2)])


def contracts(*rows, customers=(("C1", "Maple Foods", "", ""),), answers=None):
    return engine.analyse({"customer": table(list(C), *customers), "contract": table(list(K), *rows)}, {"customer": C, "contract": K}, answers, DAY)


@pytest.mark.parametrize("text,amount", [("$1,234.50", "1234.50"), ("1 234,50 $", "1234.50"), ("1\u00a0234,50\u00a0$", "1234.50"), ("(250.00)", "-250.00"), ("1.234,50", "1234.50"), ("CAD 900", "900.00"), ("n/a", None)])
def test_money(text, amount):
    assert values.money(text) == (amount and Decimal(amount))


@pytest.mark.parametrize("text,code", [("Ont.", "ON"), ("Québec", "QC"), ("P.Q.", "QC"), ("New York", "NY"), ("Atlantis", None)])
def test_province(text, code):
    assert values.province(text) == code


@pytest.mark.parametrize("text,clean", [("m5v2t6", "M5V 2T6"), ("14201", "14201"), ("2134", "02134"), ("M5V", None)])
def test_postal(text, clean):
    assert values.postal(text) == clean


@pytest.mark.parametrize("column,order", [(["03/04/2024", "25/12/2024"], "day"), (["03/04/2024", "12/25/2024"], "month"), (["03/04/2024"], "unknown"), (["25/12/2024", "12/25/2024", "03/04/2024"], "mixed"), (["2024-04-03", "5/5/2024"], "clear")])
def test_date_order_is_judged_from_the_whole_column(column, order):
    assert values.date_order(column) == order


def test_an_unclear_date_is_asked_about_not_guessed():
    plan = contracts(("K1", "C1", "100", "03/04/2026", ""))
    assert [q.kind for q in plan.open_questions] == ["date"] and not plan.records["contract"]
    key = plan.questions[0].key
    assert contracts(("K1", "C1", "100", "03/04/2026", ""), answers={key: "day"}).records["contract"][0].data["start"] == datetime.date(2026, 4, 3)
    assert contracts(("K1", "C1", "100", "03/04/2026", ""), answers={key: "month"}).records["contract"][0].data["start"] == datetime.date(2026, 3, 4)


def test_an_answer_survives_a_newer_file():
    """Rows move and new ones appear. The question is about the content, so the answer still fits."""
    old = contracts(("K1", "C9", "100", "2026-02-01", ""))
    key = old.open_questions[0].key
    new = contracts(("K0", "C1", "5", "2026-02-01", ""), ("K1", "C9", "100", "2026-02-01", ""), answers={key: "C1"})
    assert not new.open_questions and [r.data["customer_ref"] for r in new.records["contract"]] == ["C1", "C1"]


def test_an_answer_does_not_carry_over_to_different_facts():
    a = (("K1", "C1", "100", "2026-02-01", ""), ("K1", "C1", "90", "2026-02-01", ""))
    key = contracts(*a).open_questions[0].key
    changed = contracts(a[0], ("K1", "C1", "80", "2026-02-01", ""), answers={key: "0"})
    assert len(changed.open_questions) == 1


def test_branches_with_the_same_name_are_not_merged_silently():
    two = (("C1", "Maple Foods Ltd", "M5V 1A1", "416-555-0001"), ("C2", "Maple Foods Limited", "K1P 5G3", "613-555-0002"))
    plan = contracts(customers=two)
    assert len(plan.records["customer"]) == 2 and not plan.questions


def test_merging_keeps_the_fuller_record_and_moves_its_contracts():
    two = (("C1", "Maple Foods Ltd", "M5V 1A1", ""), ("C2", "Maple Foods Limited", "M5V 1A1", "416-555-0001"))
    row = ("K1", "C1", "100", "2026-02-01", "")
    waiting = contracts(row, customers=two)
    assert waiting.questions[0].kind == "duplicate" and not waiting.records["contract"]
    plan = contracts(row, customers=two, answers={waiting.questions[0].key: "same"})
    assert [r.key for r in plan.records["customer"]] == ["C2"] and plan.records["contract"][0].data["customer_ref"] == "C2"


def test_money_is_accounted_for_in_every_state():
    rows = [("K1", "C1", "100", "2026-02-01", ""), ("K2", "C9", "40", "2026-02-01", ""), ("K3", "C1", "7", "2020-01-01", "2021-01-01"), ("K1", "C1", "100", "2026-02-01", "")]
    for answers in ({}, {"owner:C9": "skip"}, {"owner:C9": "C1", "scope:ended": "active"}):
        m = contracts(*rows, answers=answers).money
        assert m["file"] == 247 == m["load"] + m["merged"] + m["left out"] + m["waiting"]


def test_a_nameless_customer_is_not_called_missing():
    plan = contracts(("K1", "C1", "100", "2026-02-01", ""), customers=(("C1", "", "", ""),))
    assert [q.kind for q in plan.questions] == ["missing"]
    assert plan.fates["contract"] == {2: "waiting: its customer"}


@pytest.mark.parametrize("raw,problem", [(b"", "empty"), (b"a,b\n", "no rows"), (b"\n\n", "empty")])
def test_unusable_files_say_why(raw, problem):
    with pytest.raises(engine.ReadError, match=problem):
        engine.read("x.csv", raw)
    with pytest.raises(engine.ReadError, match="couldn't be opened"):
        engine.read("x.xlsx", b"not excel")


# Names that are not in the word lists, written after the matcher was.
UNSEEN = {
    "customer": ["Cust #|Business|Primary Contact|Mailing Address|City/Town|Prov.|Post Code|Tel. No.|Contact Email", "CustomerID|Legal Name|Contact Full Name|Street Line|Municipality Name|State/Prov|Zip/Postal|Office Phone|E-Mail Addr",
                 "Compte|Raison sociale|Personne-ressource|Adresse civique|Ville|Prov|Code postal|Téléphone|Courriel principal", "Client #|Organization|Contact 1|Addr1|Town/City|Province/State|Postcode|Telephone Number|Email 1"],
    "equipment": ["Serial Num|Unit Desc|Cust #|Equip Type|Model #|Date of Install", "SerialNbr|Asset Description|Customer Code|Equipment Class|Mfr Model|Commission Date", "No série|Description unité|Client|Type unité|Modèle no|Date d'installation"],
    "contract": ["Agreement|Plan Name|Cust #|Annual Price ($)|Starts|Ends|Visits/Yr|Current Status", "Contract Ref|Service Level|Customer Code|Yearly Amt|Start Dt|End Dt|PMs per year|State", "No de contrat|Forfait choisi|Client|Montant/an|Date de début|Date de fin|Visites par an|Statut actuel"]}


def test_unfamiliar_column_names():
    """Most should match. The rest must be left for a person, never put in the wrong place."""
    tables, right, total = load(make(3, 60)[0]), 0, 0
    for entity, versions in UNSEEN.items():
        old = list(RIGHT[entity])
        for names in versions:
            names = names.split("|")
            t = engine.Table(names, [(n, {b: r[a] for a, b in zip(old, names)}) for n, r in tables[entity].rows])
            got = engine.suggest_columns(entity, t)
            for a, b in zip(old, names):
                assert got.get(b, (None,))[0] in (RIGHT[entity][a], None), b
                right += b in got
            total += len(names)
    assert (right, total) == (75, 78)


@pytest.mark.parametrize("seed", range(12))
def test_generated_customers_come_out_right(seed):
    files, truth, planted = make(seed, 80)
    tables = load(files)
    mapping = {e: {h: v[0] for h, v in engine.suggest_columns(e, t).items()} for e, t in tables.items()}
    plan, _answers, unexpected = answer_all(tables, mapping, planted)
    assert not unexpected and not wrong(plan, truth)
    assert all(len(t.rows) == len(plan.fates[e]) for e, t in tables.items())


def test_findings_only_count_what_is_really_there():
    plan = contracts(("K1", "C1", "100", "2025-01-01", "2026-12-01"), ("K2", "C1", "40", "2026-02-01", "2027-02-01"), ("K3", "C1", "9", "2026-02-01", "2028-02-01"))
    got = {f["key"]: (f["count"], f["value"]) for f in engine.findings(plan, DAY)}
    assert got == {"lapsed": (1, 100.0), "ending": (1, 40.0)}


CASE = {"retype_hours": (10, 10), "retype_saved": (50, 50), "hour_cost": (30, 30), "lapsed_value": (10000, 10000), "lapsed_kept": (50, 50), "margin": (20, 20), "setup_price": (3000, 5000), "year_price": (2000, 2000)}


def test_business_case_adds_up():
    c = engine.business_case(CASE)
    assert c["low"] == {"time": 7200, "renewals": 1000, "gain": 8200, "cost": 7000, "net": 1200, "payback_months": 9.7}
    assert c["high"]["cost"] == 5000  # the low case is the one that pays the higher price


def test_business_case_admits_when_it_never_pays_back():
    assert engine.business_case({**CASE, "retype_hours": (0, 0), "margin": (0, 0)})["low"]["payback_months"] is None
    with pytest.raises(ValueError, match="Setup, once"):
        engine.business_case({k: v for k, v in CASE.items() if k != "setup_price"})


def test_the_example_in_the_api_guide_is_right():
    import re
    sys.path.insert(0, str(ROOT / "examples" / "website"))
    from northline import Northline
    guide = (ROOT / "docs" / "api.md").read_text()
    body = re.search(r'^\{"id": "form-1042".*\}$', guide, re.M)[0].encode()
    stamp, signature = re.search(r"X-Timestamp: (\d+)", guide)[1], re.search(r"X-Signature: (\w+)", guide)[1]
    assert Northline("", "brightwater-web", "local-demo-key-not-secret").headers(body, int(stamp))["X-Signature"] == signature
