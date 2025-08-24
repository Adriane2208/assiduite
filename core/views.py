from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
import csv
import json
import math
from django.utils import timezone
from datetime import date

from .models import Course, Session, Attendance, Enrollment
from .forms import SessionForm

User = get_user_model()  # Définition unique de User

# 🏠 Page d'accueil
def index(request):
    return render(request, 'index.html')

# 📚 CRUD Course
def add_course(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code')
        professor_id = request.POST.get('professor')
        description = request.POST.get('description')
        credits = request.POST.get('credits')
        is_active = request.POST.get('is_active') == 'true'
        
        professor = User.objects.get(id=professor_id)
        Course.objects.create(
            name=name,
            code=code,
            professor=professor,
            description=description,
            credits=credits,
            is_active=is_active
        )
        return redirect('course_list')
    
    professors = User.objects.filter(role='prof')
    return render(request, 'create_course.html', {'professors': professors})

def course_list(request):
    courses = Course.objects.all()
    return render(request, 'course_list.html', {'courses': courses})

def course_detail(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    return render(request, 'course_detail.html', {'course': course})

# 🕒 CRUD Sessions
def add_session(request):
    if request.user.role != 'prof':
        messages.error(request, 'Accès réservé aux professeurs.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = SessionForm(request.POST, user=request.user)
        if form.is_valid():
            # Gérer la création du cours si nécessaire
            new_course_name = form.cleaned_data.get('new_course_name')
            course = form.cleaned_data.get('course')
            
            if new_course_name and not course:
                # Créer un nouveau cours automatiquement
                course = Course.objects.create(
                    name=new_course_name,
                    code=f"MANU_{timezone.now().strftime('%Y%m%d_%H%M%S')}",
                    professor=request.user,
                    description=f"Cours créé automatiquement - {new_course_name}",
                    credits=3,
                    is_active=True
                )
                messages.info(request, f'Nouveau cours "{new_course_name}" créé automatiquement.')
            
            # Créer la session
            session = Session.objects.create(
                course=course,
                professor=request.user,
                classroom=form.cleaned_data['classroom'],
                scheduled_date=form.cleaned_data['scheduled_date'],
                start_time=form.cleaned_data['start_time'],
                end_time=form.cleaned_data['end_time'],
                latitude=form.cleaned_data['latitude'],
                longitude=form.cleaned_data['longitude'],
                radius=form.cleaned_data['radius'],
                status=form.cleaned_data['status']
            )
            
            messages.success(request, 'Session créée avec succès!')
            return redirect('session_list')
    else:
        form = SessionForm(user=request.user)
    
    return render(request, 'create_session.html', {'form': form})

def session_list(request):
    sessions = Session.objects.all()
    return render(request, 'session_list.html', {'sessions': sessions})

def session_detail(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    return render(request, 'session_detail.html', {'session': session})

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
    session.status = 'active'
    session.save()
    return redirect('session_list')

def deactivate_session(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    session.status = 'completed'
    session.save()
    return redirect('session_list')

def past_sessions(request):
    past_sessions = Session.objects.filter(scheduled_date__lt=timezone.now().date())
    return render(request, 'past_sessions.html', {'past_sessions': past_sessions})

# ✅ CRUD Attendance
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

# 👥 Gestion des étudiants
def student_list(request):
    students = User.objects.filter(role='etudiant')
    return render(request, 'student_list.html', {'students': students})

def student_detail(request, student_id):
    student = get_object_or_404(User, id=student_id, role='etudiant')
    attendances = Attendance.objects.filter(student=student)
    return render(request, 'student_detail.html', {'student': student, 'attendances': attendances})

def liste_etudiants(request):
    students = User.objects.filter(role='etudiant')
    return render(request, 'student_list.html', {'students': students})

# 🔐 Authentification - VERSION CORRIGÉE
def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        role = request.POST.get('role')

        print(f"Tentative de connexion: {username}, rôle: {role}")  # Debug

        # Authentifier l'utilisateur
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            print(f"Utilisateur trouvé: {user.username}, rôle: {user.role}, actif: {user.is_active}")  # Debug
            
            # Vérifier si le compte est active
            if not user.is_active:
                return render(request, 'login.html', {
                    'error': 'Votre compte est désactivé. Contactez l\'administrateur.'
                })
            
            # Vérifier que le rôle correspond
            if user.role == role:
                login(request, user)
                print(f"Connexion réussie pour {user.username}")  # Debug
                
                # Redirection en fonction du rôle
                if role == 'etudiant':
                    return redirect('dashboard_etudiant')
                elif role == 'prof':
                    return redirect('dashboard_prof')
                elif role == 'admin':
                    return redirect('/admin/')
                else:
                    return redirect('index')
            else:
                print(f"Rôle incorrect: attendu {role}, obtenu {user.role}")  # Debug
                return render(request, 'login.html', {
                    'error': f"Rôle incorrect. Votre compte est enregistré comme {user.get_role_display()}."
                })
        else:
            print("Échec de l'authentification")  # Debug
            
            # Vérifier si l'utilisateur existe mais le mot de passe est incorrect
            try:
                user_exists = User.objects.get(username=username)
                return render(request, 'login.html', {
                    'error': 'Mot de passe incorrect'
                })
            except User.DoesNotExist:
                return render(request, 'login.html', {
                    'error': 'Nom d\'utilisateur incorrect'
                })
    
    return render(request, 'login.html')

# 📝 Inscription - VERSION CORRIGÉE
def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        role = request.POST.get('role')

        print(f"Tentative d'inscription: {username}, rôle: {role}")  # Debug

        # Validation des mots de passe
        if password1 != password2:
            return render(request, 'register.html', {'error': 'Les mots de passe ne correspondent pas.'})

        # Vérifier si l'utilisateur existe déjà
        if User.objects.filter(username=username).exists():
            return render(request, 'register.html', {'error': 'Ce nom d\'utilisateur existe déjà.'})

        try:
            # Création de l'utilisateur avec create_user (hachage automatique du mot de passe)
            user = User.objects.create_user(
                username=username, 
                email=email, 
                password=password1
            )
            user.role = role
            user.save()
            
            print(f"Utilisateur créé: {user.username}, rôle: {user.role}")  # Debug
            
            # Connecter automatiquement l'utilisateur
            login(request, user)
            
            # Redirection en fonction du rôle
            if role == 'etudiant':
                return redirect('dashboard_etudiant')
            elif role == 'prof':
                return redirect('dashboard_prof')
            else:
                return redirect('index')
                
        except IntegrityError as e:
            print(f"Erreur d'intégrité: {e}")  # Debug
            return render(request, 'register.html', {
                'error': 'Erreur lors de la création du compte. Veuillez réessayer.'
            })
        except Exception as e:
            print(f"Erreur générale: {e}")  # Debug
            return render(request, 'register.html', {
                'error': 'Une erreur inattendue s\'est produite. Veuillez réessayer.'
            })
    
    return render(request, 'register.html')

# 🧑‍🎓 Dashboards
@login_required
def dashboard(request):
    if request.user.role == 'etudiant':
        return redirect('dashboard_etudiant')
    elif request.user.role == 'prof':
        return redirect('dashboard_prof')
    elif request.user.role == 'admin':
        return redirect('/admin/')
    return redirect('login')

@login_required
def dashboard_etudiant(request):
    if request.user.role != 'etudiant':
        return redirect('dashboard')
    
    # Récupérer les sessions d'aujourd'hui
    today = timezone.now().date()
    today_sessions = Session.objects.filter(
        scheduled_date=today
    )
    
    # Récupérer les présences récentes
    recent_attendances = Attendance.objects.filter(
        student=request.user
    ).select_related('session__course').order_by('-check_in_time')[:5]
    
    # Calculer les statistiques
    attendances = Attendance.objects.filter(student=request.user)
    stats = {
        'present': attendances.filter(status='present').count(),
        'absent': attendances.filter(status='absent').count(),
        'late': attendances.filter(status='late').count(),
    }
    
    context = {
        'today_sessions': today_sessions,
        'recent_attendances': recent_attendances,
        'stats': stats,
    }
    return render(request, 'student/dashboard_etudiant.html', context)

@login_required
def dashboard_prof(request):
    if request.user.role != 'prof':
        return redirect('dashboard')
    
    sessions = Session.objects.filter(professor=request.user)
    
    # Calculer les statistiques pour le dashboard
    active_sessions_count = sessions.filter(status='active').count()
    total_students = User.objects.filter(role='etudiant').count()
    
    # Présences aujourd'hui
    today_attendances = Attendance.objects.filter(
        session__professor=request.user,
        check_in_time__date=timezone.now().date()
    ).count()
    
    # Total des cours du professeur
    total_courses = Course.objects.filter(professor=request.user).count()
    
    # Sessions récentes (5 dernières)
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

# ✅ Marquer présence
@login_required
def mark_attendance(request):
    if request.user.role != 'etudiant':
        return redirect('dashboard')
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            session_id = data.get('session')
            student_lat = data.get('latitude')
            student_lng = data.get('longitude')
            
            session = get_object_or_404(Session, id=session_id)
            
            # Vérifier si la session est active
            if session.status != 'active':
                return JsonResponse({'success': False, 'message': 'Cette session n\'est pas active.'})
            
            # Vérifier si l'étudiant est déjà marqué présent
            if Attendance.objects.filter(student=request.user, session=session).exists():
                return JsonResponse({'success': False, 'message': 'Vous avez déjà marqué votre présence pour cette session.'})
            
            # Vérifier la géolocalisation
            if session.latitude and session.longitude and student_lat and student_lng:
                # Calculer la distance entre l'étudiant et la salle
                distance = calculate_distance(
                    float(session.latitude), 
                    float(session.longitude),
                    float(student_lat),
                    float(student_lng)
                )
                
                if distance > session.radius:
                    return JsonResponse({
                        'success': False, 
                        'message': f'Vous êtes trop éloigné de la salle. Distance: {distance:.0f}m (max: {session.radius}m)'
                    })
            
            # Créer l'enregistrement de présence
            attendance = Attendance.objects.create(
                student=request.user,
                session=session,
                student_latitude=student_lat,
                student_longitude=student_lng,
                check_in_time=timezone.now()
            )
            
            return JsonResponse({
                'success': True, 
                'message': f'Présence enregistrée: {attendance.get_status_display()}'
            })
            
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Erreur: {str(e)}'})
    
    sessions = Session.objects.filter(status='active', scheduled_date=timezone.now().date())
    return render(request, 'student/mark_attendance.html', {'sessions': sessions})

# 📊 Statistiques
@login_required
def stats(request):
    if request.user.role == 'etudiant':
        # Statistiques pour étudiant
        attendances = Attendance.objects.filter(student=request.user)
        total = attendances.count()
        
        stats = {
            'present': attendances.filter(status='present').count(),
            'absent': attendances.filter(status='absent').count(),
            'late': attendances.filter(status='late').count(),
        }
        
        # Calculer les pourcentages
        present_percentage = (stats['present'] / total * 100) if total > 0 else 0
        late_percentage = (stats['late'] / total * 100) if total > 0 else 0
        absent_percentage = (stats['absent'] / total * 100) if total > 0 else 0
        
        # Statistiques par cours
        course_stats = []
        courses = Course.objects.all()  # Simplifié pour l'exemple
        
        for course in courses:
            course_attendances = attendances.filter(session__course=course)
            course_total = course_attendances.count()
            
            if course_total > 0:
                course_stats.append({
                    'name': course.name,
                    'present': course_attendances.filter(status='present').count(),
                    'late': course_attendances.filter(status='late').count(),
                    'absent': course_attendances.filter(status='absent').count(),
                    'presence_rate': (course_attendances.filter(status__in=['present', 'late']).count() / course_total * 100)
                })
        
        context = {
            'stats': stats,
            'present_percentage': present_percentage,
            'late_percentage': late_percentage,
            'absent_percentage': absent_percentage,
            'course_stats': course_stats,
        }
        return render(request, 'student/stats.html', context)
    else:
        # Statistiques pour professeur (à implémenter)
        return render(request, 'stats.html', {})

def statistics(request):
    return render(request, 'statistics.html')

def reports(request):
    return render(request, 'reports.html')

def generate_report(request):
    return render(request, 'generate_report.html')

# Fonction utilitaire pour calculer la distance
def calculate_distance(lat1, lon1, lat2, lon2):
    # Formule de Haversine pour calculer la distance entre deux points GPS
    R = 6371000  # Rayon de la Terre en mètres
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi/2) * math.sin(delta_phi/2) + \
        math.cos(phi1) * math.cos(phi2) * \
        math.sin(delta_lambda/2) * math.sin(delta_lambda/2)
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c

# Alias pour la compatibilité avec les URLs existantes
ajouter_cours = add_course
ajouter_session = add_session
ajouter_presence = add_attendance
presence_list = attendance_list
mark_presence = mark_attendance