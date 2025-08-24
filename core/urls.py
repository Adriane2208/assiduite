# urls.py
from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

urlpatterns = [
    # Pages principales
    path('', views.index, name='index'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Authentification
    path('login/', views.login_view, name='login'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    path('register/', views.register_view, name='register'),
    
    # Cours (avec alias français et anglais)
    path('cours/ajouter/', views.ajouter_cours, name='ajouter_cours'),
    path('courses/add/', views.add_course, name='add_course'),
    path('cours/', views.course_list, name='course_list'),
    path('courses/', views.course_list, name='course_list_en'),
    path('courses/<uuid:course_id>/', views.course_detail, name='course_detail'),
    
    # Sessions
    path('sessions/ajouter/', views.ajouter_session, name='ajouter_session'),
    path('sessions/create/', views.add_session, name='create_session'),
    path('sessions/', views.session_list, name='session_list'),
    path('sessions/passees/', views.past_sessions, name='past_sessions'),
    path('sessions/<uuid:session_id>/', views.session_detail, name='session_detail'),
    path('sessions/<uuid:session_id>/modifier/', views.edit_session, name='edit_session'),
    path('sessions/<uuid:session_id>/supprimer/', views.delete_session, name='delete_session'),
    path('sessions/<uuid:session_id>/activer/', views.activate_session, name='activate_session'),
    path('sessions/<uuid:session_id>/desactiver/', views.deactivate_session, name='deactivate_session'),
    
    # Présences
    path('presences/ajouter/', views.ajouter_presence, name='ajouter_presence'),
    path('presences/', views.presence_list, name='presence_list'),
    path('attendance/<uuid:session_id>/', views.attendance_list, name='attendance_list'),
    path('attendance/<uuid:session_id>/exporter/', views.export_attendance, name='export_attendance'),
    
    # Étudiants - CORRECTION ICI
    path('etudiants/', views.liste_etudiants, name='liste_etudiants'),
    path('students/', views.student_list, name='student_list'),  # Ajout de l'alias manquant
    path('students/list/', views.student_list, name='student_list_en'),  # Alias alternatif
    path('students/<int:student_id>/', views.student_detail, name='student_detail'),
    
    # Tableaux de bord
    path('etudiant/dashboard/', views.dashboard_etudiant, name='dashboard_etudiant'),
    path('prof/dashboard/', views.dashboard_prof, name='dashboard_prof'),
    
    # Fonctionnalités étudiantes
    path('etudiant/presence/', views.mark_presence, name='mark_presence'),
    path('etudiant/stats/', views.stats, name='stats'),
    
    # Statistiques et rapports
    path('statistics/', views.statistics, name='statistics'),
    path('reports/', views.reports, name='reports'),
    path('reports/generate/', views.generate_report, name='generate_report'),
]