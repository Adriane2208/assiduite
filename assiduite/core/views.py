from django.contrib.auth import get_user_model
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
import csv
import json
import math
from django.utils import timezone
from .models import Course, Session, Attendance, Enrollment
from .forms import SessionForm
from .models import User
import pandas as pd
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
import io
from django.db.models import Count, Case, When, IntegerField
from .utils import calculate_distance
from datetime import datetime, time, timedelta 
from django.contrib.auth.decorators import user_passes_test
from .models import Delegue, HistoriqueModification 
from .forms import EvaluationProfForm 
from django.core.paginator import Paginator
from django.db.models import Q
from django.contrib.auth import logout

User = get_user_model()

#  Page d'accueil
def index(request):
    return render(request, 'index.html')

#  CRUD Course
@login_required
def add_course(request):
    if request.user.role != 'prof':
        messages.error(request, "Seuls les professeurs peuvent créer des cours.")
        return redirect('dashboard')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code')
        description = request.POST.get('description')
        credits = request.POST.get('credits', 5)
        
        try:
            # Vérifier si le code est unique pour ce professeur
            if Course.objects.filter(professor=request.user, code=code).exists():
                messages.error(request, "Un cours avec ce code existe déjà pour vous.")
            else:
                course = Course.objects.create(
                    name=name,
                    code=code,
                    professor=request.user,  #  Le professeur connecté
                    description=description,
                    credits=credits
                )
                messages.success(request, f"Cours '{course.name}' créé avec succès!")
                return redirect('course_list')
                
        except Exception as e:
            messages.error(request, f"Erreur lors de la création du cours: {e}")
    
    return render(request, 'professor/add_course.html')

@login_required
def course_list(request):
    if request.user.role == 'prof':
        #  Seulement les cours du professeur connecté
        courses = Course.objects.filter(professor=request.user)
    else:
        # Les admins voient tous les cours
        courses = Course.objects.all()
    
    return render(request, 'professor/course_list.html', {'courses': courses})    

