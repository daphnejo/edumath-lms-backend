from rest_framework import permissions


class IsAdminOrReadOnly(permissions.BasePermission):
    """
    Read-only requests are allowed for everyone.
    Write requests are allowed only for admin users.
    """

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True

        return bool(request.user and request.user.is_staff)


class IsAdminRole(permissions.BasePermission):
    """
    Allows access strictly to authenticated users with role='admin' or is_staff=True.
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (getattr(user, "role", None) == "admin" or user.is_staff)
        )