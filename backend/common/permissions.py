from rest_framework.permissions import BasePermission, SAFE_METHODS
from apps.accounts.models import UserRole


class IsTourist(BasePermission):
    message = "Only tourists can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.TOURIST
        )


class IsVendor(BasePermission):
    message = "Only Vendors can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.VENDOR
        )


class IsAdmin(BasePermission):
    message = "Only Admins can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.role == UserRole.ADMIN or request.user.is_superuser)
        )


class IsTouristOrAdmin(BasePermission):
    message = "Only tourists or admin can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.role in (UserRole.TOURIST, UserRole.ADMIN)
                or request.user.is_superuser
            )
        )

class IsVendorOrAdmin(BasePermission):
    message = "Only tourists or admin can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.role in (UserRole.VENDOR, UserRole.ADMIN)
                or request.user.is_superuser
            )
        )

class IsOwnerOrAdmin(BasePermission):
    message = "You do not have permission to access this object."\

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role == UserRole.ADMIN or request.user.is_superuser:
            return True

        owner = getattr(obj, 'user', None) or getattr(obj, 'owner', None)
        return owner == request.user
    
        # return obj.owner == request.user

class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS