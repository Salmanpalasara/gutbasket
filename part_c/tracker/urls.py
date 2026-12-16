from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("tickets/<str:ticket_id>/reply/", views.send_ticket_reply, name="send_ticket_reply"),
]
