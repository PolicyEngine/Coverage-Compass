"""The servers give the model numbers and refuse other text."""

import importlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import modal_app
from healthcare_crossroads import Household, Person, api
from healthcare_crossroads.number_inputs import NumberInputError

compare_module = importlib.import_module("healthcare_crossroads.compare")

HOUSEHOLD = {
    "state": "CA",
    "filingStatus": "married_jointly",
    "age": 35,
    "spouseAge": 33,
    "income": 60_000,
    "spouseIncome": 30_000,
    "childAges": [4],
    "year": 2026,
}
SINGLE = HOUSEHOLD | {"filingStatus": "single"}
INCOME_CHANGE = {"type": "changing_income", "params": {"newIncome": 70_000}}
OTHER_TEXT = ["abc", "12 apples", "1,200", "nan", ""]


@pytest.fixture(autouse=True)
def given_to_the_model(monkeypatch):
    """The households the servers build simulations from."""
    received = []

    class Simulation:
        default_tax_benefit_system_instance = (
            compare_module.Simulation.default_tax_benefit_system_instance
        )

        def __init__(self, situation):
            received.append(situation)
            self.people = len(situation["people"])

        def calculate(self, variable, year):
            return [0.0] * self.people

    monkeypatch.setattr(compare_module, "Simulation", Simulation)
    monkeypatch.setattr(modal_app, "cache", {})
    return received


def post_to_flask(body, route="simulate"):
    response = api.app.test_client().post(f"/api/{route}", json=body)
    return response.status_code, response.get_json()


def post_to_modal(body):
    """Post a request to the endpoint, as a FastAPI route like Modal's."""
    server = FastAPI()

    @server.post("/")
    def endpoint(data: dict) -> dict:
        return modal_app.simulate.local(data)

    response = TestClient(server).post("/", json=body)
    return response.status_code, response.json()


servers = pytest.mark.parametrize("post", [post_to_flask, post_to_modal])


def situation(head_income):
    """The household above, as the model has always been given it."""
    return Household(
        state="CA",
        year=2026,
        members=[
            Person(age=35, employment_income=head_income, is_tax_unit_head=True),
            Person(age=33, employment_income=30_000, is_tax_unit_spouse=True),
            Person(age=4),
        ],
    ).to_situation()


@servers
def test_an_ordinary_request_is_unchanged(given_to_the_model, post):
    status, result = post({"household": HOUSEHOLD, "lifeEvent": INCOME_CHANGE})
    assert status == 200
    assert result["event"]["description"] == "Changing Your income: $70,000"
    assert given_to_the_model == [situation(60_000), situation(70_000)]


def test_an_ordinary_baseline_is_unchanged(given_to_the_model):
    status, result = post_to_flask({"household": HOUSEHOLD}, "baseline")
    assert status == 200
    assert result["householdHash"] == api._household_hash(HOUSEHOLD)
    assert given_to_the_model == [situation(60_000)]


@servers
def test_a_null_income_still_counts_as_none(given_to_the_model, post):
    status, _ = post(
        {"household": HOUSEHOLD | {"income": None}, "lifeEvent": INCOME_CHANGE}
    )
    assert status == 200
    assert given_to_the_model == [situation(None), situation(70_000)]


@servers
@pytest.mark.parametrize(
    ("household", "event", "field", "text", "number"),
    [
        (HOUSEHOLD, None, "age", " 12.5 ", 12.5),
        (HOUSEHOLD, None, "income", "30000", 30_000),
        (HOUSEHOLD, None, "spouseAge", " 12.5 ", 12.5),
        (HOUSEHOLD, None, "spouseIncome", "1e3", 1000),
        (HOUSEHOLD, None, "childAges", [4, " 12.5 "], [4, 12.5]),
        (HOUSEHOLD, "changing_income", "newIncome", "30000", 30_000),
        (HOUSEHOLD, "changing_income", "newSpouseIncome", "1200", 1200),
        (HOUSEHOLD, "unemployment", "unemploymentBenefits", "1200", 1200),
        (SINGLE, "getting_married", "spouseAge", "1200", 1200),
        (SINGLE, "getting_married", "spouseIncome", "30000", 30_000),
        (SINGLE, "getting_married", "spouseChildAges", [" 12.5 "], [12.5]),
    ],
)
def test_number_text_gives_the_same_answer_as_the_number(
    given_to_the_model, post, household, event, field, text, number
):
    def send(value):
        if event is None:
            sent = {"household": household | {field: value}, "lifeEvent": INCOME_CHANGE}
        else:
            life_event = {"type": event, "params": {field: value}}
            sent = {"household": household, "lifeEvent": life_event}
        given_to_the_model.clear()
        return post(sent), given_to_the_model[:]

    (status, result), given = send(number)
    assert status == 200
    assert send(text) == ((status, result), given)


