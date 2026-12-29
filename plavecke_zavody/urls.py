"""
URL configuration for plavecke_zavody project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from zavody import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('zavody/', views.legacy_prototype_redirect, name='zavody_list'),
    path('zavody/<int:pk>/', views.legacy_prototype_redirect, name='zavod_detail'),
    path('plavci/', views.legacy_prototype_redirect, name='plavci_list'),
    path('plavci/<int:pk>/', views.legacy_prototype_redirect, name='plavec_detail'),
    path('kluby/', views.legacy_prototype_redirect, name='kluby_list'),
    path('kluby/<int:pk>/', views.legacy_prototype_redirect, name='klub_detail'),
    path('treneri/', views.legacy_prototype_redirect, name='treneri_list'),
    path('treneri/<int:pk>/', views.legacy_prototype_redirect, name='trener_detail'),
    path('treneri/add-sverenek/', views.legacy_prototype_redirect, name='add_sverenek'),
    path('treneri/zapsat-plavce/', views.legacy_prototype_redirect, name='zapsat_plavce_na_zavod'),
    path('treneri/pridat-plavce-do-klubu/', views.legacy_prototype_redirect, name='add_plavec_to_klub'),
    path('stavy/', views.legacy_prototype_redirect, name='stat_list'),
    path('stavy/<int:pk>/', views.legacy_prototype_redirect, name='stat_detail'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.registration_closed, name='register'),
    path('trener/plavci/novy/', views.create_swimmer, name='create_swimmer'),
    path('ucet/zmena-hesla/', views.change_password, name='change_password'),
    path('sprava/', views.admin_management, name='admin_management'),
    path('profile/', views.profile_view, name='profile'),
    path('trener/prehled/', views.coach_dashboard, name='coach_dashboard'),
    path('trener/clenstvi/<int:pk>/ukoncit/', views.end_swimmer_membership, name='end_swimmer_membership'),
    path('trener/zavody/', views.trainer_races, name='trainer_races'),
    path('trener/zavody/<int:pk>/upravit/', views.edit_race, name='edit_race'),
    path('trener/zavody/<int:pk>/', views.trainer_race_detail, name='trainer_race_detail'),
    path('trener/zavody/novy/', views.create_race, name='create_race'),
    path('trener/treninky/', views.trainer_trainings, name='trainer_trainings'),
    path('trener/treninky/<int:pk>/', views.trainer_training_detail, name='trainer_training_detail'),
    path('trener/treninky/novy/', views.create_training, name='create_training'),
    path('plavec/prehled/', views.swimmer_dashboard, name='swimmer_dashboard'),
    path('plavec/zavody/', views.swimmer_races, name='swimmer_races'),
    path('plavec/zavody/<int:pk>/', views.swimmer_race_detail, name='swimmer_race_detail'),
    path('plavec/treninky/', views.swimmer_trainings, name='swimmer_trainings'),
    path('plavec/treninky/<int:pk>/', views.swimmer_training_detail, name='swimmer_training_detail'),
    path('plavec/treninky/<int:pk>/odpoved/', views.respond_to_training, name='respond_to_training'),
]
