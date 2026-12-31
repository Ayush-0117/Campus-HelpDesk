import hashlib
from io import BytesIO
import re

from django.http import HttpResponse
from PIL import Image, ImageOps
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from core.errors import FrappeUnavailable, KeyConflict, WorkflowConflict
from core.frappe_client import FrappeClient
from .serializers import StrictSerializer
from .views import scoped_ticket


MAX_IMAGES = 5
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_EDGE = 8192
FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}
EVIDENCE_NAME = re.compile(
    r"campus-[0-9a-f]{16}-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpg|png|webp)"
)


class ImageTooLarge(APIException):
    status_code = 413
    default_code = "IMAGE_TOO_LARGE"
    default_detail = "Each image must be 5 MB or smaller."


class ImageUpload(StrictSerializer):
    upload_id = serializers.UUIDField()
    file = serializers.FileField()


def digest_upload(file):
    hasher = hashlib.sha256()
    total = 0
    file.seek(0)
    for chunk in file.chunks():
        total += len(chunk)
        if total > MAX_BYTES:
            raise ImageTooLarge()
        hasher.update(chunk)
    file.seek(0)
    return hasher.hexdigest()


def sanitize_image(file):
    if file.size > MAX_BYTES:
        raise ImageTooLarge()
    try:
        with Image.open(file, formats=list(FORMATS)) as original:
            width, height = original.size
            if width * height > MAX_PIXELS or max(width, height) > MAX_EDGE:
                raise ValidationError({"file": "Use an image up to 20 megapixels and 8192 pixels per side."})
            if getattr(original, "n_frames", 1) != 1:
                raise ValidationError({"file": "Choose a still image."})
            image_format = original.format
            oriented = ImageOps.exif_transpose(original)
            converted = None
            try:
                has_alpha = oriented.mode in ("RGBA", "LA", "PA") or "transparency" in oriented.info
                if image_format == "JPEG":
                    if has_alpha:
                        rgba = oriented.convert("RGBA")
                        try:
                            converted = Image.new("RGB", rgba.size, (255, 255, 255))
                            converted.paste(rgba, mask=rgba.split()[3])
                        finally:
                            rgba.close()
                    else:
                        converted = oriented.convert("RGB")
                elif image_format == "PNG" and oriented.mode in ("L", "LA", "RGB", "RGBA"):
                    converted = oriented.copy()
                elif image_format == "PNG" and oriented.mode == "P" and "transparency" not in oriented.info:
                    converted = oriented.copy()
                else:
                    target_mode = "RGBA" if has_alpha else "RGB"
                    converted = oriented.convert(target_mode)
                converted.info.clear()
                with BytesIO() as buffer:
                    converted.save(buffer, format=image_format)
                    content = buffer.getvalue()
                if len(content) > MAX_BYTES and image_format == "PNG":
                    with BytesIO() as buffer:
                        converted.save(buffer, format="PNG", optimize=True, compress_level=9)
                        retry = buffer.getvalue()
                    if len(retry) < len(content):
                        content = retry
                elif len(content) > MAX_BYTES and image_format == "WEBP":
                    with BytesIO() as buffer:
                        converted.save(buffer, format="WEBP", lossless=False, quality=75, method=6)
                        retry = buffer.getvalue()
                    if len(retry) < len(content):
                        content = retry
            finally:
                if converted is not None and converted is not oriented and converted is not original:
                    converted.close()
                if oriented is not original:
                    oriented.close()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise ValidationError({"file": "Choose a valid JPEG, PNG or WebP image."}) from None
    if len(content) > MAX_BYTES:
        raise ImageTooLarge(detail="Processed image exceeds 5 MB. Upload a smaller or compressed image.")
    return FORMATS[image_format], content


def metadata(row, index=None):
    extension = EVIDENCE_NAME.fullmatch(row.get("file_name") or "")
    if not extension:
        raise NotFound()
    label = f"Image {index}" if index else "Image"
    return {"id": str(row["name"]), "name": label, "size": row.get("file_size") or 0}


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser])
def ticket_files(request, ticket_id):
    with FrappeClient() as client:
        prefix = hashlib.sha256(ticket_id.encode()).hexdigest()[:16]
        if request.method == "GET":
            scoped_ticket(client, request.user, ticket_id, ["name"], known_status=False)
            rows = [
                row for row in client.ticket_files(ticket_id, [["file_name", "like", f"campus-{prefix}-%"]])
                if EVIDENCE_NAME.fullmatch(row.get("file_name") or "")
            ]
            return Response([metadata(row, index) for index, row in enumerate(rows, 1)])

        scoped_ticket(client, request.user, ticket_id, ["name"])
        length = request.META.get("CONTENT_LENGTH")
        if length and length.isdecimal() and int(length) > MAX_BYTES + 64 * 1024:
            raise ImageTooLarge()
        if len(request.FILES.getlist("file")) != 1:
            raise ValidationError({"file": "Upload one image per request."})
        form = ImageUpload(data=request.data)
        form.is_valid(raise_exception=True)
        uploaded = form.validated_data["file"]
        original_sha256 = digest_upload(uploaded)
        (extension, content_type), content = sanitize_image(uploaded)
        stem = f"campus-{prefix}-{form.validated_data['upload_id']}"
        filename = f"{stem}.{extension}"
        row = client.upload_ticket_image(ticket_id, filename, content, content_type, original_sha256)
        if row.get("error") == "IMAGE_LIMIT":
            raise ValidationError({"file": "This ticket already has five private images."})
        if row.get("error") == "INVALID_STATE":
            raise WorkflowConflict("INVALID_STATE")
        if row.get("error") == "IDEMPOTENCY_CONFLICT":
            raise KeyConflict()
        if "replayed" not in row or "name" not in row:
            raise FrappeUnavailable()
        return Response(metadata(row), status=200 if row["replayed"] else 201)



@api_view(["GET"])
def ticket_image(request, ticket_id, file_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", file_id):
        raise NotFound()
    with FrappeClient() as client:
        scoped_ticket(client, request.user, ticket_id, ["name"], known_status=False)
        rows = client.ticket_files(ticket_id, [["name", "=", file_id]], limit=1)
        if not rows:
            raise NotFound()
        image = EVIDENCE_NAME.fullmatch(rows[0].get("file_name") or "")
        if not image:
            raise NotFound()
        content = client.read_private_image(rows[0]["file_url"], MAX_BYTES)
    extension = image[1]
    content_type = next(mime for suffix, mime in FORMATS.values() if suffix == extension)
    return HttpResponse(content, content_type=content_type, headers={
        "Content-Disposition": f'inline; filename="evidence.{extension}"',
        "X-Content-Type-Options": "nosniff",
    })
