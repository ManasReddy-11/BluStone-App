from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView
from ats import views as v
from ats import intake, followup, checkin, copilot, team
from ats import operations as o
from ats.practice import practice
from ats.speech import voice
from django.views.generic import TemplateView
from ats import reports as rep
from ats.privacy import correct

urlpatterns = [
    path("healthz/", v.healthz),
    path("hr/team/", team.team),
    path("hr/team/<int:id>/", team.member),
    path("hr/password/", team.ChangePassword.as_view()),
    path("set-password/<uidb64>/<token>/", team.SetPassword.as_view()),
    path("hr/correct/<uuid:id>/", correct),
    path(
        "poster.js",
        TemplateView.as_view(template_name="poster.js", content_type="text/javascript"),
    ),
    path("hr/outcome/<uuid:id>/", rep.outcome),
    path("hr/reports/", rep.report),
    path("hr/health/", rep.health),
    path("voice/", voice),
    path(
        "voice.js",
        TemplateView.as_view(template_name="voice.js", content_type="text/javascript"),
    ),
    path("practice/", practice),
    path("hr/interviews/", o.calendar),
    path("hr/interviews/<uuid:id>/", o.change_slot),
    path("booking/", o.booking),
    path("hr/verify/<uuid:id>/", o.verify),
    path("hr/imports/", intake.imports),
    path("hr/integrations/", intake.integrations),
    path("hr/integrations/<str:source>/settings/", intake.configure),
    path("hr/integrations/<str:source>/history/", intake.history),
    path("hr/imports/<uuid:id>/errors/", intake.errors_csv),
    path("hr/imports/<uuid:id>/rollback/", intake.rollback),
    path("hr/person/<uuid:id>/match/<uuid:other>/", followup.review_match),
    path("hr/person/<uuid:id>/contact/", followup.contact),
    path("hr/person/<uuid:id>/invite/", followup.invite),
    path("invitation/", followup.redeem),
    path("checkin/", checkin.checkin),
    path(
        "intake.js",
        TemplateView.as_view(template_name="intake.js", content_type="text/javascript"),
    ),
    path("", v.entry),
    path("careers/", v.home),
    path("job/<uuid:id>/", v.apply),
    path("status/", v.status),
    path("portal/", v.portal),
    path(
        "login/",
        LoginView.as_view(template_name="login.html", form_class=team.SignIn),
    ),
    path("logout/", LogoutView.as_view()),
    path("hr/", v.dashboard),
    path("hr/copilot/", copilot.copilot),
    path("hr/person/<uuid:id>/", v.profile),
    path("hr/<str:section>/", v.manage),
    path("hr/<str:section>/<uuid:id>/", v.manage),
]