def course_detail(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    return render(request, 'course_detail.html', {'course': course})

#  CRUD Sessions
def add_session(request):
    if request.method == 'POST':
        form = SessionForm(request.POST, user=request.user)

        if form.is_valid():
            try:
                # CRÉATION SIMPLIFIÉE - plus de cours manuel
                session = form.save(commit=False)
                session.professor = request.user  # Assigner automatiquement le professeur
                session.save()

                messages.success(request, f"Session créée avec succès : {session.course.name} le {session.scheduled_date}")
                return redirect('session_list')  # Rediriger vers la liste des sessions

            except Exception as e:
                print("ERREUR CRÉATION SESSION :", e)
                messages.error(request, f"Impossible de créer la session : {e}")
        else:
            # Debug des erreurs du formulaire
            print("ERREURS FORMULAIRE :", form.errors.as_json())
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")

    else:
        form = SessionForm(user=request.user)

    return render(request, 'create_session.html', {'form': form})    

@login_required
def session_list(request):
    # FILTRER UNIQUEMENT LES SESSIONS DU PROFESSEUR CONNECTÉ
    if request.user.role == 'prof':
        sessions = Session.objects.filter(professor=request.user)
    else:
        sessions = Session.objects.all()
    
    # OPTIMISATION : Précharger les relations
    sessions = sessions.select_related('course').prefetch_related('attendance_set')
    
    # Séparer les sessions
    today = timezone.now().date()
    current_time = timezone.now().time()
    
    upcoming_sessions = sessions.filter(
        Q(scheduled_date__gt=today) | 
        Q(scheduled_date=today, end_time__gte=current_time)
    ).order_by('scheduled_date', 'start_time')
    
    past_sessions = sessions.filter(
        Q(scheduled_date__lt=today) | 
        Q(scheduled_date=today, end_time__lt=current_time)
    ).order_by('-scheduled_date', '-start_time')
    
    context = {
        'upcoming_sessions': upcoming_sessions,
        'past_sessions': past_sessions,
    }
    
    return render(request, 'session_list.html', context)   

def session_detail(request, session_id):
    # UTILISEZ select_related POUR CHARGER LES RELATIONS
    session = get_object_or_404(
        Session.objects.select_related('professor', 'course'), 
        id=session_id
    )
    
    # Calcul des statistiques de présence
    attendances = Attendance.objects.filter(session=session)
    present_count = attendances.filter(status='present').count()
    late_count = attendances.filter(status='late').count()
    absent_count = attendances.filter(status='absent').count()
    
    context = {
        'session': session,
        'present_count': present_count,
        'late_count': late_count,
        'absent_count': absent_count,
    }
    
    return render(request, 'session_detail.html', context)     

def edit_session(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    if request.method == 'POST':
        form = SessionForm(request.POST, instance=session, user=request.user)
        if form.is_valid():
            form.save()
            return redirect('session_list')
    else:
        form = SessionForm(instance=session, user=request.user)
    
    return render(request, 'edit_session.html', {'form': form, 'session': session})

def delete_session(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    if request.method == 'POST':
        session.delete()
        return redirect('session_list')
    return render(request, 'delete_session.html', {'session': session})

def activate_session(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    # Vérifier si la session peut être activée (est dans les temps)
    now = timezone.now()
    session_start = timezone.make_aware(
        datetime.combine(session.scheduled_date, session.start_time)
    )
    session_end = timezone.make_aware(
        datetime.combine(session.scheduled_date, session.end_time)
    )
    
    if now > session_end:
        messages.error(request, "Impossible d'activer une session déjà terminée.")
    elif now < session_start:
        messages.warning(request, "Session activée en avance.")
        session.status = 'active'
        session.save()
    else:
        session.status = 'active'
        session.save()
        messages.success(request, "Session activée avec succès.")
    
    return redirect('session_list')    
def deactivate_session(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    session.status = 'completed'
    session.save()
    return redirect('session_list')

@login_required
def past_sessions(request):
    # FILTRER UNIQUEMENT LES SESSIONS DU PROFESSEUR CONNECTÉ
    if request.user.role == 'prof':
        past_sessions = Session.objects.filter(
            professor=request.user,  # IMPORTANT : filtrer par professeur
            scheduled_date__lt=timezone.now().date()
        ).order_by('-scheduled_date', '-start_time')
    else:
        # Pour les admins, afficher toutes les sessions
        past_sessions = Session.objects.filter(
            scheduled_date__lt=timezone.now().date()
        ).order_by('-scheduled_date', '-start_time')
    
    return render(request, 'past_sessions.html', {'past_sessions': past_sessions})

#  CRUD Attendance
def add_attendance(request):
    if request.method == 'POST':
        session_id = request.POST.get('session')
        student_id = request.POST.get('student')
        status = request.POST.get('status')
        Attendance.objects.create(
            session_id=session_id,
            student_id=student_id,
            status=status
        )
        return redirect('attendance_list')
    
    sessions = Session.objects.all()
    students = User.objects.filter(role='etudiant')
    return render(request, 'create_attendance.html', {'sessions': sessions, 'students': students})

def attendance_list(request):
    attendances = Attendance.objects.select_related('student', 'session__course')
    return render(request, 'attendance_list.html', {'attendances': attendances})

def export_attendance(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    attendances = Attendance.objects.filter(session=session)
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="presences_{session.course.code if session.course else 'MANUEL'}_{session.scheduled_date}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Étudiant', 'Statut', 'Heure d\'arrivée'])
    
    for attendance in attendances:
        writer.writerow([
            attendance.student.username,
            attendance.get_status_display(),
            attendance.check_in_time.strftime('%Y-%m-%d %H:%M:%S') if attendance.check_in_time else 'N/A'
        ])
    
    return response

#  Gestion des étudiants
def student_detail(request, student_id):
    student = get_object_or_404(User, id=student_id, role='etudiant')
    attendances = Attendance.objects.filter(student=student).select_related('session__course')
    
    # Calculer les statistiques globales
    present_count = attendances.filter(status='present').count()
    late_count = attendances.filter(status='late').count()
    absent_count = attendances.filter(status='absent').count()
    
    # Statistiques par cours
    from django.db.models import Count, Case, When, IntegerField
    course_stats = []
    
    # Récupérer les cours de l'étudiant
    courses = Course.objects.filter(
        session__attendance__student=student
    ).distinct()
    
    for course in courses:
        course_attendances = attendances.filter(session__course=course)
        course_present = course_attendances.filter(status='present').count()
        course_late = course_attendances.filter(status='late').count()
        course_absent = course_attendances.filter(status='absent').count()
        course_total = course_present + course_late + course_absent
        
        if course_total > 0:
            presence_rate = round((course_present + course_late) / course_total * 100, 1)
        else:
            presence_rate = 0
        
        course_stats.append({
            'course_name': course.name,
            'course_code': course.code,
            'present': course_present,
            'late': course_late,
            'absent': course_absent,
            'total': course_total,
            'presence_rate': presence_rate
        })
    
    context = {
        'student': student,
        'attendances': attendances.order_by('-session__scheduled_date')[:10],  # 10 dernières
        'stats': {
            'present': present_count,
            'late': late_count,
            'absent': absent_count,
        },
        'course_stats': course_stats,
    }
    
    return render(request, 'student_detail.html', context)

def student_list(request):
    students = User.objects.filter(role='etudiant')
    
    for student in students:
        # Ajouter les attributs dynamiquement
        student.present_count = Attendance.objects.filter(student=student, status='present').count()
        student.absent_count = Attendance.objects.filter(student=student, status='absent').count()
        student.late_count = Attendance.objects.filter(student=student, status='late').count()
        
        last_attendance = Attendance.objects.filter(student=student).order_by('-created_at').first()
        student.last_status = last_attendance.status if last_attendance else 'undefined'
    
    return render(request, 'student_list.html', {'students': students})

#  Authentification
def login_view(request):
# DEBUG: Afficher l'état de l'utilisateur
    print(f"DEBUG: User authenticated: {request.user.is_authenticated}")
    
    # Si l'utilisateur est déjà connecté, REDIRIGEZ-LE DIRECTEMENT
    if request.user.is_authenticated:
        print("DEBUG: User already authenticated, redirecting to dashboard")
        return redirect_to_dashboard(request.user)
    
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '').strip()
        
        print(f"DEBUG: Login attempt - Email/Username: {email}")
        
        # Validation des champs
        if not email or not password:
            messages.error(request, 'Veuillez remplir tous les champs')
            return render(request, 'login.html')
        
        # MÉTHODE DIRECTE - Contourne le backend
        try:
            # Chercher par email d'abord
            try:
                user = User.objects.get(email__iexact=email)
                print(f"DEBUG: User found by email: {user.username}")
            except User.DoesNotExist:
                # Si email ne marche pas, essayer avec le username
                try:
                    user = User.objects.get(username__iexact=email)
                    print(f"DEBUG: User found by username: {user.username}")
                except User.DoesNotExist:
                    messages.error(request, 'Aucun compte trouvé avec cet email/matricule')
                    return render(request, 'login.html')
            
            # Vérifier le mot de passe
            if user.check_password(password):
                if user.is_active:
                    # CORRECTION: Spécifier le backend explicitement
                    from django.contrib.auth import login
                    backend = 'django.contrib.auth.backends.ModelBackend'
                    login(request, user, backend=backend)
                    
                    print(f"DEBUG: Login successful - User: {user.username}, Role: {user.role}")
                    return redirect_to_dashboard(user)
                else:
                    messages.error(request, 'Votre compte est désactivé')
            else:
                messages.error(request, 'Mot de passe incorrect')
                
        except Exception as e:
            print(f"DEBUG: Login error - {str(e)}")
            messages.error(request, 'Erreur lors de la connexion')
    
    return render(request, 'login.html')   
    

def redirect_to_dashboard(user):
    """Redirige vers le dashboard approprié SANS créer de boucle"""
    print(f"DEBUG REDIRECTION: User {user.username} with role {user.role}")
    
    if user.role == 'admin':
        return redirect('/admin/')
    elif user.role == 'prof':
        return redirect('dashboard_prof')
    elif user.role == 'delegue':
        # Vérifier d'abord si le profil délégué existe
        try:
            Delegue.objects.get(user=user)
            return redirect('dashboard_delegue')
        except Delegue.DoesNotExist:
            messages.error(request, "Profil délégué non configuré. Contactez l'administrateur.")
            return redirect('dashboard')  # Redirige vers le dashboard général avec message d'erreur
    elif user.role == 'etudiant':
        return redirect('dashboard_etudiant')
    else:
        return redirect('index')

#  Inscription - CORRIGÉE
def register_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username")
        password1 = request.POST.get("password1")
        password2 = request.POST.get("password2")
        email = request.POST.get("email")
        prenom = request.POST.get("prenom", "").strip()
        nom = request.POST.get("nom", "").strip()
        role = "etudiant"

        # Validation
        if not nom:
            error = "Le nom est obligatoire."
        elif not prenom:
            error = "Le prénom est obligatoire."
        elif not all([username, password1, password2, email]):
            error = "Tous les champs obligatoires doivent être remplis."
        elif password1 != password2:
            error = "Les mots de passe ne correspondent pas."
        elif len(password1) < 8:
            error = "Le mot de passe doit contenir au moins 8 caractères."
        elif User.objects.filter(username=username).exists():
            error = "Ce matricule est déjà utilisé."
        elif User.objects.filter(email=email).exists():
            error = "Cet email est déjà utilisé."
        else:
            try:
                # APPROCHE DIRECTE
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password1
                )
                user.first_name = prenom
                user.last_name = nom
                user.role = role
                user.save()
                
                # CORRECTION: Spécifier le backend explicitement
                from django.contrib.auth import login
                backend = 'django.contrib.auth.backends.ModelBackend'
                login(request, user, backend=backend)
                
                messages.success(request, "Compte étudiant créé avec succès !")
                return redirect('dashboard_etudiant') 
                    
            except Exception as e:
                error = f"Erreur lors de la création du compte: {str(e)}"
                if User.objects.filter(username=username).exists():
                    User.objects.filter(username=username).delete()

    context = {'error': error, 'form_data': request.POST.dict()}
    return render(request, "core/register.html", context)
              

#  Dashboards
@login_required
def dashboard(request):
    # Redirection basée sur le rôle réel de l'utilisateur
    if request.user.role == 'etudiant':
        return redirect('dashboard_etudiant')
    elif request.user.role == 'prof':
        return redirect('dashboard_prof')
    elif request.user.role == 'admin':
        return redirect('management_dashboard')
    elif request.user.role == 'delegue':
        return redirect('dashboard_delegue')
    return redirect('login')

@login_required
def dashboard_etudiant(request):
    if request.user.role != 'etudiant':
        return redirect('dashboard')
    
    recent_attendances = Attendance.objects.filter(
        student=request.user
    ).select_related('session__course').order_by('-check_in_time')[:5]
    
    attendances = Attendance.objects.filter(student=request.user)
    stats = {
        'present': attendances.filter(status='present').count(),
        'absent': attendances.filter(status='absent').count(),
        'late': attendances.filter(status='late').count(),
    }
    
    context = {
        'recent_attendances': recent_attendances,
        'stats': stats,
    }
    return render(request, 'student/dashboard_etudiant.html', context)

@login_required
def dashboard_prof(request):
    if request.user.role != 'prof':
        return redirect('dashboard')
    
    sessions = Session.objects.filter(professor=request.user)
    
    active_sessions_count = sessions.filter(status='active').count()
    total_students = User.objects.filter(role='etudiant').count()
    today_attendances = Attendance.objects.filter(
        session__professor=request.user,
        check_in_time__date=timezone.now().date()
    ).count()
    total_courses = Course.objects.filter(professor=request.user).count()
    recent_sessions = sessions.order_by('-scheduled_date')[:5]
    
    context = {
        'sessions': sessions,
        'active_sessions_count': active_sessions_count,
        'total_students': total_students,
        'today_attendances': today_attendances,
        'total_courses': total_courses,
        'recent_sessions': recent_sessions,
    }
    return render(request, 'dashboard_prof.html', context)

#  Marquer présence 
@login_required
def mark_attendance(request):
    if request.user.role not in ['etudiant', 'delegue']:
        messages.error(request, 'Accès réservé aux étudiants')
        return redirect('dashboard')
    # CORRECTION: Gérer le fuseau horaire correctement

    utc_now = timezone.now()
    local_now = utc_now + timedelta(hours=1)  #  CORRIGÉ: timedelta au lieu de datetime.timedelta
    now = local_now
    
    print(f"DEBUG TEMPS:")
    print(f"   Timezone: {timezone.get_current_timezone()}")
    print(f"   Now: {now}")
    print(f"   Date: {now.date()}")
    print(f"   Heure: {now.time()}")
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            session_id = data.get('session')
            student_lat = data.get('latitude')
            student_lng = data.get('longitude')
            
            session = get_object_or_404(Session, id=session_id)
            
            # Utiliser l'heure locale corrigée
            today = now.date()
            current_time = now.time()
            
            print(f" Session analysée:")
            print(f"   Cours: {session.get_course_name()}")
            print(f"   Date session: {session.scheduled_date}")
            print(f"   Heure session: {session.start_time} à {session.end_time}")
            print(f"   Date aujourd'hui: {today}")
            print(f"   Heure actuelle: {current_time}")
            
            # Vérifier si la session est active
            if session.status != 'active':
                print(" Session non active")
                return JsonResponse({'success': False, 'message': 'Cette session n\'est pas active.'})
            
            # Vérifier date
            if today != session.scheduled_date:
                print(f" Mauvaise date: {today} vs {session.scheduled_date}")
                return JsonResponse({
                    'success': False, 
                    'message': f'Cette session est pour le {session.scheduled_date}, pas pour aujourd\'hui.'
                })
            
            # Vérifier horaires
            if current_time < session.start_time:
                print(f" Trop tôt: {current_time} < {session.start_time}")
                return JsonResponse({
                    'success': False, 
                    'message': f'La session commence à {session.start_time.strftime("%H:%M")}'
                })
            
            if current_time > session.end_time:
                print(f" Trop tard: {current_time} > {session.end_time}")
                return JsonResponse({
                    'success': False, 
                    'message': f'La session est terminée depuis {session.end_time.strftime("%H:%M")}'
                })
            
            print("Toutes les vérifications temporelles passées")
            
            # Vérifier si déjà présent
            if Attendance.objects.filter(student=request.user, session=session).exists():
                print(" Déjà marqué")
                return JsonResponse({'success': False, 'message': 'Vous avez déjà marqué votre présence.'})
            
            # Vérification géolocalisation
            if session.latitude and session.longitude and float(session.latitude) != 0.0:
                if student_lat and student_lng:
                    distance = calculate_distance(
                        float(session.latitude), 
                        float(session.longitude),
                        float(student_lat),
                        float(student_lng)
                    )
                    print(f" Distance: {distance}m (max: {session.radius}m)")
                    
                    if distance > session.radius:
                        return JsonResponse({
                            'success': False, 
                            'message': f'Distance: {distance:.0f}m > {session.radius}m'
                        })
                else:
                    return JsonResponse({
                        'success': False, 
                        'message': 'Géolocalisation requise'
                    })
            
            # Déterminer statut
            session_start = timezone.make_aware(datetime.combine(session.scheduled_date, session.start_time))
            minutes_late = (now - session_start).total_seconds() / 60
            
            if minutes_late <= 15:
                status = 'present'
                status_message = 'Présent'
            elif minutes_late <= 30:
                status = 'late'
                status_message = 'En retard'
            else:
                status = 'absent'
                status_message = 'Absent'
            
            # Enregistrer
            attendance = Attendance.objects.create(
                student=request.user,
                session=session,
                status=status,
                student_latitude=student_lat,
                student_longitude=student_lng,
                check_in_time=now
            )
            
            print(f"🎉 Présence enregistrée! Statut: {status}")
            
            return JsonResponse({
                'success': True, 
                'message': f'Présence enregistrée: {status_message}',
                'status': status,
                'minutes_late': round(minutes_late, 1)
            })
            
        except Exception as e:
            print(f" Erreur: {e}")
            import traceback
            traceback.print_exc()
            return JsonResponse({'success': False, 'message': f'Erreur: {str(e)}'})
    
    # PARTIE GET - Avec heure locale
    today = now.date()
    current_time = now.time()
    
    print(f" Recherche sessions:")
    print(f"   Date: {today}")
    print(f"   Heure: {current_time}")
    
    sessions = Session.objects.filter(
        status='active', 
        scheduled_date=today,
        start_time__lte=current_time,
        end_time__gte=current_time
    )
    
    print(f" Sessions disponibles: {sessions.count()}")
    
    for session in sessions:
        print(f"   - {session.get_course_name()}: {session.start_time} à {session.end_time}")
    
    return render(request, 'student/mark_attendance.html', {'sessions': sessions})
                  
               
            
         
@login_required
def debug_presence(request):
    """Debug avancé du statut des sessions - VERSION CORRIGÉE"""
    now = timezone.now()
    today = now.date()
    current_time = now.time()
    
    print("="*60)
    print(" DEBUG AVANCÉ - STATUT SESSIONS")
    print("="*60)
    print(f" Date actuelle: {today}")
    print(f" Heure actuelle: {current_time}")
    print(f" Utilisateur: {request.user} (rôle: {request.user.role})")
    
    # Toutes les sessions
    all_sessions = Session.objects.all().order_by('scheduled_date', 'start_time')
    
    sessions_data = []
    for session in all_sessions:
        session_start = session.start_time
        session_end = session.end_time
        
        is_today = session.scheduled_date == today
        is_active = session.status == 'active'
        is_in_time_range = session_start <= current_time <= session_end if is_today else False
        is_available = is_today and is_active and is_in_time_range
        
        sessions_data.append({
            'id': session.id,
            'course': session.get_course_name(),
            'date': session.scheduled_date,
            'start': session_start,
            'end': session_end,
            'status': session.status,
            'is_today': is_today,
            'is_active': is_active,
            'is_in_time_range': is_in_time_range,
            'is_available': is_available,
            'classroom': session.classroom,
            'professor': session.professor.username,
            'radius': session.radius
        })
        
        # Log détaillé dans la console
        print(f"\n Session {session.id}:")
        print(f"   Cours: {session.get_course_name()}")
        print(f"   Date: {session.scheduled_date} (Aujourd'hui: {is_today})")
        print(f"   Heure: {session_start} à {session_end}")
        print(f"   Statut: {session.status} (Actif: {is_active})")
        print(f"   Dans horaire: {is_in_time_range} ({session_start} <= {current_time} <= {session_end})")
        print(f"   Disponible: {is_available}")
        print(f"   Salle: {session.classroom}")
        print(f"   Rayon: {session.radius}m")
    
    # Sessions disponibles selon la logique de mark_attendance
    available_sessions = Session.objects.filter(
        scheduled_date=today,
        status='active',
        start_time__lte=current_time,
        end_time__gte=current_time
    )
    
    print(f"\n Sessions disponibles (selon filtre): {available_sessions.count()}")
    for session in available_sessions:
        print(f"   - {session.get_course_name()}: {session.start_time} à {session.end_time}")
    
    return render(request, 'debug_presence.html', {
        'sessions': sessions_data,
        'now': now,
        'today': today,
        'current_time': current_time,
        'available_sessions_count': available_sessions.count()
    })

def statistics(request):
    user = request.user
    context = {}
    
    if user.role == 'prof':
        # Statistiques spécifiques au professeur
        sessions = Session.objects.filter(professor=user)
        attendances = Attendance.objects.filter(session__professor=user)
        
        # Statistiques globales
        total_sessions = sessions.count()
        active_sessions = sessions.filter(status='active').count()
        total_students = User.objects.filter(role='etudiant').count()
        total_courses = Course.objects.filter(professor=user).count()
        
        # Présences du jour
        today_attendances = attendances.filter(
            check_in_time__date=timezone.now().date()
        ).count()
        
        # Statistiques des présences
        global_present = attendances.filter(status='present').count()
        global_late = attendances.filter(status='late').count()
        global_absent = attendances.filter(status='absent').count()
        
        # Sessions récentes (5 dernières)
        recent_sessions = sessions.select_related('course').order_by('-scheduled_date')[:5]
        
        # Statistiques par cours
        course_stats = []
        courses = Course.objects.filter(professor=user)
        
        for course in courses:
            course_sessions = sessions.filter(course=course)
            course_stats.append({
                'name': course.name,
                'code': course.code,
                'session_count': course_sessions.count(),
            })
        
        context.update({
            'total_sessions': total_sessions,
            'active_sessions': active_sessions,
            'total_students': total_students,
            'total_courses': total_courses,
            'today_attendances': today_attendances,
            'global_present': global_present,
            'global_late': global_late,
            'global_absent': global_absent,
            'recent_sessions': recent_sessions,
            'course_stats': course_stats,
        })
        
    elif user.role == 'etudiant':
        # ... (garder le code existant pour les étudiants)
        pass
    else:
        # ... (code pour autres rôles)
        pass
    
    return render(request, 'statistics.html', context)

@login_required
def reports(request):
    user = request.user
    context = {}
    
    # Récupérer les paramètres de filtre
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    course_id = request.GET.get('course')
    status_filter = request.GET.get('status')
    
    # Filtrer les présences selon l'utilisateur et les paramètres
    if user.role == 'admin':
        attendances = Attendance.objects.all()
        courses = Course.objects.all()
    elif user.role == 'prof':
        attendances = Attendance.objects.filter(session__professor=user)
        courses = Course.objects.filter(professor=user)
    elif user.role == 'etudiant':
        attendances = Attendance.objects.filter(student=user)
        courses = Course.objects.filter(enrollment__student=user)
    else:
        attendances = Attendance.objects.none()
        courses = Course.objects.none()
    
    # Appliquer les filtres
    if start_date:
        attendances = attendances.filter(session__scheduled_date__gte=start_date)
    if end_date:
        attendances = attendances.filter(session__scheduled_date__lte=end_date)
    if course_id:
        attendances = attendances.filter(session__course_id=course_id)
    if status_filter:
        attendances = attendances.filter(status=status_filter)
    
    # Calculer les statistiques
    total_attendances = attendances.count()
    present_count = attendances.filter(status='present').count()
    late_count = attendances.filter(status='late').count()
    absent_count = attendances.filter(status='absent').count()
    
    # Calculer les pourcentages
    if total_attendances > 0:
        present_percentage = (present_count / total_attendances) * 100
        late_percentage = (late_count / total_attendances) * 100
        absent_percentage = (absent_count / total_attendances) * 100
    else:
        present_percentage = late_percentage = absent_percentage = 0
    
    # Statistiques par cours (pour les professeurs et admin)
    course_stats = []
    if user.role in ['prof', 'admin']:
        for course in courses:
            course_attendances = attendances.filter(session__course=course)
            course_total = course_attendances.count()
            
            if course_total > 0:
                course_stats.append({
                    'name': course.name,
                    'total': course_total,
                    'present': course_attendances.filter(status='present').count(),
                    'late': course_attendances.filter(status='late').count(),
                    'absent': course_attendances.filter(status='absent').count(),
                    'presence_rate': (course_attendances.filter(status__in=['present', 'late']).count() / course_total * 100)
                })
    
    context.update({
        'attendances': attendances.order_by('-session__scheduled_date', '-check_in_time')[:100],
        'courses': courses,
        'total_attendances': total_attendances,
        'present_count': present_count,
        'late_count': late_count,
        'absent_count': absent_count,
        'present_percentage': round(present_percentage, 1),
        'late_percentage': round(late_percentage, 1),
        'absent_percentage': round(absent_percentage, 1),
        'course_stats': course_stats,
        'filter_start_date': start_date,
        'filter_end_date': end_date,
        'filter_course': course_id,
        'filter_status': status_filter,
    })
    
    return render(request, 'core/reports.html', context)

@login_required
def generate_report(request):
    export_format = request.GET.get('export')
    
    # Récupérer les données filtrées
    user = request.user
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    course_id = request.GET.get('course')
    status_filter = request.GET.get('status')
    
    if user.role == 'admin':
        attendances = Attendance.objects.all()
    elif user.role == 'prof':
        attendances = Attendance.objects.filter(session__professor=user)
    elif user.role == 'etudiant':
        attendances = Attendance.objects.filter(student=user)
    else:
        attendances = Attendance.objects.none()
    
    if start_date:
        attendances = attendances.filter(session__scheduled_date__gte=start_date)
    if end_date:
        attendances = attendances.filter(session__scheduled_date__lte=end_date)
    if course_id:
        attendances = attendances.filter(session__course_id=course_id)
    if status_filter:
        attendances = attendances.filter(status=status_filter)
    
    attendances = attendances.select_related('student', 'session__course').order_by('-session__scheduled_date', '-check_in_time')
    
    if export_format == 'excel':
        return export_reports_excel(attendances)
    elif export_format == 'pdf':
        return export_reports_pdf(attendances)
    else:
        return redirect('reports')

def export_reports_excel(attendances):
    response = HttpResponse(content_type='application/vnd.ms-excel')
    response['Content-Disposition'] = 'attachment; filename="rapports_assiduite.xlsx"'
    
    # Créer un DataFrame pandas avec les données
    data = []
    for attendance in attendances:
        data.append({
            'Date': attendance.session.scheduled_date.strftime('%d/%m/%Y'),
            'Étudiant': attendance.student.get_full_name(),
            'Cours': attendance.session.get_course_name(),
            'Statut': attendance.get_status_display(),
            'Heure': attendance.check_in_time.strftime('%H:%M') if attendance.check_in_time else 'N/A'
        })
    
    df = pd.DataFrame(data)
    df.to_excel(response, index=False)
    return response

def export_reports_pdf(attendances):
    # Créer un buffer pour le PDF
    buffer = io.BytesIO()
    
    # Créer le document PDF
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        textColor=colors.HexColor('#0A1931'),
        spaceAfter=30,
    )
    
    # Titre
    title = Paragraph("Rapports d'Assiduité ", title_style)
    elements.append(title)
    elements.append(Spacer(1, 20))
    
    # Données du tableau
    data = [['Date', 'Étudiant', 'Cours', 'Statut', 'Heure']]
    
    for attendance in attendances:
        data.append([
            attendance.session.scheduled_date.strftime('%d/%m/%Y'),
            attendance.student.get_full_name(),
            attendance.session.get_course_name(),
            attendance.get_status_display(),
            attendance.check_in_time.strftime('%H:%M') if attendance.check_in_time else 'N/A'
        ])
    
    # Créer le tableau
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0A1931')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
    ]))
    
    elements.append(table)
    
    # Générer le PDF
    doc.build(elements)
    
    # Préparer la réponse
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="rapports_assiduite.pdf"'
    
    return response

