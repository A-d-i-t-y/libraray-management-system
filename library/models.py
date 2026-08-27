from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Author(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='author_profile', null=True, blank=True,
    )
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    biography = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=255)
    isbn = models.CharField(max_length=20, unique=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name='books')
    category = models.CharField(max_length=100, blank=True, default='General')
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.isbn})"

    def clean(self):
        if self.total_copies < 1:
            raise ValidationError({'total_copies': 'total_copies must be at least 1.'})
        if self.available_copies < 0:
            raise ValidationError({'available_copies': 'available_copies cannot be negative.'})
        if self.available_copies > self.total_copies:
            raise ValidationError({'available_copies': 'available_copies cannot exceed total_copies.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def borrowed_copies(self):
        return self.total_copies - self.available_copies


class Member(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='member_profile', null=True, blank=True,
    )
    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True, default='')
    membership_date = models.DateField(auto_now_add=True)
    active_status = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class BorrowRecord(models.Model):
    class Status(models.TextChoices):
        BORROWED = 'BORROWED', 'Borrowed'
        RETURNED = 'RETURNED', 'Returned'
        OVERDUE = 'OVERDUE', 'Overdue'

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='borrow_records')
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='borrow_records')
    borrowed_date = models.DateTimeField(default=timezone.now)
    due_date = models.DateTimeField()
    returned_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.BORROWED)

    class Meta:
        ordering = ['-borrowed_date']

    def __str__(self):
        return f"{self.member.name} - {self.book.title} ({self.status})"

    @property
    def is_overdue(self):
        return self.status == self.Status.BORROWED and self.due_date < timezone.now()
