from django.urls import path
from . import views

app_name = 'chat'

urlpatterns = [
    path('', views.inbox, name='inbox'),
    path('with/<str:username>/', views.start_conversation, name='start_conversation'),
    path('<int:pk>/', views.conversation_detail, name='conversation_detail'),
    path('<int:pk>/messages/', views.messages_api, name='messages_api'),
    path('<int:pk>/typing/', views.typing_api, name='typing_api'),
]
