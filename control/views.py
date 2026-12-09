import csv
from functools import wraps

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.template.defaulttags import register
from django.urls import reverse_lazy
from django.views.generic.detail import DetailView
from django.views.generic.edit import CreateView, DeleteView, UpdateView
from django.views.generic.list import ListView

from bakery.audit import AuditedDeleteMixin, AuditedSaveMixin, record

from .models import (
    BaseRecipe,
    Bs_Ingredients,
    Product,
    RawMaterial,
    Recipe_Ingredients,
    Supplier,
)

# -------------------------------------------------#
# Generic Functions
# -------------------------------------------------#


# Retun as a dictionary iten
@register.filter
def get_item(dictionary, key):
    return dictionary.get(key)


# -------------------------------------------------#
# Dashboard Views
# -------------------------------------------------#


# List all products
class Dashboard(LoginRequiredMixin, ListView):
    model = Recipe_Ingredients
    template_name = "dashboard.html"
    context_object_name = "product_list"

    def get_queryset(self, **kwargs):
        try:
            queryset = Recipe_Ingredients.objects.all()
        except Recipe_Ingredients.DoesNotExist:
            queryset = None
            return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = Recipe_Ingredients.objects.all()
        queryset2 = Product.objects.all()

        # Calculate Unit Cost
        price_list = []
        unit_cost = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                cost += (
                    float(ingredient.ingredient.price) * (float(ingredient.quantity))
                ) / float(ingredient.product.recipe_yield)
            unit_cost[product] = f"{float(cost):.2f}"

        # Calculate Net Price
        price_list = []
        net_value = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                cost = float(ingredient.product.price) * (
                    1 - (float(ingredient.product.vat))
                )
            net_value[product] = f"{float(cost):.2f}"

        # Calculate Margin percent
        price_list = []
        margin_percent = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                net_price = float(ingredient.product.price) * (
                    1 - (float(ingredient.product.vat))
                )
                cost += (
                    float(ingredient.ingredient.price) * (float(ingredient.quantity))
                ) / float(ingredient.product.recipe_yield)
            margin = net_price - cost
            margin_percent[product] = f"{(margin / net_price) * 100:.2f}"

        context = {
            "ingre_list": queryset,
            "product_list": queryset2,
            "unit_cost": unit_cost,
            "margin_percent": margin_percent,
            "net_value": net_value,
        }
        return context


# -------------------------------------------------#
# Raw Materials Views
# -------------------------------------------------#


# Render Raw Material Categories Page
@login_required
def rw_categories(request):
    return render(request, "rw_categories.html")


# List all Raw Materials in each categorie
class RawMaterialsList(LoginRequiredMixin, ListView):
    model = RawMaterial
    template_name = "raw_materials.html"
    context_object_name = "rw_list"

    def get_queryset(self, **kwargs):
        try:
            queryset = RawMaterial.objects.filter(
                categorie__icontains=self.kwargs["pk"]
            )
        except RawMaterial.DoesNotExist:
            queryset = None
            return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = RawMaterial.objects.filter(categorie__icontains=self.kwargs["pk"])
        queryset2 = self.kwargs["pk"]
        context = {"categorie": queryset2, "rw_list": queryset}
        return context


# Create a new Raw Material
class Raw_material_Create(LoginRequiredMixin, CreateView):
    model = RawMaterial
    fields = "__all__"
    template_name = "new_raw_material.html"
    success_url = reverse_lazy("control:rw_categories")


# Update a Raw Material
class Raw_material_Update(LoginRequiredMixin, UpdateView):
    model = RawMaterial
    fields = "__all__"
    template_name = "raw_material.html"
    success_url = reverse_lazy("control:rw_categories")


# Delete a Raw Material
class Raw_material_Delete(LoginRequiredMixin, AuditedDeleteMixin, DeleteView):
    model = RawMaterial
    template_name = "delete_raw_material.html"
    success_url = reverse_lazy("control:rw_categories")


# -------------------------------------------------#
# Suppliers Views
# -------------------------------------------------#


# List all Suppliers
class SuppliersList(LoginRequiredMixin, ListView):
    model = Supplier
    template_name = "suppliers.html"


# Create a new Supplier
class Supplier_Create(LoginRequiredMixin, CreateView):
    model = Supplier
    fields = "__all__"
    template_name = "new_supplier.html"
    success_url = reverse_lazy("control:suppliers")


# Update a Supplier
class Supplier_Update(LoginRequiredMixin, UpdateView):
    model = Supplier
    fields = "__all__"
    template_name = "supplier.html"
    success_url = reverse_lazy("control:suppliers")


