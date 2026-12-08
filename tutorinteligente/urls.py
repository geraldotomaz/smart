from django.contrib.auth import views as auth_views
from django.urls import path

from tutorinteligente import views

urlpatterns = [
    path("", views.ambiente, name="ambiente"),
    path("aprendi/", views.aprendi, name="aprendi"),
    path("conversa/enviar/", views.conversa_enviar, name="conversa_enviar"),
    path("conversa/nova/", views.conversa_nova, name="conversa_nova"),
    path("nao_aprendi/", views.nao_aprendi, name="nao_aprendi"),
    path("materiais/", views.meus_materiais, name="meus_materiais"),
    path("materiais/<int:material_id>/apagar/", views.apagar_material, name="apagar_material"),
    path("avaliacao/<int:avaliacao_id>/", views.avaliacao, name="avaliacao"),
    path("desempenho/", views.desempenho, name="desempenho"),
    path("desempenho/apagar/", views.apagar_historico, name="apagar_historico"),
    path("pesquisa/", views.pesquisa, name="pesquisa"),
    path("como_funciona/", views.como_funciona, name="como_funciona"),
    path("about/", views.sobre, name="sobre"),
    path("entrar/", auth_views.LoginView.as_view(template_name="login.html"), name="entrar"),
    path("sair/", auth_views.LogoutView.as_view(), name="sair"),
    path("cadastro/", views.cadastro, name="cadastro"),
]
