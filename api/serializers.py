from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.models import User
from library.models import Author, Book, Member, BorrowRecord


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)
    role = serializers.ChoiceField(choices=User.Role.choices)
    biography = serializers.CharField(required=False, allow_blank=True, default='')
    phone = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value

    def validate(self, attrs):
        if attrs['role'] == User.Role.MEMBER and Member.objects.filter(email__iexact=attrs['email']).exists():
            raise serializers.ValidationError({'email': 'A member with this email already exists.'})
        if attrs['role'] == User.Role.AUTHOR and Author.objects.filter(email__iexact=attrs['email']).exists():
            raise serializers.ValidationError({'email': 'An author with this email already exists.'})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data['email']
        role = validated_data['role']
        password = validated_data['password']
        name = validated_data['name']

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            role=role,
            first_name=name,
        )

        if role == User.Role.AUTHOR:
            Author.objects.create(
                user=user, name=name, email=email,
                biography=validated_data.get('biography', ''),
            )
        else:
            Member.objects.create(
                user=user, name=name, email=email,
                phone=validated_data.get('phone', ''),
            )
        return user


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'role', 'first_name')


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Login using email + password, returning role/profile info alongside tokens."""

    username_field = User.USERNAME_FIELD

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['role'] = user.role
        token['email'] = user.email
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['role'] = self.user.role
        data['email'] = self.user.email
        data['name'] = self.user.first_name
        if self.user.is_author and hasattr(self.user, 'author_profile'):
            data['author_id'] = self.user.author_profile.id
        if self.user.is_member and hasattr(self.user, 'member_profile'):
            data['member_id'] = self.user.member_profile.id
        return data


# ---------------------------------------------------------------------------
# Core resources
# ---------------------------------------------------------------------------

class AuthorSerializer(serializers.ModelSerializer):
    total_books = serializers.SerializerMethodField()

    class Meta:
        model = Author
        fields = ('id', 'name', 'email', 'biography', 'created_at', 'total_books')
        read_only_fields = ('id', 'created_at')

    def get_total_books(self, obj):
        return obj.books.count()


class BookSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.name', read_only=True)
    borrowed_copies = serializers.IntegerField(read_only=True)

    class Meta:
        model = Book
        fields = (
            'id', 'title', 'isbn', 'author', 'author_name', 'category',
            'total_copies', 'available_copies', 'borrowed_copies', 'created_at',
        )
        # `author` is inferred server-side from the logged-in author in
        # BookViewSet.perform_create (mirroring how the member is inferred
        # on borrow), so it must never be a required client-supplied field.
        read_only_fields = ('id', 'created_at', 'available_copies', 'author')

    def validate_isbn(self, value):
        qs = Book.objects.filter(isbn=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A book with this ISBN already exists.')
        return value

    def validate_total_copies(self, value):
        if value < 1:
            raise serializers.ValidationError('total_copies must be at least 1.')
        return value

    def validate(self, attrs):
        total_copies = attrs.get('total_copies', getattr(self.instance, 'total_copies', None))
        if self.instance is not None and 'total_copies' in attrs:
            currently_borrowed = self.instance.total_copies - self.instance.available_copies
            if total_copies < currently_borrowed:
                raise serializers.ValidationError({
                    'total_copies': (
                        f'Cannot set total_copies below the {currently_borrowed} '
                        'copies that are currently borrowed.'
                    )
                })
        return attrs

    def create(self, validated_data):
        # available_copies always starts equal to total_copies on creation.
        validated_data['available_copies'] = validated_data['total_copies']
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if 'total_copies' in validated_data:
            currently_borrowed = instance.total_copies - instance.available_copies
            instance.available_copies = validated_data['total_copies'] - currently_borrowed
        return super().update(instance, validated_data)


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = Member
        fields = ('id', 'name', 'email', 'phone', 'membership_date', 'active_status')
        read_only_fields = ('id', 'membership_date')

    def validate_email(self, value):
        qs = Member.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A member with this email already exists.')
        return value


class BorrowRecordSerializer(serializers.ModelSerializer):
    book_title = serializers.CharField(source='book.title', read_only=True)
    member_name = serializers.CharField(source='member.name', read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = BorrowRecord
        fields = (
            'id', 'book', 'book_title', 'member', 'member_name',
            'borrowed_date', 'due_date', 'returned_date', 'status', 'is_overdue',
        )
        read_only_fields = (
            'id', 'member', 'borrowed_date', 'due_date', 'returned_date', 'status',
        )


class BorrowCreateSerializer(serializers.Serializer):
    book = serializers.PrimaryKeyRelatedField(queryset=Book.objects.all())

    def validate(self, attrs):
        request = self.context['request']
        member = getattr(request.user, 'member_profile', None)
        if member is None:
            raise serializers.ValidationError('Only members may borrow books.')
        if not member.active_status:
            raise serializers.ValidationError('Inactive members cannot borrow books.')

        book = attrs['book']
        if book.available_copies <= 0:
            raise serializers.ValidationError('No copies available for this book.')

        active_record = BorrowRecord.objects.filter(
            book=book, member=member, status=BorrowRecord.Status.BORROWED,
        ).exists()
        if active_record:
            raise serializers.ValidationError('You already have an active borrow record for this book.')

        attrs['member'] = member
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        book = Book.objects.select_for_update().get(pk=validated_data['book'].pk)
        if book.available_copies <= 0:
            raise serializers.ValidationError('No copies available for this book.')

        book.available_copies -= 1
        book.save(update_fields=['available_copies'])

        record = BorrowRecord.objects.create(
            book=book,
            member=validated_data['member'],
            borrowed_date=timezone.now(),
            due_date=timezone.now() + timezone.timedelta(days=14),
            status=BorrowRecord.Status.BORROWED,
        )
        return record
