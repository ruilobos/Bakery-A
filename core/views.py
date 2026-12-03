from django.contrib.auth.decorators import login_not_required
from django.shortcuts import render


# Render the Home Page, the one page of the app's own a signed-out visitor sees
# (2.17, ADR-027).
@login_not_required
def cover(request):
    return render(request, "cover.html")