@servers
def test_a_year_given_as_text_reaches_the_model_as_sent(given_to_the_model, post):
    body = {"household": HOUSEHOLD | {"year": "2026"}, "lifeEvent": INCOME_CHANGE}
    assert post(body)[0] == 200
    person = given_to_the_model[0]["people"]["person_0"]
    assert person["employment_income"] == {"2026": 60_000}


@servers
@pytest.mark.parametrize("text", OTHER_TEXT)
@pytest.mark.parametrize("field", ["age", "income", "spouseAge", "spouseIncome"])
def test_other_text_is_refused_before_the_model(given_to_the_model, post, field, text):
    body = {"household": HOUSEHOLD | {field: text}, "lifeEvent": INCOME_CHANGE}
    assert post(body) == (400, {"error": f"`{field}` must be a number."})
    assert given_to_the_model == []


@servers
@pytest.mark.parametrize(
    ("household", "event", "field", "value", "message"),
    [
        (HOUSEHOLD, "changing_income", "newIncome", "abc", "a number"),
        (HOUSEHOLD, "changing_income", "newSpouseIncome", "1,200", "a number"),
        (HOUSEHOLD, "unemployment", "unemploymentBenefits", "nan", "a number"),
        (HOUSEHOLD, "having_baby", "pregnantMemberIndex", "abc", "a number"),
        (HOUSEHOLD, "ending_pregnancy", "newbornCount", "", "a number"),
        (HOUSEHOLD, "divorce", "childrenKeeping", "12 apples", "a number"),
        (SINGLE, "getting_married", "spouseAge", "abc", "a number"),
        (SINGLE, "getting_married", "spouseIncome", None, "a number"),
        (SINGLE, "getting_married", "spouseChildAges", "12", "a list"),
    ],
)
def test_other_text_in_an_event_is_refused(
    given_to_the_model, post, household, event, field, value, message
):
    life_event = {"type": event, "params": {field: value}}
    result = post({"household": household, "lifeEvent": life_event})
    assert result == (400, {"error": f"`{field}` must be {message}."})
    assert given_to_the_model == []


@servers
@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"year": "abc"}, "`year` must be a year, such as 2026."),
        ({"year": ""}, "`year` must be a year, such as 2026."),
        ({"year": None}, "`year` must be a year, such as 2026."),
        ({"childAges": "12"}, "`childAges` must be a list."),
        ({"childAges": [4, "abc"]}, "`childAges/1` must be a number."),
        ({"age": None}, "`age` must be a number."),
        ({"income": [1200]}, "`income` must be a number."),
    ],
)
def test_the_message_names_the_field(given_to_the_model, post, changes, message):
    result = post({"household": HOUSEHOLD | changes, "lifeEvent": INCOME_CHANGE})
    assert result == (400, {"error": message})
    assert given_to_the_model == []


@servers
def test_life_events_must_be_a_list(given_to_the_model, post):
    result = post({"household": HOUSEHOLD, "lifeEvents": "abc"})
    assert result == (400, {"error": "`lifeEvents` must be a list."})
    assert given_to_the_model == []

    status, _ = post({"household": HOUSEHOLD, "lifeEvents": [INCOME_CHANGE]})
    assert status == 200
    assert given_to_the_model == [situation(60_000), situation(70_000)]


def test_the_baseline_refuses_other_text(given_to_the_model):
    result = post_to_flask({"household": HOUSEHOLD | {"income": "abc"}}, "baseline")
    assert result == (400, {"error": "`income` must be a number."})
    assert given_to_the_model == []


def test_the_finished_household_is_checked(given_to_the_model):
    def run(age):
        given_to_the_model.clear()
        compare_module._run_simulation({"people": {"you": {"age": {2026: age}}}}, 2026)

    run("1200")
    assert given_to_the_model == [{"people": {"you": {"age": {2026: 1200}}}}]
    for text in OTHER_TEXT:
        with pytest.raises(NumberInputError, match="people/you/age/2026` must be"):
            run(text)
        assert given_to_the_model == []


@servers
def test_a_refused_household_is_explained(given_to_the_model, post, monkeypatch):
    monkeypatch.setattr(
        Person, "to_situation_dict", lambda self, year: {"age": {year: "abc"}}
    )
    status, result = post({"household": HOUSEHOLD, "lifeEvent": INCOME_CHANGE})
    assert status == 400
    assert result == {
        "error": "Value at `people/person_0/age/2026` must be a number, but it is text."
    }
    assert given_to_the_model == []


@pytest.mark.parametrize(
    ("post", "refused", "failed"), [(post_to_flask, 400, 500), (post_to_modal, 200, 200)]
)
def test_the_apps_own_errors_are_unchanged(post, refused, failed):
    assert post({"household": HOUSEHOLD}) == (
        refused,
        {"error": "No life event provided"},
    )
    status, result = post({"household": "abc", "lifeEvent": INCOME_CHANGE})
    assert status == failed
    assert result["error"].startswith("Simulation failed: ")
