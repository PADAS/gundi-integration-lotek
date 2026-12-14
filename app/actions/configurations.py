import pydantic

from typing import List, Optional

from .core import (
    AuthActionConfiguration,
    ExecutableActionMixin,
    InternalActionConfiguration,
    PullActionConfiguration,
)
from app.services.utils import GlobalUISchemaOptions, UIOptions, FieldWithUIOptions, OptionalStringType


class AuthenticateConfig(AuthActionConfiguration, ExecutableActionMixin):
    username: str
    password: pydantic.SecretStr = pydantic.Field(..., format="password")

    ui_global_options: GlobalUISchemaOptions = GlobalUISchemaOptions(
        order=[
            "username",
            "password",
        ],
    )


class PullObservationsConfig(PullActionConfiguration, ExecutableActionMixin):
    default_lookback_days: int = pydantic.Field(
        7,
        ge=1,
        le=60,
        title="Default lookback (days)",
        description="How many days of historic data to import when a device is first seen.",
    )
    max_data_age_hours: int = FieldWithUIOptions(
        12,
        ge=1,
        le=12,
        title="Max data age (hours)",
        description=(
            "Freshness bound: every run fetches at most this many hours back. "
            "Positions uploaded longer ago than this that could not be fetched "
            "are skipped permanently."
        ),
        ui_options=UIOptions(widget="range"),
    )
    max_pdop: Optional[float] = pydantic.Field(
        None,
        ge=0,
        title="Max PDOP",
        description=(
            "If set, only observations with PDOP <= this value will be sent. "
            "Leave blank to send all observations."
        ),
    )
    subject_type: OptionalStringType = pydantic.Field(
        None,
        title="Subject type",
        description=(
            "The EarthRanger subject type given to animals seen for the first time, for example elephant "
            "or cape_vulture. Leave empty to keep EarthRanger's default. Animals already in EarthRanger "
            "keep their type."
        ),
    )

    # Intentionally hidden from the portal UI: scheduled execution for this
    # integration is managed out-of-band, not exposed as an operator toggle.
    # The field is kept (defaulting to True) so the action_runner's
    # skip-when-disabled logic still has a value to read.
    run_on_schedule: bool = FieldWithUIOptions(
        True,
        ui_options=UIOptions(widget="hidden"),
    )

    ui_global_options: GlobalUISchemaOptions = GlobalUISchemaOptions(
        order=[
            "default_lookback_days",
            "max_data_age_hours",
            "max_pdop",
            "subject_type",
            "run_on_schedule",
        ],
    )

    @pydantic.validator("subject_type", pre=True)
    def _blank_subject_type_is_none(cls, value):
        # Only blank text means "no subject type"; anything else is left for the type to validate.
        if isinstance(value, str):
            return value.strip() or None
        return value


class PullObservationsShardConfig(InternalActionConfiguration):
    """Internal-only: one shard of the head pass (GUNDI-5620). The scheduled
    pull_observations action only lists devices and dispatches shards; each
    shard invocation gets its own MAX_ACTION_EXECUTION_TIME budget, so a large
    account's fleet no longer has to fit one 540s window. The devices list is
    always non-empty, which also keeps the config_overrides payload non-empty
    (see BackfillObservationsConfig for why that matters)."""
    devices: List[str] = pydantic.Field(
        ...,
        min_items=1,
        title="Devices",
        description="Device ids this shard is responsible for.",
    )
    total_devices: Optional[int] = pydantic.Field(
        None,
        title="Total Devices",
        description=(
            "How many devices the whole integration has, so a shard's portal "
            "messages can say \"3 of 55 devices\" rather than counting only "
            "its own share. Falls back to the shard's size when unset."
        ),
    )
    triggered_by: str = pydantic.Field(
        "pull_observations",
        title="Triggered By",
        description="Which action triggered this shard.",
    )
    manual_run: bool = pydantic.Field(
        False,
        title="Manual Run",
        description=(
            "True when the dispatching pull_observations run was operator-"
            "triggered while the integration is paused; exempts this shard "
            "from the pause skip so the portal's Trigger button still pulls."
        ),
    )
    generation: int = pydantic.Field(
        0,
        ge=0,
        title="Generation",
        description=(
            "Re-trigger hop count. The dispatcher publishes generation 0; each "
            "deferred-tail re-trigger increments it. Capped in the handler so a "
            "shard that keeps deferring falls back to the next scheduled tick "
            "instead of looping."
        ),
    )


class BackfillObservationsConfig(InternalActionConfiguration):
    """Internal-only: triggered by pull_observations, never configured in the portal.

    Needs at least one real field: an InternalActionConfiguration is never
    portal-registered, so the action-runner has no persisted config to resolve
    for it (config_manager.get_action_configuration returns None). A fieldless
    model's .dict() is {}, which trigger_action publishes as an empty
    config_overrides — indistinguishable from "no override at all", which
    trips execute_action's "configuration is missing" 404 before the handler
    ever runs. triggered_by gives the override a non-empty payload and doubles
    as a diagnostic marker of what triggered this run.
    """
    triggered_by: str = pydantic.Field(
        "pull_observations",
        title="Triggered By",
        description="Which action triggered this backfill run.",
    )
    manual_run: bool = pydantic.Field(
        False,
        title="Manual Run",
        description=(
            "True when this backfill descends from an operator-triggered head "
            "pass on a paused integration; exempts it from the pause skip so a "
            "manual run imports history instead of stopping at the head window."
        ),
    )
