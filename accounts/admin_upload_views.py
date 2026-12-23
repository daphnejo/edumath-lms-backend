import mimetypes
import os
import re
import uuid
import requests
from django.conf import settings
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import IsAdminRole
from courses.models import Topic

MAX_UPLOAD_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


def _sanitize_filename(name: str) -> str:
    base, ext = os.path.splitext(name)
    safe_base = re.sub(r"[^a-zA-Z0-9._-]+", "-", base).strip("-._") or "file"
    safe_ext = re.sub(r"[^a-zA-Z0-9.]+", "", ext.lower())[:12]
    return f"{safe_base[:80]}{safe_ext}"


class AdminMaterialFileUploadView(APIView):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        supabase_url = getattr(settings, "SUPABASE_URL", "").rstrip("/")
        service_key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")
        bucket = getattr(settings, "SUPABASE_STORAGE_BUCKET", "edumath-materials")

        if not supabase_url or not service_key:
            return Response(
                {
                    "detail": (
                        "Serverda SUPABASE_URL yoki SUPABASE_SERVICE_ROLE_KEY sozlanmagan. "
                        "Iltimos, Render environment variables ga qo‘shing."
                    )
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response(
                {"detail": "Yuklash uchun fayl tanlanmagan."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if uploaded.size > MAX_UPLOAD_SIZE_BYTES:
            return Response(
                {"detail": "Fayl hajmi 50 MB dan oshmasligi kerak."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        safe_name = _sanitize_filename(uploaded.name)
        unique_name = f"{uuid.uuid4().hex[:8]}-{safe_name}"

        folder = "uploads"
        topic_id = request.data.get("topic_id")
        if topic_id:
            topic = Topic.objects.select_related("module").filter(pk=topic_id).first()
            if topic:
                folder = f"module-{topic.module.order}/topic-{topic.order}"

        storage_path = f"{folder}/{unique_name}"
        content_type = uploaded.content_type or mimetypes.guess_type(uploaded.name)[0] or "application/octet-stream"

        upload_url = f"{supabase_url}/storage/v1/object/{bucket}/{storage_path}"
        headers = {
            "Authorization": f"Bearer {service_key}",
            "apikey": service_key,
            "Content-Type": content_type,
            "x-upsert": "true",
        }

        try:
            resp = requests.post(upload_url, data=uploaded.read(), headers=headers, timeout=120)
        except requests.RequestException as exc:
            return Response(
                {"detail": f"Supabase Storage bilan bog‘lanishda xatolik: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if resp.status_code not in (200, 201):
            return Response(
                {"detail": f"Supabase yuklash xatosi ({resp.status_code}): {resp.text[:300]}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        public_url = f"{supabase_url}/storage/v1/object/public/{bucket}/{storage_path}"
        return Response(
            {
                "url": public_url,
                "filename": uploaded.name,
                "storage_path": storage_path,
                "size": uploaded.size,
                "content_type": content_type,
            },
            status=status.HTTP_201_CREATED,
        )
