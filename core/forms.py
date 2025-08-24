from django import forms
from .models import Course, Session, Attendance, Enrollment, User

class SessionForm(forms.ModelForm):
    new_course_name = forms.CharField(
        required=False,
        max_length=200,
        label="Ou créer un nouveau cours",
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: Mathématiques Avancées L2'
        })
    )
    
    class Meta:
        model = Session
        fields = ['course', 'classroom', 'scheduled_date', 'start_time', 'end_time', 'latitude', 'longitude', 'radius', 'status']
        widgets = {
            'scheduled_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'start_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'end_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'course': forms.Select(attrs={'class': 'form-select'}),
            'classroom': forms.TextInput(attrs={'class': 'form-control'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'readonly': 'readonly'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'readonly': 'readonly'}),
            'radius': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super(SessionForm, self).__init__(*args, **kwargs)
        
        if user:
            # Filtrer les cours pour n'afficher que ceux du professeur connecté
            self.fields['course'].queryset = Course.objects.filter(professor=user)
        
        # Rendre le champ course optionnel
        self.fields['course'].required = False
        self.fields['course'].empty_label = "Sélectionner un cours existant"
    
    def clean(self):
        cleaned_data = super().clean()
        course = cleaned_data.get('course')
        new_course_name = cleaned_data.get('new_course_name')
        
        # Validation : au moins un des deux champs doit être rempli
        if not course and not new_course_name:
            raise forms.ValidationError("Vous devez soit sélectionner un cours existant, soit saisir un nouveau cours.")
        
        return cleaned_data