from django.urls import path
from . import views

app_name = "ams"

urlpatterns = [
    path("", views.home, name="home"),
    path("reports/", views.reports_overview, name="reports_overview"),
    path("reports/officer/<int:officer_pk>/", views.reports_officer, name="reports_officer"),
    path("reports/kasssanga/", views.kasssanga_report, name="kasssanga_report"),
    path("<slug:model_slug>/", views.object_list, name="object_list"),
    path("<slug:model_slug>/add/", views.object_form, name="object_add"),
    path("<slug:model_slug>/<int:pk>/edit/", views.object_form, name="object_edit"),
    path("<slug:model_slug>/<int:pk>/delete/", views.object_delete, name="object_delete"),


  
]
