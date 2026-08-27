from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAuthor(BasePermission):
    """Allows access only to users with the AUTHOR role."""

    message = 'Only authors are permitted to perform this action.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_author)


class IsMember(BasePermission):
    """Allows access only to users with the MEMBER role."""

    message = 'Only members are permitted to perform this action.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_member)


class IsOwnerAuthor(BasePermission):
    """Object-level permission: an author may only modify their own book records."""

    message = 'You may only modify your own books.'

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not (user.is_authenticated and user.is_author):
            return False
        author_profile = getattr(user, 'author_profile', None)
        return bool(author_profile and obj.author_id == author_profile.id)


class IsOwnerMember(BasePermission):
    """Object-level permission: a member may only view/modify their own borrow records."""

    message = 'You may only access your own records.'

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user.is_authenticated and user.is_member):
            return False
        member_profile = getattr(user, 'member_profile', None)
        return bool(member_profile and obj.member_id == member_profile.id)


class ReadOnlyOrIsAuthor(BasePermission):
    """Anyone authenticated can read (list/retrieve) books, but only authors
    can create/update/delete them.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user.is_author)
