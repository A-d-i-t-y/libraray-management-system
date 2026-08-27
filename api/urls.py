from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

router = DefaultRouter()
router.register('authors', views.AuthorViewSet, basename='author')
router.register('books', views.BookViewSet, basename='book')
router.register('members', views.MemberViewSet, basename='member')

urlpatterns = [
    # Auth
    path('auth/register/', views.RegisterView.as_view(), name='auth-register'),
    path('auth/login/', views.LoginView.as_view(), name='auth-login'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='auth-token-refresh'),
    path('auth/me/', views.current_user_view, name='auth-me'),

    # Borrow / return
    path('borrow/', views.BorrowCreateView.as_view(), name='borrow-create'),
    path('borrow/overdue/', views.OverdueListView.as_view(), name='borrow-overdue'),
    path('borrow/<int:pk>/return/', views.BorrowReturnView.as_view(), name='borrow-return'),

    # Member history
    path('members/<int:pk>/borrow-history/', views.MemberBorrowHistoryView.as_view(), name='member-borrow-history'),

    # Dashboard
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),

    path('', include(router.urls)),
]
