"""Native admin, account lifecycle and file acceptance. All account edits roll back."""
import io
import os
from pathlib import Path
import sys
from uuid import uuid4

from live_http import PASSWORDS, ROOT

runtime = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve().parents[4]
assert runtime.name in {"runtime-m3-verify", "runtime-fix-verify"}, "Use a disposable runtime for access checks."
sys.path.insert(0,str(ROOT/"backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django
django.setup()
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import Client
from PIL import Image, PngImagePlugin
from rest_framework.exceptions import ValidationError as InvalidImage

from accounts.models import User
from tickets.evidence import sanitize_image, ImageTooLarge


def upload(data):
    return SimpleUploadedFile("fictional.png",data,content_type="image/png")


def png(size):
    file=io.BytesIO()
    Image.new("1",size).save(file,format="PNG")
    return file.getvalue()


for size in ((8193,1),(5000,4100)):
    try:
        sanitize_image(upload(png(size)))
    except InvalidImage:
        pass
    else:
        raise AssertionError(size)
try:
    sanitize_image(upload(b"X"*(5*1024**2+1)))
except ImageTooLarge:
    pass
else:
    raise AssertionError("Oversize image accepted.")
with io.BytesIO() as output:
    Image.new("RGB",(5,5),"red").save(output,format="WEBP",save_all=True,
        append_images=[Image.new("RGB",(5,5),"green")],duration=100)
    try:
        sanitize_image(upload(output.getvalue()))
    except InvalidImage:
        pass
    else:
        raise AssertionError("Animated image accepted.")
with io.BytesIO() as output:
    meta=PngImagePlugin.PngInfo()
    meta.add_text("Comment","Fictional private metadata")
    Image.new("RGB",(8,8),"red").save(output,format="PNG",pnginfo=meta)
    _,clean=sanitize_image(upload(output.getvalue()))
    assert not Image.open(io.BytesIO(clean)).info
print("File sanitation rejected excess edge, pixels, bytes and animation. Metadata stripped.")

with transaction.atomic():
    users={name:User.objects.get(email=name+"@example.com") for name in ("student01","staff01","admin01","support01")}
    client=Client(HTTP_HOST="localhost")
    for name,user in users.items():
        client.force_login(user)
        assert client.get("/api/health/").status_code==(403 if name=="admin01" else 200)
        response=client.get("/admin/accounts/user/?q=student01")
        assert response.status_code==(200 if name=="admin01" else 302)
        if name=="admin01":
            assert b"student01@example.com" in response.content and b"Campus Helpdesk" in response.content
            assert b"student01@example.com" not in client.get("/admin/accounts/user/?department=Arts").content
            edit=client.get(f"/admin/accounts/user/{users['student01'].pk}/change/")
            assert edit.status_code == 200
            assert b'name="uuid"' not in edit.content
            assert PASSWORDS["student01"].encode() not in edit.content
        else:
            assert not user.is_staff
    student=users["student01"]
    identifier=student.uuid
    student.uuid=uuid4()
    try:
        student.save()
    except ValidationError:
        pass
    else:
        raise AssertionError("Changed requester UUID accepted.")
    student.uuid=identifier
    client.force_login(student)
    student.groups.add(Group.objects.get(name="Staff"))
    assert set(client.get("/api/me/").json()["groups"])=={"Student","Staff"}
    student.is_active=False
    student.save(update_fields=["is_active"])
    assert client.get("/api/me/").status_code==403
    student.refresh_from_db()
    assert student.uuid==identifier
    transaction.set_rollback(True)
print("Admin search, department filter, restricted admin access, safe password, immutable UUID, union and deactivation passed.")
