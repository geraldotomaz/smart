from django.contrib import admin

from tutorinteligente.models import Estudante, Estudante_Estado, Objeto_Ensino


@admin.register(Objeto_Ensino)
class ObjetoEnsinoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "nivel", "fonte")
    list_filter = ("nivel",)
    search_fields = ("titulo", "tags", "introducao")


@admin.register(Estudante)
class EstudanteAdmin(admin.ModelAdmin):
    list_display = ("nome", "usuario", "escolaridade", "qi", "estado")
    list_filter = ("escolaridade", "estado")


admin.site.register(Estudante_Estado)