# Fonction utilitaire pour calculer la distance
def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi/2) * math.sin(delta_phi/2) + \
        math.cos(phi1) * math.cos(phi2) * \
        math.sin(delta_lambda/2) * math.sin(delta_lambda/2)
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c

#  Déconnexion
def custom_logout(request):
    logout(request)
    messages.info(request, 'Vous avez été déconnecté.')
    return redirect('login')

#pour changer le statut de la présence d'un étudiant
@login_required
def update_attendance_status(request, student_id):
    if request.method == 'POST':
        student = get_object_or_404(User, id=student_id, role='etudiant')
        status = request.POST.get('status')
        
        # Trouver la session active du professeur
        active_session = Session.objects.filter(
            professor=request.user, 
            status='active'
        ).first()
        
        if active_session:
            # Mettre à jour ou créer la présence
            attendance, created = Attendance.objects.update_or_create(
                session=active_session,
                student=student,
                defaults={'status': status, 'check_in_time': timezone.now()}
            )
            messages.success(request, f"Statut de {student.first_name} mis à jour")
        
        return redirect('student_list')

#vue pour exporter en Excel et pdf par le delegue
@login_required
@user_passes_test(lambda u: u.role == 'delegue')
def export_etudiants_excel_delegue(request):
    """Export Excel des étudiants pour le délégué avec statut"""
    try:
        delegue = Delegue.objects.get(user=request.user)
        classe = delegue.classe
        
        # Étudiants de la classe du délégué avec statistiques
        students = User.objects.filter(
            role='etudiant',
            enrollment__course=classe
        ).annotate(
            present_count=Count(Case(When(attendance__session__course=classe, attendance__status='present', then=1))),
            absent_count=Count(Case(When(attendance__session__course=classe, attendance__status='absent', then=1))),
            late_count=Count(Case(When(attendance__session__course=classe, attendance__status='late', then=1)))
        )
        
        data = []
        for student in students:
            # Déterminer le statut actuel
            last_attendance = student.attendance_set.filter(session__course=classe).order_by('-check_in_time').first()
            statut_actuel = last_attendance.get_status_display() if last_attendance else 'Non enregistré'
            
            data.append({
                'Matricule': student.username,
                'Nom': student.last_name,
                'Prénom': student.first_name,
                'Email': student.email,
                'Statut actuel': statut_actuel,
                'Présences': student.present_count,
                'Retards': student.late_count,
                'Absences': student.absent_count,
                'Taux de présence': f"{((student.present_count + student.late_count) / (student.present_count + student.late_count + student.absent_count) * 100):.1f}%" if (student.present_count + student.late_count + student.absent_count) > 0 else "0%"
            })
        
        df = pd.DataFrame(data)
        response = HttpResponse(content_type='application/vnd.ms-excel')
        response['Content-Disposition'] = f'attachment; filename="etudiants_{classe.code}_avec_statut.xlsx"'
        
        df.to_excel(response, index=False)
        return response
        
    except Delegue.DoesNotExist:
        messages.error(request, "Profil délégué non trouvé.")
        return redirect('dashboard')
