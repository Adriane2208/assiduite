from django import forms
from .models import Course, Session, Attendance, Enrollment, User

from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth import get_user_model
from .models import EvaluationProfesseur

class SessionForm(forms.ModelForm):
    #new_course_name = forms.CharField(
        #required=False,
        #max_length=200,
        #label="Ou créer un nouveau cours",
        #widget=forms.TextInput(attrs={
            #'class': 'form-control',
            #'placeholder': 'Ex: GID 214'
        #})
   # )
    
    class Meta:
        model = Session
        fields = ['course', 'classroom', 'scheduled_date', 'start_time', 'end_time',
                  'latitude', 'longitude', 'radius', 'status']
        widgets = {
            'scheduled_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'start_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'end_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'course': forms.Select(attrs={'class': 'form-select'}),
            'classroom': forms.TextInput(attrs={'class': 'form-control'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'radius': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            
            'status': forms.Select(attrs={'class': 'form-select'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super(SessionForm, self).__init__(*args, **kwargs)
        
        if user and user.is_authenticated and user.role == 'prof':
            #  FILTRER : seulement les cours de ce professeur
            self.fields['course'].queryset = Course.objects.filter(professor=user)
        else:
            self.fields['course'].queryset = Course.objects.none()
        
        self.fields['course'].empty_label = "Sélectionnez un cours"
        self.fields['course'].required = True         
        # Masquer les champs de géolocalisation s'ils ne sont pas nécessaires
        self.fields['latitude'].widget = forms.HiddenInput()
        self.fields['longitude'].widget = forms.HiddenInput()
    
    def clean(self):
        cleaned_data = super().clean()
        course = cleaned_data.get('course')
        
        # Validation : le cours doit être sélectionné
        if not course:
            raise forms.ValidationError("Vous devez sélectionner un cours existant.")
        
        return cleaned_data


User = get_user_model()


class CustomAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nom d\'utilisateur'
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mot de passe'
        })
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Nom d\'utilisateur'

class CustomUserCreationForm(UserCreationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nom d\'utilisateur'
        })
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Adresse email'
        })
    )
    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mot de passe'
        })
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirmation du mot de passe'
        })
    )
    role = forms.ChoiceField(
        choices=User.ROLE_CHOICES,
        widget=forms.Select(attrs={
            'class': 'form-control'
        })
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2', 'role')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Supprimer les aides de mot de passe
        self.fields['password1'].help_text = None
        self.fields['password2'].help_text = None

 #Evaluation du professeur par le delegue
class EvaluationProfForm(forms.ModelForm):
    class Meta:
        model = EvaluationProfesseur
        fields = ['ponctualite', 'preparation_cours', 'qualite_enseignement', 'respect_horaire', 'commentaires']
        widgets = {
            'ponctualite': forms.RadioSelect(choices=EvaluationProfesseur.NOTE_CHOICES),
            'preparation_cours': forms.RadioSelect(choices=EvaluationProfesseur.NOTE_CHOICES),
            'qualite_enseignement': forms.RadioSelect(choices=EvaluationProfesseur.NOTE_CHOICES),
            'commentaires': forms.Textarea(attrs={'rows': 4}),
        }