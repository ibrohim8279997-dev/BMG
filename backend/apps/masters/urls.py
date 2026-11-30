from django.urls import path

from . import views as v

urlpatterns = [
    path('masters', v.Masters.as_view()),
    path('masters/<int:pk>/phone', v.MasterPhone.as_view()),
]
