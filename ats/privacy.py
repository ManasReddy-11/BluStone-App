from .views import (
    admin,
    log,
    page,
    get_object_or_404,
    transaction,
    redirect,
    f,
    Application,
    Apply,
    timezone,
)


class Correction(f.ModelForm):
    evidence = f.CharField(max_length=180, label="Identity check and reason")

    class Meta:
        model = Application
        fields = "name email phone experience skills qualification locality commute languages notice expectations availability answer pool".split()

    clean_email = Apply.clean_email
    clean_phone = Apply.clean_phone

    def clean(self):
        d = super().clean()
        if not d.get("email") and not d.get("phone"):
            raise f.ValidationError("Provide a contact.")
        if d.get("pool") and not self.instance.pool:
            raise f.ValidationError("HR cannot opt candidates in.")
        return d


@admin
@transaction.atomic
def correct(r, id):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    form = Correction(r.POST if r.method == "POST" else None, instance=a)
    if form.is_valid():
        a = form.save(commit=False)
        a.review.setdefault("corrections", []).append(
            dict(
                actor=r.user.username,
                at=timezone.now().isoformat(),
                reason=form.cleaned_data["evidence"],
                fields=form.changed_data,
            )
        )
        if {"phone", "email"}.intersection(form.changed_data):
            from .followup import cancel
            from .models import token

            cancel(a)
            a.review.pop("checkin", None)
            if a.imported:
                a.reference = token()
        a.save()
        log(r, "Corrected application", a)
        return redirect(f"/hr/person/{id}/")
    return page(r, "outcome", a=a, form=form)
