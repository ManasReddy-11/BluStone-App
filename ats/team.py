"""Staff accounts for one company. People choose their own password from a one-time link."""

from django import forms as f
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UsernameField
from django.contrib.auth.models import Permission, User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import PasswordChangeView, PasswordResetConfirmView
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.views.decorators.http import require_POST
from .models import Audit
from .views import (
    HttpResponse,
    admin,
    get_object_or_404,
    log,
    messages,
    page,
    redirect,
    transaction,
)

ROLES = [
    ("hr", "HR · candidates, interviews, jobs and reports"),
    ("import", "HR with file imports"),
    ("admin", "Administrator · also settings, team, export and erasure"),
]


def imports_permission():
    return Permission.objects.get(
        content_type__app_label="ats", codename="add_importbatch"
    )


def role_of(user):
    if user.is_superuser:
        return "admin"
    allowed = user.user_permissions.filter(pk=imports_permission().pk).exists()
    return "import" if allowed else "hr"


def set_role(user, role):
    user.is_staff = True
    user.is_superuser = role == "admin"
    user.save()
    if role == "import":
        user.user_permissions.add(imports_permission())
    else:
        user.user_permissions.remove(imports_permission())


def new_member(name, email, role):
    user = User(username=email, email=email, first_name=name)
    user.set_unusable_password()
    set_role(user, role)
    return user


def password_link(user, base=settings.PUBLIC_URL):
    """Valid for three days, until it is used or the person signs in."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return f"{base}/set-password/{uid}/{default_token_generator.make_token(user)}/"


class SignIn(AuthenticationForm):
    username = UsernameField(
        label="Work email", widget=f.TextInput(attrs={"autofocus": True})
    )

    def clean_username(self):
        name = self.cleaned_data["username"].strip()
        return name.lower() if "@" in name else name


class Member(f.Form):
    name = f.CharField(max_length=150)
    email = f.EmailField(max_length=150, label="Work email · used to sign in")
    role = f.ChoiceField(choices=ROLES)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(username__iexact=email).exists():
            raise f.ValidationError("This person already has an account.")
        return email


def show(r, form, person=None):
    people = User.objects.filter(is_staff=True).order_by("-is_active", "username")
    return page(
        r,
        "team",
        form=form,
        people=[(p, role_of(p)) for p in people],
        roles=ROLES,
        person=person,
        link=person and password_link(person, r.build_absolute_uri("/").rstrip("/")),
    )


@admin
@transaction.atomic
def team(r):
    form = Member(r.POST if r.method == "POST" else None)
    if form.is_valid():
        person = new_member(**form.cleaned_data)
        log(r, "Added team member", person)
        return show(r, Member(), person)
    return show(r, form)


@admin
@require_POST
@transaction.atomic
def member(r, id):
    person = get_object_or_404(User.objects.select_for_update(), pk=id, is_staff=True)
    action = r.POST.get("action")
    # At least one administrator always remains, because nobody can demote themselves.
    if person == r.user:
        messages.error(r, "Ask another administrator to change your own account.")
    elif action == "link" and person.is_active:
        log(r, "Issued password link", person)
        return show(r, Member(), person)
    elif action == "role" and r.POST.get("role") in dict(ROLES):
        set_role(person, r.POST["role"])
        log(r, "Changed role to " + r.POST["role"], person)
        messages.success(r, "Role changed.")
    elif action in ("disable", "enable"):
        person.is_active = action == "enable"
        person.save()
        log(r, action.title() + "d account", person)
        messages.success(r, "Account " + action + "d.")
    else:
        return HttpResponse(status=400)
    return redirect("/hr/team/")


class SetPassword(PasswordResetConfirmView):
    template_name = "password.html"
    success_url = "/login/"

    def form_valid(self, form):
        Audit.objects.create(
            actor=self.user.get_username(), action="Set password from link"
        )
        messages.success(self.request, "Password saved. Sign in with your work email.")
        return super().form_valid(form)


class ChangePassword(PasswordChangeView):
    template_name = "password.html"
    success_url = "/hr/"

    def dispatch(self, r, *args, **kw):
        if settings.DEMO:
            return HttpResponse("The shared demo password cannot change.", status=403)
        return super().dispatch(r, *args, **kw)

    def form_valid(self, form):
        log(self.request, "Changed own password", self.request.user)
        messages.success(self.request, "Password changed.")
        return super().form_valid(form)
