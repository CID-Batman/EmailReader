from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("logout", views.logout_view),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("fetch-emails/", views.fetch_emails, name="fetch_emails"),
    path("click/", views.button_click_view, name="button_click"),
    path("add-query/", views.add_query, name="add_query"),
    path('view-pdf/<int:email_id>/', views.view_pdf, name='view_pdf'),
]