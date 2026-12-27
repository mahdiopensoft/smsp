"""Shared service for persisting Question Answer options including images and media assets."""
from __future__ import annotations

import base64
import uuid
from typing import Iterable, Mapping, Optional

from django.core.files.base import ContentFile

from bank.models.Answer import Answer


def decode_base64_image(raw_image: str) -> ContentFile:
    """Decode a data:image/...;base64,... URI into a Django ContentFile."""
    header, b64_data = raw_image.split(";base64,", 1)
    ext = header.split("/")[-1].split("+")[0].lower()
    if ext == "jpeg":
        ext = "jpg"
    if not ext or len(ext) > 10:
        ext = "png"
    decoded = base64.b64decode(b64_data)
    return ContentFile(decoded, name=f"{uuid.uuid4()}.{ext}")


def _extract_media_asset_id(opt) -> Optional[int]:
    raw = (
        opt.get("media_asset") if isinstance(opt, dict) else getattr(opt, "media_asset_id", None)
    )
    if raw is None and isinstance(opt, dict):
        raw = opt.get("media_asset_id")
    if isinstance(raw, dict):
        raw = raw.get("id")
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def create_answers_for_question(
    question,
    options_data: Iterable,
    existing_images_by_order: Optional[Mapping[int, str]] = None,
) -> list[Answer]:
    """Create Answer rows for a Question, handling base64 uploads, archive assets, and preserved URLs."""
    existing_map = existing_images_by_order or {}
    bulk_ready: list[Answer] = []
    created: list[Answer] = []
    used_orders: set[int] = set()

    for idx, opt in enumerate(options_data or []):
        if isinstance(opt, dict):
            text = opt.get("text") if "text" in opt else opt.get("content", "")
            raw_image = opt.get("image", None)
            latex = opt.get("latex", None)
            is_true = opt.get("isTrue") if "isTrue" in opt else opt.get("is_correct", False)
            order_idx = opt.get("order_index") if opt.get("order_index") is not None else opt.get("order")
        else:
            text = getattr(opt, "text", "")
            raw_image = getattr(opt, "image", None)
            latex = getattr(opt, "latex", None)
            is_true = getattr(opt, "isTrue", False)
            order_idx = getattr(opt, "order_index", getattr(opt, "order", None))

        try:
            order_val = int(order_idx) if order_idx is not None else idx
        except (ValueError, TypeError):
            order_val = idx
        if order_val < 0:
            order_val = idx
        while order_val in used_orders:
            order_val += 1
        used_orders.add(order_val)

        media_asset_id = _extract_media_asset_id(opt)
        image_value = None
        needs_file_save = False

        if not media_asset_id and raw_image:
            if isinstance(raw_image, str):
                trimmed = raw_image.strip()
                if trimmed.startswith("data:image"):
                    image_value = decode_base64_image(trimmed)
                    needs_file_save = True
                elif trimmed.startswith(("http://", "https://", "/media/")):
                    # Preserve existing stored FileField path on edit when unchanged
                    image_value = existing_map.get(order_val)
                elif trimmed:
                    image_value = trimmed
            else:
                image_value = raw_image
                needs_file_save = True

        answer_kwargs = {
            "question": question,
            "text": text or "",
            "image": image_value,
            "media_asset_id": media_asset_id,
            "latex": latex,
            "isTrue": bool(is_true),
            "order_index": order_val,
        }
        if needs_file_save:
            created.append(Answer.objects.create(**answer_kwargs))
        else:
            bulk_ready.append(Answer(**answer_kwargs))

    if bulk_ready:
        created.extend(Answer.objects.bulk_create(bulk_ready))
    return created
