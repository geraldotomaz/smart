# -*- coding: utf-8 -*-
# Dados iniciais para a demonstração (reconstruídos em 2026).
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'harness.settings')

from django.contrib.auth.models import User
from django.db import connection
from social_auth.models import UserSocialAuth
from tutorinteligente.models import Estudante_Estado, Objeto_Ensino

for nome in ('Neutro', 'Aprendendo', 'Nao_Aprendendo'):
    Estudante_Estado.objects.get_or_create(nome=nome)

# A busca tags__search do Django 1.6 usa MATCH ... AGAINST do MySQL e exige índice FULLTEXT.
cursor = connection.cursor()
cursor.execute("SHOW INDEX FROM bdc_objeto_de_ensino WHERE Index_type = 'FULLTEXT'")
if not cursor.fetchall():
    cursor.execute("ALTER TABLE bdc_objeto_de_ensino ADD FULLTEXT ft_tags (tags)")

OBJETOS = [
    (u'Fotossíntese', u'fotossintese plantas luz clorofila',
     u'A fotossíntese é o processo pelo qual as plantas produzem o próprio alimento usando a luz do sol.',
     u'As plantas captam luz pela clorofila e transformam água e gás carbônico em glicose, liberando oxigênio.'),
    (u'Teorema de Pitágoras', u'pitagoras teorema triangulo hipotenusa',
     u'Em todo triângulo retângulo, o quadrado da hipotenusa é igual à soma dos quadrados dos catetos.',
     u'Fórmula: a² = b² + c². Exemplo: catetos 3 e 4 resultam em hipotenusa 5.'),
]
for titulo, tags, intro, conteudo in OBJETOS:
    Objeto_Ensino.objects.get_or_create(titulo=titulo, defaults=dict(
        tags=tags, introducao=intro, conteudo=conteudo, nivel=1))

# Login: o OAuth do Facebook não funciona mais. Criamos um usuário cujo
# username é o "id do Facebook" (como o social_auth fazia) e o vínculo social.
usuario, _ = User.objects.get_or_create(username='1001')
usuario.is_staff = usuario.is_superuser = True
usuario.set_password('tcc2013')
usuario.save()
UserSocialAuth.objects.get_or_create(user=usuario, provider='facebook', uid='1001')
print('seed ok')
