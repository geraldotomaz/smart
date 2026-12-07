from django.contrib import admin

from tutorinteligente.models import Conceito, Estudante, Estudante_Estado, Objeto_Ensino, PreRequisito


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


class PreRequisitoInline(admin.TabularInline):
    model = PreRequisito
    fk_name = "conceito"
    extra = 1
    autocomplete_fields = ["requisito"]
    verbose_name = "Pré-requisito"
    verbose_name_plural = "Pré-requisitos (o que o aluno precisa saber antes)"


# Só o grafo de conceitos aparece no admin; histórico e memória dos alunos, não.
@admin.register(Conceito)
class ConceitoAdmin(admin.ModelAdmin):
    list_display = ("nome",)
    search_fields = ("nome",)
    inlines = [PreRequisitoInline]
