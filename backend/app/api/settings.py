from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.app_setting import AppSetting
from app.schemas.settings import (
    WebhookSettingsResponse,
    WebhookSettingsUpdateRequest,
)
from app.services.enrichment import is_safe_public_hostname
from app.services.webhook import WEBHOOK_SETTING_KEY


router = APIRouter(tags=["settings"])


@router.get("/webhook", response_model=WebhookSettingsResponse)
def get_webhook_settings(
    db: Session = Depends(get_db),
) -> WebhookSettingsResponse:
    setting = db.scalar(
        select(AppSetting).where(
            AppSetting.key == WEBHOOK_SETTING_KEY
        )
    )

    return WebhookSettingsResponse(
        outbound_webhook_url=setting.value if setting else None
    )


@router.put("/webhook", response_model=WebhookSettingsResponse)
async def update_webhook_settings(
    payload: WebhookSettingsUpdateRequest,
    db: Session = Depends(get_db),
) -> WebhookSettingsResponse:
    setting = db.scalar(
        select(AppSetting).where(
            AppSetting.key == WEBHOOK_SETTING_KEY
        )
    )

    if payload.outbound_webhook_url is None:
        if setting:
            db.delete(setting)
            db.commit()

        return WebhookSettingsResponse(outbound_webhook_url=None)

    url = str(payload.outbound_webhook_url)
    parsed_url = urlparse(url)

    if parsed_url.scheme != "https" or not parsed_url.hostname:
        raise HTTPException(
            status_code=400,
            detail="Webhook URL must use HTTPS.",
        )

    if not await is_safe_public_hostname(parsed_url.hostname):
        raise HTTPException(
            status_code=400,
            detail="Webhook URL must point to a safe public host.",
        )

    if setting:
        setting.value = url
    else:
        db.add(
            AppSetting(
                key=WEBHOOK_SETTING_KEY,
                value=url,
            )
        )

    db.commit()

    return WebhookSettingsResponse(outbound_webhook_url=url)