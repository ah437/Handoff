import pytest

from hub.matching import best, clean_name

BASE = {"companyName": "Harbor Foods Limited", "postalCode": "L8L 1K3", "phone": "905-555-0177", "billingEmail": "o@harborfoods.example"}


def other(**kw):
    return {**BASE, "id": "BC-1", **kw}


@pytest.mark.parametrize("a,b", [("Harbour Foods Ltd", "Harbor Foods Limited"), ("Smith & Sons Inc.", "Smith and Sons"), ("Lakeview Centre", "LAKEVIEW CENTER LLC")])
def test_names_that_should_agree(a, b):
    assert clean_name(a) == clean_name(b)


@pytest.mark.parametrize("change,verdict", [
    ({}, "link"),
    ({"phone": "", "billingEmail": "x@gmail.com"}, "review"),       # name and postal code only
    ({"postalCode": "M5V 1A1"}, "review"),                          # may be a second site
    ({"companyName": "Harbor Freight Movers", "phone": "1", "billingEmail": ""}, "create"),  # shares a word and a postal code only
    ({"companyName": "Tamarack Hotels", "phone": "1", "billingEmail": ""}, "create"),  # neighbour, different company
])
def test_verdicts(change, verdict):
    assert best(BASE, [other(**change)])[0] == verdict


def test_two_strong_candidates_go_to_a_person():
    assert best(BASE, [other(), other(id="BC-2")])[0] == "review"


def test_no_candidates():
    assert best(BASE, [])[0] == "create"
