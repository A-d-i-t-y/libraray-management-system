from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from library.models import Author, Book, Member, BorrowRecord


class BaseTestCase(APITestCase):
    def setUp(self):
        # Author 1
        self.author_user = User.objects.create_user(
            username='author1@example.com', email='author1@example.com',
            password='Author@123', role=User.Role.AUTHOR,
        )
        self.author = Author.objects.create(user=self.author_user, name='Author One', email='author1@example.com')

        # Author 2 (for cross-author permission tests)
        self.author_user2 = User.objects.create_user(
            username='author2@example.com', email='author2@example.com',
            password='Author@123', role=User.Role.AUTHOR,
        )
        self.author2 = Author.objects.create(user=self.author_user2, name='Author Two', email='author2@example.com')

        # Member 1
        self.member_user = User.objects.create_user(
            username='member1@example.com', email='member1@example.com',
            password='Member@123', role=User.Role.MEMBER,
        )
        self.member = Member.objects.create(user=self.member_user, name='Member One', email='member1@example.com')

        # Member 2
        self.member_user2 = User.objects.create_user(
            username='member2@example.com', email='member2@example.com',
            password='Member@123', role=User.Role.MEMBER,
        )
        self.member2 = Member.objects.create(user=self.member_user2, name='Member Two', email='member2@example.com')

        self.book = Book.objects.create(
            title='Test Book', isbn='1111111111', author=self.author,
            category='Fiction', total_copies=2, available_copies=2,
        )

    def auth(self, user):
        self.client.force_authenticate(user=user)


class AuthenticationTests(BaseTestCase):
    def test_registration(self):
        self.client.force_authenticate(user=None)
        url = reverse('auth-register')
        payload = {
            'name': 'New Member', 'email': 'newmember@example.com',
            'password': 'Password123', 'role': 'MEMBER', 'phone': '555-1234',
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Member.objects.filter(email='newmember@example.com').exists())

    def test_login_success(self):
        url = reverse('auth-login')
        response = self.client.post(url, {'email': 'member1@example.com', 'password': 'Member@123'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertEqual(response.data['role'], 'MEMBER')

    def test_login_invalid_credentials(self):
        url = reverse('auth-login')
        response = self.client.post(url, {'email': 'member1@example.com', 'password': 'wrong'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_protected_endpoint_requires_jwt(self):
        self.client.force_authenticate(user=None)
        url = reverse('dashboard')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class BookTests(BaseTestCase):
    def test_author_create_book(self):
        self.auth(self.author_user)
        url = reverse('book-list')
        payload = {'title': 'New Book', 'isbn': '2222222222', 'author': self.author.id, 'category': 'Sci-Fi', 'total_copies': 3}
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['available_copies'], 3)

    def test_author_update_own_book(self):
        self.auth(self.author_user)
        url = reverse('book-detail', args=[self.book.id])
        response = self.client.patch(url, {'title': 'Updated Title'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.book.refresh_from_db()
        self.assertEqual(self.book.title, 'Updated Title')

    def test_author_cannot_modify_another_authors_book(self):
        self.auth(self.author_user2)
        url = reverse('book-detail', args=[self.book.id])
        response = self.client.patch(url, {'title': 'Hacked'}, format='json')
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_isbn_uniqueness(self):
        self.auth(self.author_user)
        url = reverse('book-list')
        payload = {'title': 'Dup', 'isbn': self.book.isbn, 'author': self.author.id, 'total_copies': 1}
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_copies_validation(self):
        self.auth(self.author_user)
        url = reverse('book-list')
        payload = {'title': 'Bad Copies', 'isbn': '3333333333', 'author': self.author.id, 'total_copies': 0}
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_member_cannot_create_book(self):
        self.auth(self.member_user)
        url = reverse('book-list')
        payload = {'title': 'X', 'isbn': '4444444444', 'author': self.author.id, 'total_copies': 1}
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class BorrowTests(BaseTestCase):
    def test_successful_borrow(self):
        self.auth(self.member_user)
        url = reverse('borrow-create')
        response = self.client.post(url, {'book': self.book.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)

    def test_cannot_borrow_unavailable_book(self):
        self.book.available_copies = 0
        self.book.save(update_fields=['available_copies'])
        self.auth(self.member_user)
        response = self.client.post(reverse('borrow-create'), {'book': self.book.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inactive_member_cannot_borrow(self):
        self.member.active_status = False
        self.member.save(update_fields=['active_status'])
        self.auth(self.member_user)
        response = self.client.post(reverse('borrow-create'), {'book': self.book.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_same_member_cannot_borrow_same_book_twice(self):
        self.auth(self.member_user)
        self.client.post(reverse('borrow-create'), {'book': self.book.id}, format='json')
        response = self.client.post(reverse('borrow-create'), {'book': self.book.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_available_copies_decrease(self):
        self.auth(self.member_user)
        self.client.post(reverse('borrow-create'), {'book': self.book.id}, format='json')
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)


class ReturnTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.record = BorrowRecord.objects.create(
            book=self.book, member=self.member,
            borrowed_date=timezone.now(), due_date=timezone.now() + timedelta(days=14),
            status=BorrowRecord.Status.BORROWED,
        )
        self.book.available_copies -= 1
        self.book.save(update_fields=['available_copies'])

    def test_successful_return(self):
        self.auth(self.member_user)
        url = reverse('borrow-return', args=[self.record.id])
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.record.refresh_from_db()
        self.assertEqual(self.record.status, BorrowRecord.Status.RETURNED)

    def test_available_copies_increase(self):
        self.auth(self.member_user)
        self.client.post(reverse('borrow-return', args=[self.record.id]))
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 2)

    def test_cannot_return_twice(self):
        self.auth(self.member_user)
        url = reverse('borrow-return', args=[self.record.id])
        self.client.post(url)
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_member_cannot_return_others_record(self):
        self.auth(self.member_user2)
        url = reverse('borrow-return', args=[self.record.id])
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class OverdueTests(BaseTestCase):
    def test_overdue_record_appears(self):
        BorrowRecord.objects.create(
            book=self.book, member=self.member,
            borrowed_date=timezone.now() - timedelta(days=20),
            due_date=timezone.now() - timedelta(days=6),
            status=BorrowRecord.Status.BORROWED,
        )
        self.auth(self.member_user)
        response = self.client.get(reverse('borrow-overdue'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)


class PermissionTests(BaseTestCase):
    def test_author_cannot_borrow(self):
        self.auth(self.author_user)
        response = self.client.post(reverse('borrow-create'), {'book': self.book.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_cannot_update_book(self):
        self.auth(self.member_user)
        url = reverse('book-detail', args=[self.book.id])
        response = self.client.patch(url, {'title': 'x'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_member_cannot_view_another_members_history(self):
        self.auth(self.member_user2)
        url = reverse('member-borrow-history', args=[self.member.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']) if 'results' in response.data else len(response.data), 0)
