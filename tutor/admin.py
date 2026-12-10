from django.contrib import admin

from tutor.models import Concept, LearningState, Prerequisite, Student, TeachingObject


@admin.register(TeachingObject)
class TeachingObjectAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "source")
    list_filter = ("level",)
    search_fields = ("title", "tags", "introduction")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "schooling", "iq", "state")
    list_filter = ("schooling", "state")


admin.site.register(LearningState)


class PrerequisiteInline(admin.TabularInline):
    model = Prerequisite
    fk_name = "concept"
    extra = 1
    autocomplete_fields = ["requirement"]
    verbose_name = "Prerequisite"
    verbose_name_plural = "Prerequisites (what the student needs to know first)"


# Only the concept graph shows up in the admin; students' history and memory don't.
@admin.register(Concept)
class ConceptAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)
    inlines = [PrerequisiteInline]