@login_required
@user_passes_test(lambda u: u.role == 'delegue')
def export_etudiants_pdf_delegue(request):
    """Export PDF des étudiants pour le délégué avec statut"""
    try:
        delegue = Delegue.objects.get(user=request.user)
        classe = delegue.classe
        
        # Étudiants de la classe du délégué avec statistiques
        students = User.objects.filter(
            role='etudiant',
            enrollment__course=classe
        ).annotate(
            present_count=Count(Case(When(attendance__session__course=classe, attendance__status='present', then=1))),
            absent_count=Count(Case(When(attendance__session__course=classe, attendance__status='absent', then=1))),
            late_count=Count(Case(When(attendance__session__course=classe, attendance__status='late', then=1)))
        )
        
        # Créer un buffer pour le PDF
        buffer = io.BytesIO()
        
        # Créer le document PDF
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        elements = []
        
        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Title'],
            textColor=colors.HexColor('#0A1931'),
            spaceAfter=30,
        )
        
        # Titre
        title = Paragraph(f"Liste des Étudiants - {classe.name} (Avec Statut)", title_style)
        elements.append(title)
        elements.append(Spacer(1, 10))
        
        # Sous-titre avec date
        date_style = ParagraphStyle(
            'CustomDate',
            parent=styles['Normal'],
            textColor=colors.gray,
            fontSize=10,
        )
        date_text = Paragraph(f"Généré le: {timezone.now().strftime('%d/%m/%Y à %H:%M')}", date_style)
        elements.append(date_text)
        elements.append(Spacer(1, 20))
        
        # Données du tableau
        data = [['Matricule', 'Nom', 'Prénom', 'Statut', 'Présences', 'Retards', 'Absences', 'Taux']]
        
        for student in students:
            last_attendance = student.attendance_set.filter(session__course=classe).order_by('-check_in_time').first()
            statut_actuel = last_attendance.get_status_display() if last_attendance else 'Non enregistré'
            
            total = student.present_count + student.late_count + student.absent_count
            taux_presence = f"{((student.present_count + student.late_count) / total * 100):.1f}%" if total > 0 else "0%"
            
            data.append([
                student.username,
                student.last_name,
                student.first_name,
                statut_actuel,
                str(student.present_count),
                str(student.late_count),
                str(student.absent_count),
                taux_presence
            ])
        
        # Créer le tableau
        table = Table(data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0A1931')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        
        elements.append(table)
        
        # Générer le PDF
        doc.build(elements)
        
        # Préparer la réponse
        buffer.seek(0)
        response = HttpResponse(buffer, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="etudiants_{classe.code}_avec_statut.pdf"'
        
        return response
        
    except Delegue.DoesNotExist:
        messages.error(request, "Profil délégué non trouvé.")
        return redirect('dashboard') 


def student_list(request):
    # Récupérer les étudiants avec leurs statistiques de présence
    students = User.objects.filter(role='etudiant').annotate(
        present_count=Count(
            Case(
                When(attendance__status='present', then=1),
                output_field=IntegerField()
            )
        ),
        absent_count=Count(
            Case(
                When(attendance__status='absent', then=1),
                output_field=IntegerField()
            )
        ),
        late_count=Count(
            Case(
                When(attendance__status='late', then=1),
                output_field=IntegerField()
            )
        )
    )
    
    return render(request, 'student_list.html', {'students': students})

#affichage des présences par session
@login_required
def attendance_by_session(request, session_id):
    """Affiche les présences pour une session spécifique"""
    session = get_object_or_404(Session, id=session_id)
    attendances = Attendance.objects.filter(session=session).select_related('student')
    
    context = {
        'session': session,
        'attendances': attendances,
        'present_count': attendances.filter(status='present').count(),
        'absent_count': attendances.filter(status='absent').count(),
        'late_count': attendances.filter(status='late').count(),
    }
    
    return render(request, 'attendance_by_session.html', context)

# Vérifier si l'utilisateur est délégué
def is_delegue(user):
    return user.is_authenticated and user.role == 'delegue'

# Dashboard délégué
@login_required(login_url='/login/')
def dashboard_delegue(request):
    """Dashboard délégué - VERSION COMPLÈTEMENT CORRIGÉE"""
    print(f" DASHBOARD_DELÉGUÉ appelé par: {request.user} (rôle: {request.user.role})")
    
    # Vérifier que l'utilisateur a le rôle délégué
    if request.user.role != 'delegue':
        messages.error(request, "Accès réservé aux délégués.")
        return redirect('dashboard')
    
    try:
        delegue = Delegue.objects.get(user=request.user)
        print(f" Délégué trouvé: {delegue.user.username} - Classe: {delegue.classe.name}")
    except Delegue.DoesNotExist:
        messages.error(request, "Profil délégué non trouvé. Contactez l'administrateur.")
        return redirect('dashboard')
    
    # Récupérer les données AVEC TOUTES LES CORRECTIONS
    classe = delegue.classe
    today = timezone.now().date()
    
    print(f"Date du jour: {today}")
    print(f" Classe du délégué: {classe.name} (ID: {classe.id})")
    
    # CORRECTION : Sessions du jour pour sa classe
    sessions_du_jour = Session.objects.filter(
        course=classe,
        scheduled_date=today
    ).order_by('start_time')
    
    print(f" Sessions trouvées: {sessions_du_jour.count()}")
    
    # Détail des sessions
    for session in sessions_du_jour:
        print(f"   - {session.get_course_name()}: {session.start_time} à {session.end_time} (Statut: {session.status})")
    
    # Présences du jour pour sa classe
    attendances_du_jour = Attendance.objects.filter(
        session__course=classe,
        session__scheduled_date=today
    ).select_related('student', 'session')
    
    # Statistiques
    present_count = attendances_du_jour.filter(status='present').count()
    late_count = attendances_du_jour.filter(status='late').count()
    absent_count = attendances_du_jour.filter(status='absent').count()
    
    # Présence personnelle du délégué
    ma_presence = Attendance.objects.filter(
        student=request.user,
        session__scheduled_date=today
    ).first()
    
    # CORRECTION : Salle habituelle
    salle_habituelle = classe.get_salle_habituelle() if hasattr(classe, 'get_salle_habituelle') else "Non définie"
    
    # CORRECTION : Total étudiants dans la classe
    total_etudiants = User.objects.filter(
        role='etudiant', 
        enrollment__course=classe
    ).count()
    
    context = {
        'classe': classe,
        'salle_habituelle': salle_habituelle,
        'sessions_du_jour': sessions_du_jour,
        'attendances_du_jour': attendances_du_jour,
        'present_count': present_count,
        'late_count': late_count,
        'absent_count': absent_count,
        'ma_presence': ma_presence,
        'total_etudiants': total_etudiants,
    }
    
    print("✅ Dashboard délégué chargé avec succès")
    return render(request, 'delegue/dashboard_delegue.html', context) 
    
 #creer un delegue
@login_required
@user_passes_test(lambda u: u.role == 'delegue')
def create_delegue_profile(request):
    """Vue pour créer un profil délégué si il n'existe pas"""
    try:
        # Vérifier si le profil existe déjà
        Delegue.objects.get(user=request.user)
        messages.info(request, "Votre profil délégué existe déjà.")
        return redirect('dashboard_delegue')
    except Delegue.DoesNotExist:
        pass
    
    if request.method == 'POST':
        classe_id = request.POST.get('classe')
        
        try:
            classe = Course.objects.get(id=classe_id)
            # Créer le profil délégué
            delegue = Delegue.objects.create(
                user=request.user,
                classe=classe
            )
            messages.success(request, f"Profil délégué créé pour la classe {classe.name}")
            return redirect('dashboard_delegue')
            
        except Course.DoesNotExist:
            messages.error(request, "Classe non valide.")
    
    # Afficher le formulaire de sélection de classe
    classes = Course.objects.all()
    return render(request, 'delegue/create_profile.html', {'classes': classes})   
# Évaluation du professeur
@login_required
@user_passes_test(is_delegue)
def evaluer_professeur(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    try:
        delegue = Delegue.objects.get(user=request.user)
        if session.course != delegue.classe:
            messages.error(request, "Vous ne pouvez évaluer que les professeurs de votre classe.")
            return redirect('dashboard_delegue')
    except Delegue.DoesNotExist:
        messages.error(request, "Profil délégué non trouvé.")
        return redirect('dashboard')
    if request.method == 'POST':
        form = EvaluationProfForm(request.POST)
        if form.is_valid():
            evaluation = form.save(commit=False)
            evaluation.session = session
            evaluation.delegue = Delegue.objects.get(user=request.user)
            evaluation.save()
            
            messages.success(request, "Évaluation enregistrée avec succès.")
            return redirect('dashboard_delegue')
    else:
        form = EvaluationProfForm()
    
    context = {
        'session': session,
        'form': form
    }
    return render(request, 'delegue/evaluer_prof.html', context)

# Modification du statut d'un étudiant
@login_required
@user_passes_test(is_delegue)
def modifier_statut_etudiant(request, attendance_id):
    """Modifier le statut d'un étudiant - VERSION CORRIGÉE"""
    print(f"MODIFIER_STATUT appelé par: {request.user}")
    
    try:
        attendance = get_object_or_404(Attendance, id=attendance_id)
        print(f" Présence à modifier: {attendance.student.username} - {attendance.session.get_course_name()}")
        
        # Vérifier que le délégué a le droit de modifier ce statut
        delegue = Delegue.objects.get(user=request.user)
        
        # CORRECTION : Vérifier que la session appartient à la classe du délégué
        if attendance.session.course != delegue.classe:
            print(f" Session ne correspond pas à la classe du délégué")
            messages.error(request, "Vous n'êtes pas autorisé à modifier cette présence.")
            return redirect('dashboard_delegue')
            
        print(f" Autorisation accordée pour la modification")
        
        if request.method == 'POST':
            nouveau_statut = request.POST.get('statut')
            raison = request.POST.get('raison', '')
            
            print(f" Nouveau statut: {nouveau_statut}, Raison: {raison}")
            
            if nouveau_statut in ['present', 'late', 'absent']:
                # Créer un historique de modification
                HistoriqueModification.objects.create(
                    attendance=attendance,
                    ancien_statut=attendance.status,
                    nouveau_statut=nouveau_statut,
                    modifie_par=request.user,
                    raison=raison
                )
                
                # Sauvegarder l'ancien statut pour le message
                ancien_statut = attendance.status
                attendance.status = nouveau_statut
                attendance.save()
                
                print(f" Statut modifié: {ancien_statut} → {nouveau_statut}")
                messages.success(request, f"Statut de {attendance.student.get_full_name()} modifié: {ancien_statut} → {nouveau_statut}")
            else:
                messages.error(request, "Statut invalide.")
            
            return redirect('dashboard_delegue')
        
        # Afficher le formulaire de modification
        context = {
            'attendance': attendance,
            'statuts': ['present', 'late', 'absent']
        }
        return render(request, 'delegue/modifier_statut.html', context)
        
    except Delegue.DoesNotExist:
        print(" Profil délégué non trouvé")
        messages.error(request, "Profil délégué non configuré.")
        return redirect('dashboard')
    except Exception as e:
        print(f" Erreur: {e}")
        messages.error(request, f"Erreur lors de la modification: {e}")
        return redirect('dashboard_delegue')    
        

#vue pour exporter en Excel la liste des etudiants par les délégués
@login_required
@user_passes_test(lambda u: u.role == 'delegue')
def liste_etudiants_delegue(request):
    """Liste des étudiants pour le délégué avec pagination et filtres"""
    try:
        delegue = Delegue.objects.get(user=request.user)
        classe = delegue.classe
        
        # Étudiants de la classe du délégué
        students = User.objects.filter(
            role='etudiant',
            enrollment__course=classe
        ).annotate(
            present_count=Count(Case(When(attendance__status='present', then=1))),
            absent_count=Count(Case(When(attendance__status='absent', then=1))),
            late_count=Count(Case(When(attendance__status='late', then=1)))
        )
        
        # Filtre de recherche
        search_query = request.GET.get('search', '')
        if search_query:
            students = students.filter(
                Q(username__icontains=search_query) |
                Q(first_name__icontains=search_query) |
                Q(last_name__icontains=search_query) |
                Q(email__icontains=search_query)
            )
        
        # Filtre par statut
        status_filter = request.GET.get('status', '')
        if status_filter:
            students = students.filter(attendance__status=status_filter).distinct()
        
        # Pagination
        paginator = Paginator(students, 20)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        return render(request, 'delegue/liste_etudiants.html', {
            'students': page_obj,
            'classe': classe,
            'search_query': search_query,
            'status_filter': status_filter
        })
        
    except Delegue.DoesNotExist:
        messages.error(request, "Profil délégué non trouvé.")
        return redirect('dashboard') 

 #exporter en PDF la liste des etudiants par prof avec les statuts
@login_required
@user_passes_test(lambda u: u.role == 'prof')
def export_etudiants_excel_prof(request):
    """Export Excel des étudiants pour le professeur avec statut"""
    # Étudiants avec statistiques
    students = User.objects.filter(role='etudiant').annotate(
        present_count=Count(Case(When(attendance__status='present', then=1))),
        absent_count=Count(Case(When(attendance__status='absent', then=1))),
        late_count=Count(Case(When(attendance__status='late', then=1)))
    )
    
    data = []
    for student in students:
        # Déterminer le statut actuel
        last_attendance = student.attendance_set.order_by('-check_in_time').first()
        statut_actuel = last_attendance.get_status_display() if last_attendance else 'Non enregistré'
        
        data.append({
            'Matricule': student.username,
            'Nom': student.last_name,
            'Prénom': student.first_name,
            'Email': student.email,
            'Statut actuel': statut_actuel,
            'Présences': student.present_count,
            'Retards': student.late_count,
            'Absences': student.absent_count,
            'Taux de présence': f"{((student.present_count + student.late_count) / (student.present_count + student.late_count + student.absent_count) * 100):.1f}%" if (student.present_count + student.late_count + student.absent_count) > 0 else "0%"
        })
    
    df = pd.DataFrame(data)
    response = HttpResponse(content_type='application/vnd.ms-excel')
    response['Content-Disposition'] = 'attachment; filename="liste_etudiants_avec_statut.xlsx"'
    
    df.to_excel(response, index=False)
    return response        

@login_required
def stats_etudiant(request):
    """Statistiques spécifiques pour l'étudiant connecté - VERSION COMPLÈTE"""
    print(f" STATS_ETUDIANT appelée par: {request.user} (rôle: {request.user.role})")
    
    # Vérification simple du rôle - AUTORISER les étudiants
    if request.user.role not in ['etudiant', 'delegue']:
        print(f" Accès refusé - Rôle: {request.user.role}")
        messages.error(request, "Cette page est réservée aux étudiants.")
        
        # Rediriger vers la page appropriée
        if request.user.role == 'prof':
            return redirect('dashboard_prof')
        elif request.user.role == 'admin':
            return redirect('/admin/')
        else:
            return redirect('dashboard')
    
    try:
        student = request.user
        print(f" Calcul des stats pour: {student.get_full_name()}")
        
        # Récupérer les présences avec les relations
        attendances = Attendance.objects.filter(student=student).select_related('session__course')
        print(f" Nombre total de présences: {attendances.count()}")
        
        # Statistiques de base
        present_count = attendances.filter(status='present').count()
        late_count = attendances.filter(status='late').count()
        absent_count = attendances.filter(status='absent').count()
        total = present_count + late_count + absent_count
        
        print(f"Stats calculées - Présents: {present_count}, Retards: {late_count}, Absents: {absent_count}")
        
        # Taux de présence
        global_presence_rate = 0
        if total > 0:
            global_presence_rate = round((present_count + late_count) / total * 100, 1)
        
        # Pourcentages individuels
        present_percentage = round((present_count / total * 100), 1) if total > 0 else 0
        late_percentage = round((late_count / total * 100), 1) if total > 0 else 0
        absent_percentage = round((absent_count / total * 100), 1) if total > 0 else 0
        
        # Statistiques par cours
        course_stats = []
        enrollments = Enrollment.objects.filter(student=student)
        
        print(f" Cours inscrits: {enrollments.count()}")
        
        for enrollment in enrollments:
            course = enrollment.course
            course_attendances = attendances.filter(session__course=course)
            course_total = course_attendances.count()
            
            if course_total > 0:
                course_present = course_attendances.filter(status='present').count()
                course_late = course_attendances.filter(status='late').count()
                course_absent = course_attendances.filter(status='absent').count()
                
                course_presence_rate = round((course_present + course_late) / course_total * 100, 1)
                
                course_stats.append({
                    'course_name': course.name,
                    'course_code': course.code,
                    'present': course_present,
                    'late': course_late,
                    'absent': course_absent,
                    'total': course_total,
                    'presence_rate': course_presence_rate
                })
        
        # Présences récentes
        recent_attendances = attendances.order_by('-check_in_time')[:10]
        
        context = {
            'stats': {
                'present_count': present_count,
                'late_count': late_count,
                'absent_count': absent_count,
                'total_attendances': total,
                'global_presence_rate': global_presence_rate,
            },
            'present_percentage': present_percentage,
            'late_percentage': late_percentage,
            'absent_percentage': absent_percentage,
            'course_stats': course_stats,
            'recent_attendances': recent_attendances,
        }
        
        print(" Stats préparées avec succès")
        return render(request, 'student/stats.html', context)
        
    except Exception as e:
        print(f" ERREUR dans stats_etudiant: {e}")
        import traceback
        traceback.print_exc()
        messages.error(request, f"Erreur lors du chargement des statistiques: {e}")
        return redirect('dashboard_etudiant')
#  vue temporaire pour debugger
@login_required
def check_session_coordinates(request, session_id):
    """Vérifier les coordonnées d'une session"""
    session = get_object_or_404(Session, id=session_id)
    
    # Test avec une position connue
    test_position = {
        'lat': 4.051056,  # Coordonnées de référence
        'lng': 9.767869   # À adapter à votre université
    }
    
    if session.latitude and session.longitude:
        distance = calculate_distance(
            float(session.latitude), float(session.longitude),
            test_position['lat'], test_position['lng']
        )
    else:
        distance = None
    
    return JsonResponse({
        'session_lat': float(session.latitude) if session.latitude else None,
        'session_lng': float(session.longitude) if session.longitude else None,
        'session_radius': session.radius,
        'test_distance': distance,
        'problem': 'Coordonnées probablement incorrectes' if distance and distance > 1000 else 'Coordonnées OK'
    })    