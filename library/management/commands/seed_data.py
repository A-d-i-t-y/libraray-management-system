from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from library.models import Author, Book, Member, BorrowRecord


class Command(BaseCommand):
    help = 'Seed the database with demo authors, members, books and borrow records.'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Seeding demo data...')

        # --- Superuser -------------------------------------------------
        if not User.objects.filter(email='admin@example.com').exists():
            User.objects.create_superuser(
                username='admin@example.com', email='admin@example.com',
                password='Admin@123', role=User.Role.AUTHOR,
            )
            self.stdout.write(self.style.SUCCESS('Created superuser admin@example.com / Admin@123'))

        # --- Authors -----------------------------------------------------
        authors_data = [
            {
                'email': 'author@example.com', 'name': 'Jane Austen',
                'password': 'Author@123', 'biography': 'Celebrated novelist of English literature.',
            },
            {
                'email': 'george.orwell@example.com', 'name': 'George Orwell',
                'password': 'Author@123', 'biography': 'Author known for dystopian fiction.',
            },
        ]
        authors = []
        for data in authors_data:
            user, created = User.objects.get_or_create(
                email=data['email'],
                defaults={'username': data['email'], 'role': User.Role.AUTHOR, 'first_name': data['name']},
            )
            if created:
                user.set_password(data['password'])
                user.save()
            author, _ = Author.objects.get_or_create(
                email=data['email'],
                defaults={'name': data['name'], 'biography': data['biography'], 'user': user},
            )
            authors.append(author)

        # --- Members -------------------------------------------------------
        members_data = [
            {'email': 'member@example.com', 'name': 'Alice Johnson', 'password': 'Member@123', 'phone': '555-0100'},
            {'email': 'bob.smith@example.com', 'name': 'Bob Smith', 'password': 'Member@123', 'phone': '555-0101'},
        ]
        members = []
        for data in members_data:
            user, created = User.objects.get_or_create(
                email=data['email'],
                defaults={'username': data['email'], 'role': User.Role.MEMBER, 'first_name': data['name']},
            )
            if created:
                user.set_password(data['password'])
                user.save()
            member, _ = Member.objects.get_or_create(
                email=data['email'],
                defaults={'name': data['name'], 'phone': data['phone'], 'user': user},
            )
            members.append(member)

        # --- Books ---------------------------------------------------------
        books_data = [
            {'title': 'Pride and Prejudice', 'isbn': '9780141439518', 'author': authors[0], 'category': 'Classic', 'total_copies': 4},
            {'title': 'Emma', 'isbn': '9780141439587', 'author': authors[0], 'category': 'Classic', 'total_copies': 3},
            {'title': '1984', 'isbn': '9780451524935', 'author': authors[1], 'category': 'Dystopian', 'total_copies': 5},
            {'title': 'Animal Farm', 'isbn': '9780451526342', 'author': authors[1], 'category': 'Dystopian', 'total_copies': 2},
        ]
        books = []
        for data in books_data:
            book, _ = Book.objects.get_or_create(
                isbn=data['isbn'],
                defaults={
                    'title': data['title'], 'author': data['author'], 'category': data['category'],
                    'total_copies': data['total_copies'], 'available_copies': data['total_copies'],
                },
            )
            books.append(book)

        # --- Borrow records --------------------------------------------------
        if not BorrowRecord.objects.exists():
            now = timezone.now()

            # Active borrow, not due yet
            b1 = books[0]
            b1.available_copies -= 1
            b1.save(update_fields=['available_copies'])
            BorrowRecord.objects.create(
                book=b1, member=members[0], borrowed_date=now - timedelta(days=2),
                due_date=now + timedelta(days=12), status=BorrowRecord.Status.BORROWED,
            )

            # Overdue borrow
            b2 = books[2]
            b2.available_copies -= 1
            b2.save(update_fields=['available_copies'])
            BorrowRecord.objects.create(
                book=b2, member=members[1], borrowed_date=now - timedelta(days=20),
                due_date=now - timedelta(days=6), status=BorrowRecord.Status.OVERDUE,
            )

            # Returned borrow (history example)
            b3 = books[1]
            BorrowRecord.objects.create(
                book=b3, member=members[0], borrowed_date=now - timedelta(days=30),
                due_date=now - timedelta(days=16), returned_date=now - timedelta(days=18),
                status=BorrowRecord.Status.RETURNED,
            )

        self.stdout.write(self.style.SUCCESS('Demo data seeded successfully.'))
        self.stdout.write('Author login: author@example.com / Author@123')
        self.stdout.write('Member login: member@example.com / Member@123')
