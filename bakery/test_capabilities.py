"""
The ADR-027 capabilities the backlog builds on, proven on the upgraded stack (19.15).

Each test drives one capability in the shape its adopting task plans to use it, so
a version hop (19.18) that removes or changes one fails here first, not halfway
through the epic that needs it. None of them turns a capability on in the app:
the adopting tasks own that.

Two of ADR-027's capabilities are not tested here, because this stack cannot run
them yet. Each needs one thing more, added by the task that enables it:

  * the connection pool (7.19) needs the `psycopg[pool]` extra, without which
    Django raises ImproperlyConfigured;
  * `pg_stat_statements` (7.20) needs `shared_preload_libraries` on the server,
    a restart rather than a migration: CREATE EXTENSION succeeds without it, and
    the first query against the view fails.
"""

from html.parser import HTMLParser

import pytest
from django import forms
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import IntegrityError, connection, models, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.http import HttpResponse
from django.template import RequestContext, Template
from django.test.utils import isolate_apps
from django.urls import path

# LoginRequiredMiddleware (2.17) ------------------------------------------------


def guarded(request):
    return HttpResponse("guarded")


@login_not_required
def cover(request):
    return HttpResponse("cover")


# The URLconf the middleware tests install as ROOT_URLCONF.
urlpatterns = [path("guarded/", guarded), path("cover/", cover)]


@pytest.fixture
def login_required_everywhere(settings):
    # After AuthenticationMiddleware, which it reads request.user from.
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE,
        "django.contrib.auth.middleware.LoginRequiredMiddleware",
    ]
    settings.ROOT_URLCONF = __name__
    return settings


def test_login_required_middleware_sends_an_anonymous_visitor_to_login(
    client, login_required_everywhere
):
    response = client.get("/guarded/")

    assert response.status_code == 302
    assert response.url == f"{login_required_everywhere.LOGIN_URL}?next=/guarded/"


def test_login_not_required_exempts_a_view(client, login_required_everywhere):
    response = client.get("/cover/")

    assert response.status_code == 200
    assert response.content == b"cover"


@pytest.mark.django_db
def test_login_required_middleware_lets_a_signed_in_user_through(
    client, django_user_model, login_required_everywhere
):
    client.force_login(django_user_model.objects.create_user("baker"))

    assert client.get("/guarded/").content == b"guarded"


# Functional constraints and their validation (3.64, 3.65) ---------------------

DUPLICATE = "A supplier with this name already exists in this bakery."
BLANK = "A supplier needs a name."


@pytest.fixture
def supplier_model(db):
    # Defined in a registry of its own and created inside the test's transaction,
    # so no migration exists for it and its table rolls back with the test.
    with isolate_apps("core"):

        class ProbeSupplier(models.Model):
            name = models.CharField(max_length=100)
            bakery = models.IntegerField()
            archived = models.BooleanField(default=False)

            class Meta:
                app_label = "core"
                constraints = [
                    # 3.64's shape: unique per bakery ignoring case, archived rows aside.
                    models.UniqueConstraint(
                        Lower("name"),
                        "bakery",
                        condition=Q(archived=False),
                        name="probe_supplier_name_ci_unique",
                        violation_error_message=DUPLICATE,
                    ),
                    # `condition=`, not `check=`: 5.1 renamed it, and 6.0 drops the
                    # old name, so Epic 3's CHECKs are written to survive 19.18.
                    models.CheckConstraint(
                        condition=~Q(name=""),
                        name="probe_supplier_name_not_blank",
                        violation_error_message=BLANK,
                    ),
                ]

        with connection.schema_editor() as editor:
            editor.create_model(ProbeSupplier)
        yield ProbeSupplier


def test_functional_unique_constraint_ignores_case_within_a_bakery(supplier_model):
    supplier_model.objects.create(name="Odlums", bakery=1)

    with pytest.raises(IntegrityError), transaction.atomic():
        supplier_model.objects.create(name="odlums", bakery=1)

    # Another bakery, or an archived row, may reuse the name.
    supplier_model.objects.create(name="odlums", bakery=2)
    supplier_model.objects.create(name="odlums", bakery=1, archived=True)


def test_full_clean_reports_a_functional_unique_violation_as_a_form_error(
    supplier_model,
):
    supplier_model.objects.create(name="Odlums", bakery=1)

    with pytest.raises(ValidationError) as caught:
        supplier_model(name="ODLUMS", bakery=1).full_clean()

    assert caught.value.message_dict == {NON_FIELD_ERRORS: [DUPLICATE]}


def test_validate_constraints_honours_the_condition(supplier_model):
    supplier_model.objects.create(name="Odlums", bakery=1)

    supplier_model(name="ODLUMS", bakery=1, archived=True).validate_constraints()


def test_validate_constraints_reports_a_check_violation(supplier_model):
    with pytest.raises(ValidationError) as caught:
        supplier_model(name="", bakery=1).validate_constraints()

    assert caught.value.message_dict == {NON_FIELD_ERRORS: [BLANK]}


# as_field_group (5.22) --------------------------------------------------------


class StartTags(HTMLParser):
    """Every start tag in a fragment, as (tag, attributes)."""

    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class IngredientForm(forms.Form):
    name = forms.CharField(help_text="As printed on the invoice.")
    unit = forms.ChoiceField(
        choices=[("kg", "kg"), ("l", "l")], widget=forms.RadioSelect
    )


def test_as_field_group_ties_label_help_text_and_errors_to_the_input():
    form = IngredientForm(data={})
    assert not form.is_valid()

    tags = StartTags(form["name"].as_field_group()).tags
    by_id = {attrs["id"]: (tag, attrs) for tag, attrs in tags if "id" in attrs}
    (field,) = [attrs for tag, attrs in tags if tag == "input"]

    assert any(
        tag == "label" and attrs.get("for") == field["id"] for tag, attrs in tags
    )
    assert field["aria-invalid"] == "true"
    described = [by_id[i] for i in field["aria-describedby"].split()]
    assert {attrs.get("class") for _, attrs in described} == {"helptext", "errorlist"}


def test_as_field_group_wraps_a_choice_of_inputs_in_a_fieldset():
    tags = [tag for tag, _ in StartTags(IngredientForm()["unit"].as_field_group()).tags]

    assert tags[:2] == ["fieldset", "legend"]


# {% querystring %} (5.23) -----------------------------------------------------


def test_querystring_keeps_the_search_when_paging(rf):
    request = rf.get("/control/suppliers/?q=flour&page=1")

    def render(source):
        return Template(source).render(RequestContext(request))

    assert render("{% querystring page=2 %}") == "?q=flour&amp;page=2"
    assert render("{% querystring page=None %}") == "?q=flour"
