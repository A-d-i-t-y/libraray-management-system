from django.contrib import admin

from .models import Author, Book, Member, BorrowRecord


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'email', 'created_at')
    search_fields = ('name', 'email')
    ordering = ('name',)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'isbn', 'author', 'category', 'total_copies', 'available_copies', 'created_at')
    list_filter = ('category', 'author')
    search_fields = ('title', 'isbn')
    ordering = ('-created_at',)


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'email', 'phone', 'membership_date', 'active_status')
    list_filter = ('active_status',)
    search_fields = ('name', 'email')
    ordering = ('name',)


@admin.register(BorrowRecord)
class BorrowRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'book', 'member', 'borrowed_date', 'due_date', 'returned_date', 'status')
    list_filter = ('status',)
    search_fields = ('book__title', 'member__name')
    ordering = ('-borrowed_date',)
