import json

import pydantic
import pytest

from app.actions.configurations import BackfillObservationsConfig, PullObservationsConfig
from app.actions.core import InternalActionConfiguration


def test_max_data_age_hours_defaults_to_12_and_is_bounded_1_to_12():
    assert PullObservationsConfig().max_data_age_hours == 12
    with pytest.raises(pydantic.ValidationError):
        PullObservationsConfig(max_data_age_hours=0)
    with pytest.raises(pydantic.ValidationError):
        PullObservationsConfig(max_data_age_hours=13)


def test_max_data_age_hours_renders_as_range_slider():
    ui = PullObservationsConfig.ui_schema()
    assert ui["max_data_age_hours"]["ui:widget"] == "range"


def test_ui_order_lists_every_property_including_hidden_run_on_schedule():
    # rjsf + ajv strict mode fails silently when ui:order misses a property.
    ui = PullObservationsConfig.ui_schema()
    assert set(ui["ui:order"]) == set(PullObservationsConfig.schema()["properties"].keys())


def test_backfill_config_is_internal():
    # InternalActionConfiguration subclasses are skipped at registration —
    # backfill must never appear in the portal.
    assert issubclass(BackfillObservationsConfig, InternalActionConfiguration)


def test_backfill_config_has_a_default_so_trigger_overrides_are_never_empty():
    # trigger_action() publishes config.dict() as the command's config_overrides.
    # BackfillObservationsConfig has no persisted portal config (it's internal),
    # so an empty dict here is indistinguishable from "no override at all" and
    # trips execute_action's "configuration is missing" 404 before the handler
    # ever runs (GUNDI-5602 review finding). A real default field keeps the
    # override non-empty.
    assert BackfillObservationsConfig().dict() != {}


@pytest.mark.parametrize("configured, expected", [(None, None), ("", None), ("   ", None), (" elephant ", "elephant")])
def test_subject_type_is_empty_unless_set(configured, expected):
    data = {} if configured is None else {"subject_type": configured}

    assert PullObservationsConfig.parse_obj(data).subject_type == expected


def test_subject_type_schema_allows_an_empty_value():
    schema = json.loads(PullObservationsConfig.schema_json())

    assert schema["properties"]["subject_type"]["type"] == ["string", "null"]


@pytest.mark.parametrize("configured", [[], {}])
def test_subject_type_that_is_not_text_is_rejected(configured):
    with pytest.raises(pydantic.ValidationError):
        PullObservationsConfig.parse_obj({"subject_type": configured})
