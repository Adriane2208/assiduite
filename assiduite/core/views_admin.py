from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Count, Q
from .models import User, Course, Session, Attendance

def is_admin(user):
    return user.is_authenticated and user.role == 'admin'

@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    total_users = User.objects.count()
    total_students = User.objects.filter(role='etudiant').count()
    total_professors = User.objects.filter(role='prof').count()
    today_sessions = Session.objects.filter(scheduled_date=timezone.now().date()).count()
    
    # Statistiques supplémentaires
    active_sessions = Session.objects.filter(status='active').count()
    total_courses = Course.objects.count()
    today_attendances = Attendance.objects.filter(
        check_in_time__date=timezone.now().date()
    ).count()
    
    # Sessions récentes
    recent_sessions = Session.objects.select_related('course', 'professor').order_by('-scheduled_date')[:5]
    
    context = {
        'total_users': total_users,
        'total_students': total_students,
        'total_professors': total_professors,
        'today_sessions': today_sessions,
        'active_sessions': active_sessions,
        'total_courses': total_courses,
        'today_attendances': today_attendances,
        'recent_sessions': recent_sessions,
    }
    
    return render(request, 'admin/dashboard.html', context)

@login_required
@user_passes_test(is_admin)
def user_management(request):
    users = User.objects.all().order_by('-date_joined')
    
    # Compter les utilisateurs par rôle
    admin_count = users.filter(role='admin').count()
    prof_count = users.filter(role='prof').count()
    student_count = users.filter(role='etudiant').count()
    
    context = {
        'users': users,
        'admin_count': admin_count,
        'prof_count': prof_count,
        'student_count': student_count,
    }
    return render(request, 'admin/user_management.html', context)

@login_required
@user_passes_test(is_admin)
def course_management(request):
    courses = Course.objects.select_related('professor').all()
    active_courses = courses.filter(is_active=True).count()
    professors_count = User.objects.filter(role='prof').count()
    
    context = {
        'courses': courses,
        'active_courses': active_courses,
        'professors_count': professors_count,
    }
    return render(request, 'admin/course_management.html', context)

@login_required
@user_passes_test(is_admin)
def session_management(request):
    sessions = Session.objects.select_related('course', 'professor').all()
    
    # Statistiques
    today_sessions = sessions.filter(scheduled_date=timezone.now().date()).count()
    active_sessions = sessions.filter(status='active').count()
    upcoming_sessions = sessions.filter(
        scheduled_date__gte=timezone.now().date(),
        scheduled_date__lte=timezone.now().date() + timezone.timedelta(days=7)
    ).count()
    
    context = {
        'sessions': sessions,
        'today_sessions': today_sessions,
        'active_sessions': active_sessions,
        'upcoming_sessions': upcoming_sessions,
    }
    return render(request, 'admin/session_management.html', context)

@login_required
@user_passes_test(is_admin)
def reports(request):
    # Statistiques de base
    courses = Course.objects.all()
    professors = User.objects.filter(role='prof')
    
    # Statistiques des présences (exemple simplifié)
    course_stats = []
    for course in courses:
        sessions = Session.objects.filter(course=course)
        attendances = Attendance.objects.filter(session__in=sessions)
        
        present = attendances.filter(status='present').count()
        late = attendances.filter(status='late').count()
        absent = attendances.filter(status='absent').count()
        total = present + late + absent
        
        attendance_rate = (present + late) / total * 100 if total > 0 else 0
        
        course_stats.append({
            'course_name': course.name,
            'present': present,
            'late': late,
            'absent': absent,
            'attendance_rate': round(attendance_rate, 1)
        })
    
    context = {
        'courses': courses,
        'professors': professors,
        'course_stats': course_stats,
    }
    return render(request, 'admin/reports.html', context)