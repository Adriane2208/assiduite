from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Course, Session, Attendance, Delegue, EvaluationProfesseur, HistoriqueModification

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'first_name', 'last_name', 'email', 'role', 'is_active']
    list_filter = ['role', 'is_active', 'date_joined']
    fieldsets = UserAdmin.fieldsets + (
        ('Informations supplémentaires', {'fields': ('role',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Informations supplémentaires', {'fields': ('role',)}),
    )

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'professor', 'is_active']
    list_filter = ['is_active', 'professor']
    search_fields = ['name', 'code']

@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ['get_course_name', 'professor', 'scheduled_date', 'start_time', 'status']
    list_filter = ['status', 'scheduled_date', 'professor']
    search_fields = ['course__name', 'course_name_manual']

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'session', 'status', 'check_in_time']
    list_filter = ['status', 'session__scheduled_date']
    search_fields = ['student__username', 'session__course__name']

@admin.register(Delegue)
class DelegueAdmin(admin.ModelAdmin):
    list_display = ['user', 'classe', 'date_nomination', 'est_actif']
    list_filter = ['est_actif', 'classe']
    search_fields = ['user__username', 'classe__name']

@admin.register(EvaluationProfesseur)
class EvaluationProfesseurAdmin(admin.ModelAdmin):
    list_display = ['session', 'delegue', 'ponctualite', 'note_moyenne']
    list_filter = ['ponctualite', 'preparation_cours', 'qualite_enseignement']
    readonly_fields = ['date_evaluation']

@admin.register(HistoriqueModification)
class HistoriqueModificationAdmin(admin.ModelAdmin):
    list_display = ['attendance', 'ancien_statut', 'nouveau_statut', 'modifie_par', 'date_modification']
    list_filter = ['date_modification']
    readonly_fields = ['date_modification']