# Delete a Supplier
class Supplier_Delete(LoginRequiredMixin, AuditedDeleteMixin, DeleteView):
    model = Supplier
    template_name = "delete_supplier.html"
    success_url = reverse_lazy("control:suppliers")


# -------------------------------------------------#
# Base Recipes Views
# -------------------------------------------------#.


# List all Base Recipes (Inicial Page)
class Base_recipesList(LoginRequiredMixin, ListView):
    model = BaseRecipe
    template_name = "base_recipes.html"
    context_object_name = "base_recipes"


# Show Base Recipe Details Page
class Base_recipe(LoginRequiredMixin, ListView):
    model = Bs_Ingredients
    template_name = "base_recipe.html"
    context_object_name = "base_recipe"

    def get_queryset(self, **kwargs):
        try:
            queryset = Bs_Ingredients.objects.filter(id__icontains=self.kwargs["pk"])
        except BaseRecipe.DoesNotExist:
            queryset = None
            return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = Bs_Ingredients.objects.filter(
            base_recipe__id__icontains=self.kwargs["pk"]
        )
        queryset2 = BaseRecipe.objects.get(id__icontains=self.kwargs["pk"])

        # Calculate Recipe Cost
        price_list = []
        recipe_cost = {}
        for iten in Bs_Ingredients.objects.all():
            description = iten.base_recipe.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Bs_Ingredients.objects.filter(
                base_recipe__name__icontains=product
            ):
                cost += float(ingredient.ingredient.price) * (
                    float(ingredient.quantity)
                )
            recipe_cost[product] = f"{float(cost):.2f}"

        # Calculate Unit Cost
        price_list = []
        unit_cost = {}
        for iten in Bs_Ingredients.objects.all():
            description = iten.base_recipe.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Bs_Ingredients.objects.filter(
                base_recipe__name__icontains=product
            ):
                cost += (
                    float(ingredient.ingredient.price) * (float(ingredient.quantity))
                ) / float(ingredient.base_recipe.recipe_yield)
            unit_cost[product] = f"{float(cost):.2f}"

        context = {
            "ingre_list": queryset,
            "br_list": queryset2,
            "recipe_cost": recipe_cost,
            "unit_cost": unit_cost,
        }
        return context


# Create a new Base Recipe
class Base_recipes_Create(LoginRequiredMixin, CreateView):
    model = BaseRecipe
    fields = "__all__"
    template_name = "new_base_recipe.html"
    context_object_name = "base_recipe"
    success_url = reverse_lazy("control:base_recipes")


# Update a Base Recipe
class Base_recipes_Update(LoginRequiredMixin, UpdateView):
    model = BaseRecipe
    fields = "__all__"
    template_name = "edit_base_recipe.html"


# Delete a Base Recipe
class Base_recipes_Delete(LoginRequiredMixin, AuditedDeleteMixin, DeleteView):
    model = BaseRecipe
    template_name = "delete_base_recipe.html"
    success_url = reverse_lazy("control:base_recipes")


# Add ingredient to the Base Recipe
class Br_Ingre_Create(LoginRequiredMixin, CreateView):
    model = Bs_Ingredients
    fields = ["ingredient", "quantity", "unit"]
    template_name = "new_ingredient.html"

    def form_valid(self, form):
        form.instance.base_recipe_id = self.kwargs["pk"]
        return super().form_valid(form)


# Update ingredient in Base Recipe
class Br_Ingre_Update(LoginRequiredMixin, UpdateView):
    model = Bs_Ingredients
    fields = ["ingredient", "quantity", "unit"]
    template_name = "ingredient.html"


# Delete ingredient in Base Recipe
class Br_Ingre_Delete(LoginRequiredMixin, AuditedDeleteMixin, DeleteView):
    model = Bs_Ingredients
    template_name = "delete_ingredient.html"


# -------------------------------------------------#
# Products Views
# -------------------------------------------------#


# List products categorie
@login_required
def products_categories(request):
    return render(request, "products_categories.html")


# Create a new product
class Pro_Ingre_Create(LoginRequiredMixin, CreateView):
    model = Recipe_Ingredients
    fields = ["ingredient", "quantity", "unit"]
    template_name = "new_ingredient.html"

    def form_valid(self, form):
        form.instance.product_id = self.kwargs["pk"]
        return super().form_valid(form)


