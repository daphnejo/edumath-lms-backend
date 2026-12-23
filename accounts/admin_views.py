from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from config.pagination import StandardResultsSetPagination
from config.permissions import IsAdminRole
from courses.models import Course, Material, Module, Question, TestResult, Topic


class AdminOverviewView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        total_users = User.objects.count()
        verified_users = User.objects.filter(is_email_verified=True).count()
        students_count = User.objects.filter(role=User.Role.STUDENT).count()
        admins_count = User.objects.filter(Q(role=User.Role.ADMIN) | Q(is_staff=True)).distinct().count()

        avg_pct = TestResult.objects.aggregate(avg=Avg("percentage"))["avg"] or 0.0

        recent_results = (
            TestResult.objects.select_related("user", "topic")
            .order_by("-created_at")[:8]
        )
        recent_users = User.objects.order_by("-date_joined")[:6]

        modules = (
            Module.objects.annotate(
                topics_count=Count("topics", distinct=True),
                questions_count=Count("topics__questions", distinct=True),
                materials_count=Count("topics__materials", distinct=True),
                attempts_count=Count("topics__test_results", distinct=True),
                avg_percentage=Avg("topics__test_results__percentage"),
            )
            .order_by("order", "id")
        )

        return Response({
            "stats": {
                "total_users": total_users,
                "verified_users": verified_users,
                "students_count": students_count,
                "admins_count": admins_count,
                "total_courses": Course.objects.count(),
                "total_modules": Module.objects.count(),
                "total_topics": Topic.objects.count(),
                "total_materials": Material.objects.count(),
                "total_questions": Question.objects.count(),
                "total_test_results": TestResult.objects.count(),
                "average_score": round(avg_pct, 1),
            },
            "recent_results": [
                {
                    "id": r.id,
                    "user_name": r.user.full_name or r.user.email,
                    "user_email": r.user.email,
                    "topic_title": r.topic.title,
                    "score": r.score,
                    "total_questions": r.total_questions,
                    "percentage": round(r.percentage, 1),
                    "created_at": r.created_at,
                }
                for r in recent_results
            ],
            "recent_users": [
                {
                    "id": u.id,
                    "full_name": u.full_name or u.email,
                    "email": u.email,
                    "role": u.role,
                    "is_email_verified": u.is_email_verified,
                    "date_joined": u.date_joined,
                }
                for u in recent_users
            ],
            "module_stats": [
                {
                    "id": m.id,
                    "title": m.title,
                    "topics_count": m.topics_count,
                    "questions_count": m.questions_count,
                    "materials_count": m.materials_count,
                    "attempts_count": m.attempts_count,
                    "avg_percentage": round(m.avg_percentage or 0.0, 1),
                }
                for m in modules
            ],
        })


class AdminUsersListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = User.objects.annotate(
            tests_count=Count("test_results", distinct=True),
            avg_percentage=Avg("test_results__percentage"),
        ).order_by("-date_joined", "-id")

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(full_name__icontains=search) | Q(email__icontains=search))

        role = request.query_params.get("role", "").strip()
        if role in ("student", "admin"):
            qs = qs.filter(role=role)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "is_email_verified": u.is_email_verified,
                "date_joined": u.date_joined,
                "tests_count": u.tests_count,
                "avg_percentage": round(u.avg_percentage, 1) if u.avg_percentage is not None else None,
            }
            for u in page
        ]
        return paginator.get_paginated_response(data)

    def post(self, request):
        from .admin_crud_views import AdminUserCreateSerializer
        serializer = AdminUserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
                "is_email_verified": user.is_email_verified,
                "date_joined": user.date_joined,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminUserDetailView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        target = get_object_or_404(User, pk=pk)

        if target.id == request.user.id:
            if request.data.get("is_active") is False or (
                "role" in request.data and request.data["role"] != target.role
            ):
                return Response(
                    {"detail": "O‘zingizning profilingizni bloklash yoki rolini o‘zgartirish mumkin emas."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        updated_fields = []
        if "full_name" in request.data:
            target.full_name = str(request.data["full_name"]).strip()
            updated_fields.append("full_name")
        if "is_email_verified" in request.data:
            target.is_email_verified = bool(request.data["is_email_verified"])
            updated_fields.append("is_email_verified")
        if "is_active" in request.data:
            target.is_active = bool(request.data["is_active"])
            updated_fields.append("is_active")
        if "role" in request.data and request.data["role"] in (User.Role.STUDENT, User.Role.ADMIN):
            target.role = request.data["role"]
            target.is_staff = target.role == User.Role.ADMIN
            updated_fields.extend(["role", "is_staff"])
        if request.data.get("password"):
            target.set_password(str(request.data["password"]))
            updated_fields.append("password")

        if updated_fields:
            target.save(update_fields=list(dict.fromkeys(updated_fields)))

        return Response({
            "id": target.id,
            "full_name": target.full_name,
            "email": target.email,
            "role": target.role,
            "is_active": target.is_active,
            "is_email_verified": target.is_email_verified,
        })

    def delete(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if target.id == request.user.id:
            return Response(
                {"detail": "O‘zingizning profilingizni o‘chirish mumkin emas."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminResultsListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = TestResult.objects.select_related("user", "topic", "topic__module").order_by("-created_at", "-id")

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(topic__title__icontains=search)
            )

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": r.id,
                "user_name": r.user.full_name or r.user.email,
                "user_email": r.user.email,
                "module_title": r.topic.module.title,
                "topic_title": r.topic.title,
                "score": r.score,
                "total_questions": r.total_questions,
                "percentage": round(r.percentage, 1),
                "created_at": r.created_at,
            }
            for r in page
        ]
        return paginator.get_paginated_response(data)


class AdminContentSummaryView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        modules = Module.objects.prefetch_related("topics").order_by("order", "id")
        topic_stats = {
            row["id"]: row
            for row in Topic.objects.annotate(
                questions_count=Count("questions", distinct=True),
                materials_count=Count("materials", distinct=True),
                attempts_count=Count("test_results", distinct=True),
                avg_percentage=Avg("test_results__percentage"),
            ).values("id", "questions_count", "materials_count", "attempts_count", "avg_percentage")
        }

        result = []
        for m in modules:
            topics_data = []
            for t in m.topics.all().order_by("order", "id"):
                st = topic_stats.get(t.id, {})
                topics_data.append({
                    "id": t.id,
                    "title": t.title,
                    "description": t.description,
                    "order": t.order,
                    "is_active": t.is_active,
                    "questions_count": st.get("questions_count", 0),
                    "materials_count": st.get("materials_count", 0),
                    "attempts_count": st.get("attempts_count", 0),
                    "avg_percentage": round(st["avg_percentage"], 1) if st.get("avg_percentage") is not None else None,
                })
            result.append({
                "id": m.id,
                "title": m.title,
                "description": m.description,
                "order": m.order,
                "topics": topics_data,
            })

        return Response(result)
