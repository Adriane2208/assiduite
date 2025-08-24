from django.contrib import admin
from .models import Course, Session, Attendance, Enrollment, User

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'professor', 'credits', 'is_active', 'created_at')
    search_fields = ('name', 'code')

@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ('course', 'scheduled_date', 'start_time', 'end_time', 'classroom', 'status')
    list_filter = ('course', 'status')

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'session', 'status', 'check_in_time')
    list_filter = ('status',)

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'enrolled_at')
    list_filter = ('course',)

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'role', 'is_active', 'is_staff')
    search_fields = ('username', 'email')