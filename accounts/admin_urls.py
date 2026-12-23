from django.urls import path

from .admin_views import (
    AdminContentSummaryView,
    AdminOverviewView,
    AdminResultsListView,
    AdminUserDetailView,
    AdminUsersListView,
)

urlpatterns = [
    path("overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("users/", AdminUsersListView.as_view(), name="admin-users"),
    path("users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("results/", AdminResultsListView.as_view(), name="admin-results"),
    path("content/", AdminContentSummaryView.as_view(), name="admin-content"),
]
