# -*- coding: utf-8 -*-
# Initial data for the demo (rebuilt in 2026). The model and field names are those of the 2013 code.
# The teaching content stays in Portuguese, the 2013 app's language.
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'harness.settings')

from django.contrib.auth.models import User
from django.db import connection
from social_auth.models import UserSocialAuth
from tutorinteligente.models import Estudante_Estado, Objeto_Ensino

for name in ('Neutro', 'Aprendendo', 'Nao_Aprendendo'):
    Estudante_Estado.objects.get_or_create(nome=name)

# Django 1.6's tags__search lookup uses MySQL's MATCH ... AGAINST and needs a FULLTEXT index.
cursor = connection.cursor()
cursor.execute("SHOW INDEX FROM bdc_objeto_de_ensino WHERE Index_type = 'FULLTEXT'")
if not cursor.fetchall():
    cursor.execute("ALTER TABLE bdc_objeto_de_ensino ADD FULLTEXT ft_tags (tags)")

OBJECTS = [
    (u'Fotossíntese', u'fotossintese plantas luz clorofila',
     u'A fotossíntese é o processo pelo qual as plantas produzem o próprio alimento usando a luz do sol.',
     u'As plantas captam luz pela clorofila e transformam água e gás carbônico em glicose, liberando oxigênio.'),
    (u'Teorema de Pitágoras', u'pitagoras teorema triangulo hipotenusa',
     u'Em todo triângulo retângulo, o quadrado da hipotenusa é igual à soma dos quadrados dos catetos.',
     u'Fórmula: a² = b² + c². Exemplo: catetos 3 e 4 resultam em hipotenusa 5.'),
]
for title, tags, intro, content in OBJECTS:
    Objeto_Ensino.objects.get_or_create(titulo=title, defaults=dict(
        tags=tags, introducao=intro, conteudo=content, nivel=1))

# Login: Facebook OAuth no longer works. We create a user whose username is the "Facebook id" (as social_auth
# did) and the social link.
user, _ = User.objects.get_or_create(username='1001')
user.is_staff = user.is_superuser = True
user.set_password('tcc2013')
user.save()
UserSocialAuth.objects.get_or_create(user=user, provider='facebook', uid='1001')
print('seed ok')
