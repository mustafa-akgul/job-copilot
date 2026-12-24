from applications.views import ApplicationDetail, ApplicationList
from django.urls import path

urlpatterns = [
    path("api/v1/applications", ApplicationList.as_view()),
    path("api/v1/applications/<str:app_id>", ApplicationDetail.as_view()),
]
