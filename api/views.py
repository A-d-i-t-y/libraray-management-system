from django.db import transaction
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, status, viewsets, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from library.models import Author, Book, Member, BorrowRecord
from .permissions import IsAuthor, IsMember, IsOwnerAuthor, IsOwnerMember, ReadOnlyOrIsAuthor
from .serializers import (
    RegisterSerializer, UserSerializer, CustomTokenObtainPairSerializer,
    AuthorSerializer, BookSerializer, MemberSerializer,
    BorrowRecordSerializer, BorrowCreateSerializer,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]


# ---------------------------------------------------------------------------
# Authors
# ---------------------------------------------------------------------------

class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'email']
    ordering_fields = ['name', 'created_at']

    def get_permissions(self):
        if self.request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return [IsAuthenticated(), IsAuthor()]
        return [IsAuthenticated()]


# ---------------------------------------------------------------------------
# Books
# ---------------------------------------------------------------------------

class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.select_related('author').all()
    serializer_class = BookSerializer
    permission_classes = [ReadOnlyOrIsAuthor, IsOwnerAuthor]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'author']
    search_fields = ['title', 'isbn', 'category']
    ordering_fields = ['title', 'created_at', 'total_copies']

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # Authors only ever see/manage their own catalogue - both when
        # browsing their "My Books" list and when editing/deleting a book.
        # Members can browse the full catalogue of available books.
        if user.is_authenticated and user.is_author and self.action in (
            'list', 'retrieve', 'update', 'partial_update', 'destroy',
        ):
            author_profile = getattr(user, 'author_profile', None)
            qs = qs.filter(author=author_profile) if author_profile else qs.none()
        return qs

    def perform_create(self, serializer):
        author_profile = getattr(self.request.user, 'author_profile', None)
        serializer.save(author=author_profile)


# ---------------------------------------------------------------------------
# Members
# ---------------------------------------------------------------------------

class MemberViewSet(viewsets.ModelViewSet):
    queryset = Member.objects.all()
    serializer_class = MemberSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'email']
    ordering_fields = ['name', 'membership_date']

    def get_permissions(self):
        if self.request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return [IsAuthenticated(), IsAuthor()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # Members may only ever retrieve their own record via list/retrieve.
        if user.is_authenticated and user.is_member:
            member_profile = getattr(user, 'member_profile', None)
            qs = qs.filter(pk=member_profile.pk) if member_profile else qs.none()
        return qs


class MemberBorrowHistoryView(generics.ListAPIView):
    serializer_class = BorrowRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        member_id = self.kwargs['pk']
        user = self.request.user

        if user.is_member:
            member_profile = getattr(user, 'member_profile', None)
            if not member_profile or member_profile.pk != int(member_id):
                return BorrowRecord.objects.none()
        elif not user.is_author:
            return BorrowRecord.objects.none()

        return BorrowRecord.objects.filter(member_id=member_id).select_related('book', 'member')


# ---------------------------------------------------------------------------
# Borrow / Return
# ---------------------------------------------------------------------------

class BorrowCreateView(APIView):
    permission_classes = [IsAuthenticated, IsMember]

    def post(self, request):
        serializer = BorrowCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        record = serializer.save()
        return Response(BorrowRecordSerializer(record).data, status=status.HTTP_201_CREATED)


class BorrowReturnView(APIView):
    permission_classes = [IsAuthenticated, IsMember]

    @transaction.atomic
    def post(self, request, pk):
        try:
            record = BorrowRecord.objects.select_for_update().select_related('book', 'member').get(pk=pk)
        except BorrowRecord.DoesNotExist:
            return Response({'detail': 'Borrow record not found.'}, status=status.HTTP_404_NOT_FOUND)

        member_profile = getattr(request.user, 'member_profile', None)
        if not member_profile or record.member_id != member_profile.id:
            return Response(
                {'detail': 'You may only return your own borrowed books.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if record.status == BorrowRecord.Status.RETURNED:
            return Response({'detail': 'This record has already been returned.'}, status=status.HTTP_409_CONFLICT)

        record.status = BorrowRecord.Status.RETURNED
        record.returned_date = timezone.now()
        record.save(update_fields=['status', 'returned_date'])

        book = Book.objects.select_for_update().get(pk=record.book_id)
        book.available_copies = min(book.available_copies + 1, book.total_copies)
        book.save(update_fields=['available_copies'])

        return Response(BorrowRecordSerializer(record).data, status=status.HTTP_200_OK)


class OverdueListView(generics.ListAPIView):
    serializer_class = BorrowRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Mark stale BORROWED records as OVERDUE lazily, then return them.
        now = timezone.now()
        BorrowRecord.objects.filter(
            status=BorrowRecord.Status.BORROWED, due_date__lt=now,
        ).update(status=BorrowRecord.Status.OVERDUE)

        user = self.request.user
        qs = BorrowRecord.objects.filter(status=BorrowRecord.Status.OVERDUE).select_related('book', 'member')

        if user.is_member:
            member_profile = getattr(user, 'member_profile', None)
            qs = qs.filter(member=member_profile) if member_profile else qs.none()
        elif user.is_author:
            author_profile = getattr(user, 'author_profile', None)
            qs = qs.filter(book__author=author_profile) if author_profile else qs.none()
        return qs


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        now = timezone.now()

        if user.is_author:
            author_profile = getattr(user, 'author_profile', None)
            if not author_profile:
                return Response({'detail': 'Author profile not found.'}, status=status.HTTP_404_NOT_FOUND)

            books = Book.objects.filter(author=author_profile)
            total_books = books.count()
            total_copies = sum(b.total_copies for b in books)
            available_copies = sum(b.available_copies for b in books)
            borrowed_copies = total_copies - available_copies
            recent_activity = BorrowRecord.objects.filter(
                book__author=author_profile,
            ).select_related('book', 'member').order_by('-borrowed_date')[:10]

            return Response({
                'role': 'AUTHOR',
                'total_books': total_books,
                'total_copies': total_copies,
                'available_copies': available_copies,
                'borrowed_copies': borrowed_copies,
                'recent_borrowing_activity': BorrowRecordSerializer(recent_activity, many=True).data,
            })

        elif user.is_member:
            member_profile = getattr(user, 'member_profile', None)
            if not member_profile:
                return Response({'detail': 'Member profile not found.'}, status=status.HTTP_404_NOT_FOUND)

            BorrowRecord.objects.filter(
                member=member_profile, status=BorrowRecord.Status.BORROWED, due_date__lt=now,
            ).update(status=BorrowRecord.Status.OVERDUE)

            records = BorrowRecord.objects.filter(member=member_profile)
            currently_borrowed = records.filter(status=BorrowRecord.Status.BORROWED).count()
            overdue_books = records.filter(status=BorrowRecord.Status.OVERDUE).count()
            returned_books = records.filter(status=BorrowRecord.Status.RETURNED).count()
            total_borrowed = records.count()

            return Response({
                'role': 'MEMBER',
                'currently_borrowed': currently_borrowed,
                'overdue_books': overdue_books,
                'total_borrowed': total_borrowed,
                'returned_books': returned_books,
            })

        return Response({'detail': 'Unknown role.'}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user_view(request):
    return Response(UserSerializer(request.user).data)
