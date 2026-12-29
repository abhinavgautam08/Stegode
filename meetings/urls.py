from django.urls import path
from . import views

app_name = 'meetings'

urlpatterns = [
    path('', views.index, name='index'),
    path('new/', views.create_meeting, name='create'),
    path('<str:code>/', views.room, name='room'),
    path('<str:code>/toggle/', views.toggle_meeting, name='toggle'),
    path('<str:code>/delete/', views.delete_meeting, name='delete'),
    path('<str:code>/signal/', views.signal_api, name='signal'),
]
