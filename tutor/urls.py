from django.contrib.auth import views as auth_views
from django.urls import path

from tutor import views

urlpatterns = [
    path("", views.home, name="home"),
    path("learned/", views.learned, name="learned"),
    path("chat/send/", views.chat_send, name="chat_send"),
    path("chat/new/", views.chat_new, name="chat_new"),
    path("didnt-learn/", views.didnt_learn, name="didnt_learn"),
    path("materials/", views.my_materials, name="my_materials"),
    path("materials/<int:material_id>/delete/", views.delete_material, name="delete_material"),
    path("quiz/<int:quiz_id>/", views.quiz_view, name="quiz"),
    path("progress/", views.progress, name="progress"),
    path("progress/delete/", views.delete_history, name="delete_history"),
    path("research/", views.research, name="research"),
    path("how-it-works/", views.how_it_works, name="how_it_works"),
    path("about/", views.about, name="about"),
    path("login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
]
