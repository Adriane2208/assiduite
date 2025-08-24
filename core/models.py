from django.db import models
from django.utils import timezone
from django.contrib.auth.models import AbstractUser
import uuid

class User(AbstractUser):
    ROLE_CHOICES = [
        ('admin', 'Administrateur'),
        ('prof', 'Professeur'),
        ('etudiant', 'Étudiant'),
    ]
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='etudiant')
    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name="custom_user_set",
        related_query_name="user",
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name="custom_user_set",
        related_query_name="user",
    )
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

class Course(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, unique=True)
    professor = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'prof'})
    description = models.TextField(blank=True)
    credits = models.PositiveIntegerField(default=3)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['name']
    def __str__(self):
        return f"{self.code} - {self.name}"

class Enrollment(models.Model):
    student = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'etudiant'})
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        unique_together = ['student', 'course']
    def __str__(self):
        return f"{self.student.username} - {self.course.code}"

class Session(models.Model):
    STATUS_CHOICES = (
        ('planned', 'Planifiée'),
        ('active', 'Active'),
        ('completed', 'Terminée'),
        ('cancelled', 'Annulée'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True)  # Rendre optionnel
    course_name_manual = models.CharField(max_length=200, blank=True, verbose_name="Nom du cours (manuel)")
    professor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sessions_taught', limit_choices_to={'role': 'prof'})
    scheduled_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    classroom = models.CharField(max_length=100)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    radius = models.PositiveIntegerField(default=50, help_text="Rayon de tolérance en mètres")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='planned')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-scheduled_date', 'start_time']
    
    def __str__(self):
        course_name = self.get_course_name()
        return f"{course_name} - {self.scheduled_date} {self.start_time}"
    
    def get_course_name(self):
        """Retourne le nom du cours, soit depuis le modèle Course, soit manuel"""
        if self.course:
            return self.course.name
        return self.course_name_manual or "Cours non spécifié"
    
    def is_active(self):
        return self.status == 'active'

class Attendance(models.Model):
    STATUS_CHOICES = (
        ('present', 'Présent'),
        ('late', 'En retard'),
        ('absent', 'Absent'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    student = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'etudiant'})
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='absent')
    check_in_time = models.DateTimeField(null=True, blank=True)
    student_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    student_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['session', 'student']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.student.username} - {self.session.get_course_name()} - {self.get_status_display()}"
    
    def save(self, *args, **kwargs):
        # Déterminer automatiquement le statut en fonction de l'heure d'arrivée
        if self.check_in_time:
            session_start = timezone.make_aware(
                timezone.datetime.combine(self.session.scheduled_date, self.session.start_time)
            )
            time_difference = self.check_in_time - session_start
            minutes_late = time_difference.total_seconds() / 60
            if minutes_late <= 15:
                self.status = 'present'
            elif minutes_late <= 30:
                self.status = 'late'
            else:
                self.status = 'absent'
        super().save(*args, **kwargs)