from pydantic import AnyHttpUrl, BaseModel, ConfigDict


class WebhookSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outbound_webhook_url: AnyHttpUrl | None = None


class WebhookSettingsResponse(BaseModel):
    outbound_webhook_url: AnyHttpUrl | None = None