# Update a Product
class Pro_Ingre_Update(LoginRequiredMixin, UpdateView):
    model = Recipe_Ingredients
    fields = ["ingredient", "quantity", "unit"]
    template_name = "ingredient.html"


# Delete a Product
class Pro_Ingre_Delete(LoginRequiredMixin, AuditedDeleteMixin, DeleteView):
    model = Recipe_Ingredients
    template_name = "delete_ingredient.html"
    success_url = reverse_lazy("control:products_categories")


# List all Products in each categorie
class Product_List(LoginRequiredMixin, ListView):
    model = Recipe_Ingredients
    template_name = "products.html"
    context_object_name = "product_list"

    def get_queryset(self, **kwargs):
        try:
            queryset = Recipe_Ingredients.objects.filter(
                product__categorie__icontains=self.kwargs["pk"]
            )
        except Recipe_Ingredients.DoesNotExist:
            queryset = None
            return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = Recipe_Ingredients.objects.filter(
            product__categorie__icontains=self.kwargs["pk"]
        )
        queryset2 = self.kwargs["pk"]
        queryset3 = Product.objects.filter(categorie__icontains=self.kwargs["pk"])

        # Calculate Recipe Cost
        price_list = []
        recipe_cost = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                cost += float(ingredient.ingredient.price) * (
                    float(ingredient.quantity)
                )
            recipe_cost[product] = f"{float(cost):.2f}"

        # Calculate Unit Cost
        price_list = []
        unit_cost = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                cost += (
                    float(ingredient.ingredient.price) * (float(ingredient.quantity))
                ) / float(ingredient.product.recipe_yield)
            unit_cost[product] = f"{float(cost):.2f}"

        # Calculate Net Price
        price_list = []
        net_value = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                cost = float(ingredient.product.price) * (
                    1 - (float(ingredient.product.vat))
                )
            net_value[product] = f"{float(cost):.2f}"

        # Calculate Margin value
        price_list = []
        margin_value = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                net_price = float(ingredient.product.price) * (
                    1 - (float(ingredient.product.vat))
                )
                cost += (
                    float(ingredient.ingredient.price) * (float(ingredient.quantity))
                ) / float(ingredient.product.recipe_yield)
            margin_value[product] = f"{net_price - cost:.2f}"

        # Calculate Margin percent
        price_list = []
        margin_percent = {}
        for iten in Recipe_Ingredients.objects.all():
            description = iten.product.name
            if description not in price_list:
                price_list.append(description)

        for product in price_list:
            cost = 0
            for ingredient in Recipe_Ingredients.objects.filter(
                product__name__icontains=product
            ):
                net_price = float(ingredient.product.price) * (
                    1 - (float(ingredient.product.vat))
                )
                cost += (
                    float(ingredient.ingredient.price) * (float(ingredient.quantity))
                ) / float(ingredient.product.recipe_yield)
            margin = net_price - cost
            margin_percent[product] = f"{(margin / net_price) * 100:.2f}"

        # VAT is stored as a fraction; the page shows it as a percentage
        vat_percent = {product.pk: product.vat * 100 for product in queryset3}

        context = {
            "categorie": queryset2,
            "ingre_list": queryset,
            "product_list": queryset3,
            "recipe_cost": recipe_cost,
            "unit_cost": unit_cost,
            "margin_value": margin_value,
            "margin_percent": margin_percent,
            "net_value": net_value,
            "vat_percent": vat_percent,
        }
        return context


# Add new ingredient to the product
class Product_Create(LoginRequiredMixin, CreateView):
    model = Product
    fields = "__all__"
    template_name = "new_product.html"
    success_url = reverse_lazy("control:products_categories")


# Update a ingredient in product
class Product_Update(LoginRequiredMixin, UpdateView):
    model = Product
    fields = "__all__"
    template_name = "product.html"
    success_url = reverse_lazy("control:products_categories")


# Delete a ingredient in Product
class Product_Delete(LoginRequiredMixin, AuditedDeleteMixin, DeleteView):
    model = Product
    template_name = "delete_product.html"
    success_url = reverse_lazy("control:products_categories")


# -------------------------------------------------#
# Settings Views
# -------------------------------------------------#


# Render Settings Page
@login_required
def settings(request):
    return render(request, "settings.html")


# Render Export to CSV Page
@login_required
def export_to_csv(request):
    return render(request, "export_to_csv.html")


# A spreadsheet runs a text cell that starts with one of these (ADR-053)
FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


# Numbers and empty cells are not text, so they stay as they are
def neutralize_formula(cell):
    if isinstance(cell, str) and cell.startswith(FORMULA_TRIGGERS):
        return f"'{cell}"
    return cell


