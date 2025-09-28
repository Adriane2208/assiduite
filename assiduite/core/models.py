from django.db import models
from django.utils import timezone
from django.contrib.auth.models import AbstractUser
from django.db.models import Q
import uuid
from datetime import datetime


class User(AbstractUser):
    ROLE_CHOICES = [
        ('admin', 'Administrateur'),
        ('prof', 'Professeur'),
        ('etudiant', 'Étudiant'),
        ('delegue', 'Délégué de classe'),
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
    
    def get_current_status(self):
        last_attendance = self.attendance_set.last()
        return last_attendance.status if last_attendance else 'undefined'
    
    def get_current_status_display(self):
        status = self.get_current_status()
        return {
            'present': 'Présent',
            'absent': 'Absent', 
            'late': 'En retard',
            'undefined': 'Non défini'
        }.get(status, 'Non défini')

class Course(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, unique=True)
    professor = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'prof'}, related_name='courses_taught')
    description = models.TextField(blank=True)
    credits = models.PositiveIntegerField(default=5)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ['code', 'professor']
    
    def __str__(self):
        return f"{self.code} - {self.name} (Prof: {self.professor.username})"
    def get_salle_habituelle(self):
        """Retourne la salle la plus utilisée pour ce cours"""
        from django.db.models import Count
        
        # Compter les occurrences de chaque salle
        salles_count = self.session_set.values('classroom').annotate(
            count=Count('classroom')
        ).order_by('-count')
        
        if salles_count:
            return salles_count[0]['classroom']
        return "Salle non définie"    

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
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    #course_name_manual = models.CharField(max_length=200, blank=True, verbose_name="Nom du cours (manuel)")
    professor = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sessions_taught', limit_choices_to={'role': 'prof'})
    scheduled_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    classroom = models.CharField(max_length=100)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    radius = models.PositiveIntegerField(default=100, help_text="Rayon de tolérance en mètres")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='planned')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-scheduled_date', 'start_time']
    
    def __str__(self):
        return f"{self.get_course_name()} - {self.scheduled_date} {self.start_time}"
    
    def get_course_name(self):
        if self.course:
            return self.course.name
        return self.course_name_manual or "Cours non spécifié"
    
    def is_active(self):
        return self.status == 'active'
    
    @property
    def duration(self):
        if self.start_time and self.end_time:
            start_dt = datetime.combine(self.scheduled_date, self.start_time)
            end_dt = datetime.combine(self.scheduled_date, self.end_time)
            return (end_dt - start_dt).total_seconds() // 60
        return 0
    
    def is_currently_active(self):
        now = timezone.now()
        
        if self.status != 'active':
            return False
        
        session_start = timezone.make_aware(
            datetime.combine(self.scheduled_date, self.start_time)
        )
        session_end = timezone.make_aware(
            datetime.combine(self.scheduled_date, self.end_time)
        )
        
        return session_start <= now <= session_end
    
    @property
    def time_remaining(self):
        if not self.is_currently_active():
            return 0
        
        now = timezone.now()
        session_end = timezone.make_aware(
            datetime.combine(self.scheduled_date, self.end_time)
        )
        
        return max(0, (session_end - now).total_seconds() / 60)
    @property
    def time_elapsed(self):
        """Temps écoulé depuis le début de la session en minutes"""
        if not self.is_currently_active():
            return 0
        
        now = timezone.now()
        session_start = timezone.make_aware(
            datetime.combine(self.scheduled_date, self.start_time)
        )
        
        return max(0, (now - session_start).total_seconds() / 60)    
    
    def check_and_update_status(self):
        now = timezone.now()
        session_end = timezone.make_aware(
            datetime.combine(self.scheduled_date, self.end_time)
        )
        
        if self.status == 'active' and now > session_end:
            self.status = 'completed'
            self.save()
            return True
        return False
    @property
    def present_count(self):
        """Retourne le nombre de présences pour cette session"""
        return self.attendance_set.filter(status='present').count()
    
    @property
    def absent_count(self):
        """Retourne le nombre d'absences pour cette session"""
        return self.attendance_set.filter(status='absent').count()
    
    @property
    def late_count(self):
        """Retourne le nombre de retards pour cette session"""
        return self.attendance_set.filter(status='late').count()
    
    @property
    def total_attendances(self):
        """Retourne le nombre total de présences enregistrées"""
        return self.attendance_set.count()
    
    def get_attendance_rate(self):
        """Retourne le taux de présence en pourcentage"""
        if self.total_attendances > 0:
            return round((self.present_count + self.late_count) / self.total_attendances * 100, 1)
        return 0    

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
        if self.check_in_time:
            session_start = timezone.make_aware(
                datetime.combine(self.session.scheduled_date, self.session.start_time)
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

class Delegue(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, limit_choices_to={'role': 'delegue'})
    classe = models.ForeignKey(Course, on_delete=models.CASCADE, verbose_name="Classe représentée")
    date_nomination = models.DateField(auto_now_add=True)
    est_actif = models.BooleanField(default=True)
    
    def __str__(self):
        return f"Délégué: {self.user.get_full_name()} - {self.classe.name}"
    
    class Meta:
        verbose_name = "Délégué"
        verbose_name_plural = "Délégués"

class EvaluationProfesseur(models.Model):
    NOTE_CHOICES = [
        (1, '1 - Très insatisfaisant'),
        (2, '2 - Insatisfaisant'),
        (3, '3 - Satisfaisant'),
        (4, '4 - Bon'),
        (5, '5 - Excellent'),
    ]
    
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    delegue = models.ForeignKey(Delegue, on_delete=models.CASCADE)
    ponctualite = models.IntegerField(choices=NOTE_CHOICES, verbose_name="Ponctualité")
    preparation_cours = models.IntegerField(choices=NOTE_CHOICES, verbose_name="Préparation du cours")
    qualite_enseignement = models.IntegerField(choices=NOTE_CHOICES, verbose_name="Qualité d'enseignement")
    respect_horaire = models.BooleanField(verbose_name="A respecté la plage horaire")
    commentaires = models.TextField(blank=True, verbose_name="Commentaires")
    date_evaluation = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['session', 'delegue']
    
    def note_moyenne(self):
        total = self.ponctualite + self.preparation_cours + self.qualite_enseignement
        return round(total / 3, 1) if total > 0 else 0

class HistoriqueModification(models.Model):
    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE)
    ancien_statut = models.CharField(max_length=10, choices=Attendance.STATUS_CHOICES)
    nouveau_statut = models.CharField(max_length=10, choices=Attendance.STATUS_CHOICES)
    modifie_par = models.ForeignKey(User, on_delete=models.CASCADE)
    date_modification = models.DateTimeField(auto_now_add=True)
    raison = models.TextField(blank=True)
    
    def __str__(self):
        return f"Modification par {self.modifie_par.username} le {self.date_modification}"

class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    student_id = models.CharField(max_length=20, unique=True)
    phone_number = models.CharField(max_length=15, blank=True)
    
    def __str__(self):
        return f"{self.user.get_full_name()} ({self.student_id})"        