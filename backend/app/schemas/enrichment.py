from pydantic import BaseModel, ConfigDict, Field


class EnrichmentResult(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    domain_valid: bool = False
    is_free_email: bool = False
    website_live: bool = False

    website_status_code: int | None = Field(
        default=None,
        ge=100,
        le=599,
    )

    website_title: str | None = Field(
        default=None,
        max_length=500,
    )

    enrichment_errors: list[str] = Field(default_factory=list)