from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .admin_crud_views import (
    AdminCourseViewSet,
    AdminGlossaryViewSet,
    AdminMaterialViewSet,
    AdminModuleViewSet,
    AdminQuestionViewSet,
    AdminReferenceViewSet,
    AdminResultDeleteViewSet,
    AdminTopicViewSet,
)
from .admin_upload_views import AdminMaterialFileUploadView
from .admin_views import (
    AdminContentSummaryView,
    AdminOverviewView,
    AdminResultsListView,
    AdminUserDetailView,
    AdminUsersListView,
)

router = DefaultRouter()
router.register("courses", AdminCourseViewSet, basename="admin-courses")
router.register("modules", AdminModuleViewSet, basename="admin-modules")
router.register("topics", AdminTopicViewSet, basename="admin-topics")
router.register("materials", AdminMaterialViewSet, basename="admin-materials")
router.register("questions", AdminQuestionViewSet, basename="admin-questions")
router.register("glossary", AdminGlossaryViewSet, basename="admin-glossary")
router.register("references", AdminReferenceViewSet, basename="admin-references")
router.register("results-manage", AdminResultDeleteViewSet, basename="admin-results-manage")

urlpatterns = [
    path("overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("users/", AdminUsersListView.as_view(), name="admin-users"),
    path("users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("results/", AdminResultsListView.as_view(), name="admin-results"),
    path("content/", AdminContentSummaryView.as_view(), name="admin-content"),
    path("materials/upload/", AdminMaterialFileUploadView.as_view(), name="admin-material-upload"),
    path("", include(router.urls)),
]
