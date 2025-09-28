from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views
from .views_admin import admin_dashboard, user_management, course_management, session_management, reports
from django.urls import include
urlpatterns = [
    # Pages principales
    path('', views.index, name='index'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Authentification
    path('login/', views.login_view, name='login'),
    #path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    path('register/', views.register_view, name='register'),
    #path('logout/', custom_logout, name='logout'),
    #path('logout/', views.custom_logout, name='logout'),
    
    
    # Cours
    path('courses/add/', views.add_course, name='add_course'),
    path('cours/ajouter/', views.add_course, name='ajouter_cours'),
    path('courses/', views.course_list, name='course_list'),
    path('courses/<uuid:course_id>/', views.course_detail, name='course_detail'),
    
    # Sessions
    path('sessions/add/', views.add_session, name='add_session'),
    path('sessions/create/', views.add_session, name='create_session'), 
    path('sessions/', views.session_list, name='session_list'),
    path('sessions/past/', views.past_sessions, name='past_sessions'),
    path('sessions/<uuid:session_id>/', views.session_detail, name='session_detail'),
    path('sessions/<uuid:session_id>/edit/', views.edit_session, name='edit_session'),
    path('sessions/<uuid:session_id>/delete/', views.delete_session, name='delete_session'),
    path('sessions/<uuid:session_id>/activate/', views.activate_session, name='activate_session'),
    path('sessions/<uuid:session_id>/deactivate/', views.deactivate_session, name='deactivate_session'),
    
    # Présences
    path('attendance/add/', views.add_attendance, name='add_attendance'),
    path('presence/ajouter/', views.add_attendance, name='ajouter_presence'),
    path('attendance/', views.attendance_list, name='attendance_list'),
    path('presence/', views.attendance_list, name='presence_list'),  
    path('attendance/<uuid:session_id>/export/', views.export_attendance, name='export_attendance'),
    path('student/attendance/mark/', views.mark_attendance, name='mark_attendance'),
    path('student/presence/', views.mark_attendance, name='mark_presence'),
    path('etudiant/presence/', views.mark_attendance, name='marquer_presence'),
    path('attendance/session/<uuid:session_id>/', views.attendance_by_session, name='attendance_by_session'),
    
    # Étudiants
    path('students/', views.student_list, name='student_list'),
    path('etudiants/', views.student_list, name='liste_etudiants'),
    path('students/<int:student_id>/', views.student_detail, name='student_detail'),
    
    # Tableaux de bord
    path('student/dashboard/', views.dashboard_etudiant, name='dashboard_etudiant'),
    path('professor/dashboard/', views.dashboard_prof, name='dashboard_prof'),
    
    # Fonctionnalités étudiantes
    #path('student/stats/', views.stats, name='stats'),
    
    # Statistiques et rapports
    path('statistics/', views.statistics, name='statistics'),
    path('reports/', views.reports, name='reports'),
    path('reports/generate/', views.generate_report, name='generate_report'),
    path('student/stats/', views.stats_etudiant, name='stats_etudiant'),
    # Admin URLs - CORRECTION: Utilisez les vues de views_admin
    path('management/dashboard/', admin_dashboard, name='admin_dashboard'),
    path('management/users/', user_management, name='admin_users'),
    path('management/courses/', course_management, name='admin_courses'),
    path('management/sessions/', session_management, name='admin_sessions'),
    path('management/reports/', reports, name='admin_reports'),  # CORRIGÉ: Utilisez reports de views_admin

    # Liste étudiants avec export en PDF et Excel
    path('etudiants/update_status/<int:student_id>/', views.update_attendance_status, name='update_attendance_status'),
    path('etudiants/export/excel/', views.export_etudiants_excel_delegue, name='export_etudiants_excel'),   

    # URLs délégué
    path('delegue/dashboard/', views.dashboard_delegue, name='dashboard_delegue'),
    path('delegue/evaluer-prof/<uuid:session_id>/', views.evaluer_professeur, name='evaluer_prof'),
    path('delegue/modifier-statut/<uuid:attendance_id>/', views.modifier_statut_etudiant, name='modifier_statut'),
    path('delegue/create-profile/', views.create_delegue_profile, name='create_delegue_profile'),
    path('delegue/etudiants/', views.liste_etudiants_delegue, name='liste_etudiants_delegue'),
    path('delegue/etudiants/export/excel/', views.export_etudiants_excel_delegue, name='export_etudiants_excel_delegue'),
    path('delegue/etudiants/export/pdf/', views.export_etudiants_pdf_delegue, name='export_etudiants_pdf_delegue'),
    path('debug/presence/', views.debug_presence, name='debug_presence'),path('prof/etudiants/export/excel/', views.export_etudiants_excel_prof, name='export_etudiants_excel_prof'),
]