# Export Supplier DB to CSV
@login_required
def export_suppliers(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="suppliers.csv"'

    writer = csv.writer(response)
    writer.writerow(["name", "accNumber", "contact", "phone", "email", "comment"])

    suppliers = Supplier.objects.all().values_list(
        "name", "accNumber", "contact", "phone", "email", "comment"
    )
    for supplier in suppliers:
        writer.writerow(map(neutralize_formula, supplier))
    return response


# Export Raw Material DB to CSV
@login_required
def export_raw_materials(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="raw_materials.csv"'

    writer = csv.writer(response)
    writer.writerow(
        ["description", "code", "supplier", "categorie", "price", "quantity", "unit"]
    )

    raw_materials = RawMaterial.objects.all().values_list(
        "description", "code", "supplier", "categorie", "price", "quantity", "unit"
    )
    for raw_material in raw_materials:
        writer.writerow(map(neutralize_formula, raw_material))
    return response


# Export Base Recipes DB to CSV
@login_required
def export_base_recipes(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="base_recipes.csv"'

    writer = csv.writer(response)
    writer.writerow(["name", "recipe_yield", "yield_unit"])

    base_recipes = BaseRecipe.objects.all().values_list(
        "name", "recipe_yield", "yield_unit"
    )
    for base_recipe in base_recipes:
        writer.writerow(map(neutralize_formula, base_recipe))
    return response


# Export Products DB to CSV
@login_required
def export_products(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="products.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            "name",
            "categorie",
            "recipe_yield",
            "yield_unit",
            "price",
            "vat",
        ]
    )

    products = Product.objects.all().values_list(
        "name", "categorie", "recipe_yield", "yield_unit", "price", "vat"
    )
    for product in products:
        writer.writerow(map(neutralize_formula, product))
    return response


# Until M2, only a superuser manages users (ADR-058). M2 removes these two guards
# rather than layering its role check on top of them.


class SuperuserRequiredMixin(UserPassesTestMixin):
    """Refuse a signed-in user who is not a superuser with 403 (ADR-058)."""

    def test_func(self):
        return self.request.user.is_superuser


def superuser_required(view):
    """
    Refuse a signed-in user who is not a superuser with 403 (ADR-058).

    Stack it under `login_required`, which sends a signed-out visitor to sign in:
    stock `user_passes_test` would do that to a signed-in one too, never a 403.
    """

    @wraps(view)
    def guarded(request, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return guarded


# List all web app users
@login_required
@superuser_required
def userslist(request):
    template_name = "users.html"
    context = {}
    User = get_user_model()
    users = list(User.objects.all())
    context["users"] = users
    return render(request, template_name, context)


class HashedPasswordMixin:
    """
    Hash a password the form changed (ADR-053).

    An untouched form posts the stored hash back, so `password` is not in
    `changed_data` and that hash is left alone.
    """

    def form_valid(self, form):
        if "password" in form.changed_data:
            form.instance.set_password(form.cleaned_data["password"])
        return super().form_valid(form)


# Create a new user
class User_Create(
    LoginRequiredMixin,
    SuperuserRequiredMixin,
    HashedPasswordMixin,
    AuditedSaveMixin,
    CreateView,
):
    model = get_user_model()
    fields = "__all__"
    template_name = "new_user.html"
    success_url = reverse_lazy("control:users")


# Update a User
class User_Update(
    LoginRequiredMixin,
    SuperuserRequiredMixin,
    HashedPasswordMixin,
    AuditedSaveMixin,
    UpdateView,
):
    model = get_user_model()
    fields = "__all__"
    template_name = "user.html"
    success_url = reverse_lazy("control:users")


# "Delete" a User: until 11.9 the account is deactivated, never deleted, so the
# ids in the audit trail keep naming someone (ADR-054). Not a DeleteView, which
# would still delete on an HTTP DELETE: this view has no method that deletes.
class User_Delete(LoginRequiredMixin, SuperuserRequiredMixin, DetailView):
    model = get_user_model()
    template_name = "delete_user.html"
    success_url = reverse_lazy("control:users")

    def post(self, request, *args, **kwargs):
        user = self.get_object()
        if user.is_active:
            user.is_active = False
            user.save(update_fields=["is_active"])
            # The event User_Update logs for the same change (ADR-052).
            record("update", request.user, user, user.pk, changed=["is_active"])
        return HttpResponseRedirect(self.success_url)
