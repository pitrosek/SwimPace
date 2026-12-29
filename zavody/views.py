import csv
import io
import secrets
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import ListView, DetailView
from django.db import IntegrityError, transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Prefetch
from django.http import Http404, HttpResponse
from django.views.decorators.http import require_POST
from django.utils import timezone

from .forms import (
    DochazkaTreninkuFormSet,
    ImportPlavcuCsvForm,
    UdajePrihlaskyForm,
    DisciplinyZavoduFormSet,
    VysledekZavoduFormSet,
    PriraditTreneraForm,
    VytvoritKlubForm,
    VytvoritPlavceForm,
    VytvoritTreneraForm,
    VytvoritTreninkForm,
    VytvoritZavodForm,
    SkutecnyPrubehTreninkuForm,
)
from .models import (
    CastZavodu,
    Dochazka,
    ClenstviKlubu,
    Disciplina,
    DisciplinyZavodu,
    Klub,
    OdpovedNaTrenink,
    OdpovedUcastiTreninku,
    Plavec,
    ProfilUctu,
    Registrace,
    StavRegistrace,
    StavVysledku,
    StavClenstvi,
    StavDochazky,
    Stat,
    Trener,
    TreneriKlubu,
    Trenink,
    TypCastiZavodu,
    Vysledek,
    Vysledek,
    Zavod,
)

superuser_required = user_passes_test(
    lambda user: user.is_superuser,
    login_url="login",
)


# Domovská stránka
def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if request.user.is_superuser:
        return redirect("admin_management")
    if Trener.objects.filter(uzivatel=request.user).exists():
        return redirect("coach_dashboard")
    if Plavec.objects.filter(uzivatel=request.user).exists():
        return redirect("swimmer_dashboard")
    return redirect("profile")


def legacy_prototype_redirect(request, **kwargs):
    return home(request)


# Seznam všech závodů
@superuser_required
def zavody_list(request):
    from datetime import datetime
    today = datetime.now().date()
    
    # Všechny závody seřazené podle data
    zavody_all = Zavod.objects.all().order_by('-datum')
    
    # Vyhledávání
    query = request.GET.get('q')
    if query:
        zavody_all = zavody_all.filter(Q(nazev__icontains=query) | Q(misto__icontains=query))
    
    # Rozdělení na nadcházející a proběhlé
    nadchazejici = zavody_all.filter(datum__gte=today)
    probehlé = zavody_all.filter(datum__lt=today)
    
    context = {
        'nadchazejici': nadchazejici,
        'probehlé': probehlé,
        'query': query
    }
    return render(request, 'zavody/zavody_list.html', context)

# Detail závodu
@superuser_required
def zavod_detail(request, pk):
    from datetime import datetime
    zavod = get_object_or_404(Zavod, zavod_id=pk)
    discipliny_zavodu = DisciplinyZavodu.objects.filter(zavod=zavod).select_related('disciplina')
    vysledky = Vysledek.objects.filter(zavod=zavod).select_related('plavec', 'disciplina')
    
    # Seskupení výsledků podle disciplíny
    vysledky_dict = {}
    for vysledek in vysledky:
        if vysledek.disciplina.nazev not in vysledky_dict:
            vysledky_dict[vysledek.disciplina.nazev] = []
        vysledky_dict[vysledek.disciplina.nazev].append(vysledek)
    
    # Seřazení podle umístění
    for key in vysledky_dict:
        vysledky_dict[key] = sorted(vysledky_dict[key], key=lambda x: x.umisteni)
    
    # Přihlášení plavci (unikátní plavci s výsledky)
    prihlasen_plavci = Plavec.objects.filter(vysledek__zavod=zavod).distinct()
    
    # Zkontroluj zda je závod již proběhnutý
    is_past_event = zavod.datum < datetime.now().date() if zavod.datum else False
    
    context = {
        'zavod': zavod,
        'discipliny_zavodu': discipliny_zavodu,
        'vysledky_dict': vysledky_dict,
        'total_vysledky': vysledky.count(),
        'prihlasen_plavci': prihlasen_plavci,
        'is_past_event': is_past_event,
    }
    return render(request, 'zavody/zavod_detail.html', context)

# Seznam všech plavců
@superuser_required
def plavci_list(request):
    plavci = Plavec.objects.all().select_related('klub', 'stat')
    
    # Filtrování
    query = request.GET.get('q')
    klub_filter = request.GET.get('klub')
    pohlavi_filter = request.GET.get('pohlavi')
    
    if query:
        plavci = plavci.filter(Q(jmeno__icontains=query) | Q(prijmeni__icontains=query))
    if klub_filter:
        plavci = plavci.filter(klub_id=klub_filter)
    if pohlavi_filter:
        plavci = plavci.filter(pohlavi=pohlavi_filter)
    
    kluby = Klub.objects.all()
    
    context = {
        'plavci': plavci,
        'kluby': kluby,
        'query': query,
        'klub_filter': klub_filter,
        'pohlavi_filter': pohlavi_filter,
    }
    return render(request, 'zavody/plavci_list.html', context)

# Detail plavce
@superuser_required
def plavec_detail(request, pk):
    plavec = get_object_or_404(Plavec, plavec_id=pk)
    vysledky = Vysledek.objects.filter(plavec=plavec).select_related('zavod', 'disciplina')
    treneri = plavec.treneri.all()
    
    context = {
        'plavec': plavec,
        'vysledky': vysledky,
        'treneri': treneri,
    }
    return render(request, 'zavody/plavec_detail.html', context)

# Seznam klubů
@superuser_required
def kluby_list(request):
    kluby = Klub.objects.all().select_related('mesto', 'mesto__stat').annotate()
    
    query = request.GET.get('q')
    if query:
        kluby = kluby.filter(Q(nazev__icontains=query) | Q(mesto__nazev__icontains=query))
    
    context = {'kluby': kluby, 'query': query}
    return render(request, 'zavody/kluby_list.html', context)

# Detail klubu
@superuser_required
def klub_detail(request, pk):
    klub = get_object_or_404(Klub, klub_id=pk)
    plavci = Plavec.objects.filter(klub=klub)
    treneri = klub.trener_set.all()
    
    context = {
        'klub': klub,
        'plavci': plavci,
        'treneri': treneri,
    }
    return render(request, 'zavody/klub_detail.html', context)

# Seznam zemí
@superuser_required
def stat_list(request):
    stavy = Stat.objects.all()
    context = {'stavy': stavy}
    return render(request, 'zavody/stat_list.html', context)

# Detail země
@superuser_required
def stat_detail(request, pk):
    stat = get_object_or_404(Stat, stat_id=pk)
    mesta = stat.mesto_set.all()
    plavci = Plavec.objects.filter(stat=stat)
    
    context = {
        'stat': stat,
        'mesta': mesta,
        'plavci': plavci,
    }
    return render(request, 'zavody/stat_detail.html', context)

# Přihlášení
def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            messages.success(request, f'Vítejte, {user.first_name or user.username}!')
            if user.is_superuser:
                return redirect("admin_management")
            return redirect("home")
        else:
            messages.error(request, 'Nesprávné uživatelské jméno nebo heslo.')
    
    return render(request, 'zavody/login.html')

# Odhlášení
def logout_view(request):
    logout(request)
    messages.success(request, 'Byli jste odhlášeni.')
    return redirect('home')

# Registrace
def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password2 = request.POST.get('password2')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        role = request.POST.get('role')
        klub_id = request.POST.get('klub') if role == 'trener' else None
        
        if not role:
            messages.error(request, 'Vyberte prosím roli (plavec nebo trenér).')
            return redirect('register')
        
        if role == 'trener' and not klub_id:
            messages.error(request, 'Trenéři musí vybrat klub.')
            return redirect('register')
        
        if password != password2:
            messages.error(request, 'Hesla se neshodují.')
            return redirect('register')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Toto uživatelské jméno již existuje.')
            return redirect('register')
        
        if User.objects.filter(email=email).exists():
            messages.error(request, 'Tento email již existuje.')
            return redirect('register')
        
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        
        # Vytvořit UserProfile s rolí
        from .models import UserProfile
        UserProfile.objects.create(user=user, role=role)
        
        # Pokud je trenér, vytvoř Trener záznam s klubem
        if role == 'trener' and klub_id:
            from .models import Trener, Klub, Stat
            try:
                klub = Klub.objects.get(klub_id=klub_id)
                # Zjisti stát z klubu
                stat = klub.mesto.stat if klub.mesto else None
                Trener.objects.get_or_create(
                    jmeno=first_name,
                    prijmeni=last_name,
                    defaults={'klub': klub, 'stat': stat}
                )
            except Klub.DoesNotExist:
                pass
        
        messages.success(request, 'Registrace byla úspěšná! Nyní se prosím přihlaste.')
        return redirect('login')
    
    from .models import Klub
    kluby = Klub.objects.all().order_by('nazev')
    
    return render(request, 'zavody/register.html', {'kluby': kluby})

# Profil přihlášeného uživatele
@login_required(login_url='login')
def profile_view(request):
    today = timezone.localdate()
    now = timezone.now()
    swimmer = Plavec.objects.filter(uzivatel=request.user).first()
    swimmer_attendance = None
    if swimmer is not None:
        completed_responses = OdpovedUcastiTreninku.objects.filter(
            plavec=swimmer,
            trenink__konec__lt=now,
        )
        swimmer_attendance = {
            "prijdu_count": completed_responses.filter(
                odpoved=OdpovedNaTrenink.PRIJDU
            ).count(),
            "neprijdu_count": completed_responses.filter(
                odpoved=OdpovedNaTrenink.NEPRIJDU
            ).count(),
            "attended_trainings": (
                Dochazka.objects.filter(
                    plavec=swimmer,
                    trenink__konec__lt=now,
                    stav=StavDochazky.PRITOMEN,
                )
                .select_related("trenink__klub")
                .order_by("-trenink__zacatek")
            ),
            "missed_trainings": (
                Dochazka.objects.filter(
                    plavec=swimmer,
                    trenink__konec__lt=now,
                    stav__in=(
                        StavDochazky.NEPRITOMEN,
                        StavDochazky.OMLUVEN,
                    ),
                )
                .select_related("trenink__klub")
                .order_by("-trenink__zacatek")
            ),
        }
    current_swimmer_clubs = ClenstviKlubu.objects.filter(
        plavec__uzivatel=request.user,
        stav=StavClenstvi.AKTIVNI,
        zacatek_clenstvi__lte=today,
    ).filter(
        Q(konec_clenstvi__isnull=True) | Q(konec_clenstvi__gte=today)
    ).values("klub_id")
    current_trainer_clubs = TreneriKlubu.objects.filter(
        trener__uzivatel=request.user,
        je_aktivni=True,
        zacatek_pusobeni__lte=today,
        konec_pusobeni__isnull=True,
        klub__je_aktivni=True,
    ).values("klub_id")
    current_profile_club_ids = current_swimmer_clubs.union(current_trainer_clubs)
    profile_clubs = (
        Klub.objects.filter(
            Q(
                clenstvi__plavec__uzivatel=request.user,
                clenstvi__stav=StavClenstvi.AKTIVNI,
                clenstvi__zacatek_clenstvi__lte=today,
            )
            | Q(
                působeni_treneru__trener__uzivatel=request.user,
                působeni_treneru__je_aktivni=True,
                působeni_treneru__konec_pusobeni__isnull=True,
            ),
            je_aktivni=True,
        )
        .filter(pk__in=current_profile_club_ids)
        .select_related("mesto__stat")
        .prefetch_related(
            Prefetch(
                "clenstvi",
                queryset=ClenstviKlubu.objects.filter(
                    stav=StavClenstvi.AKTIVNI,
                    zacatek_clenstvi__lte=today,
                )
                .filter(
                    Q(konec_clenstvi__isnull=True)
                    | Q(konec_clenstvi__gte=today)
                )
                .select_related("plavec__uzivatel")
                .order_by(
                    "plavec__uzivatel__last_name",
                    "plavec__uzivatel__first_name",
                ),
                to_attr="aktivni_clenstvi",
            )
        )
        .distinct()
        .order_by("nazev")
    )
    context = {
        'user': request.user,
        'is_trainer': Trener.objects.filter(uzivatel=request.user).exists(),
        'is_swimmer': Plavec.objects.filter(uzivatel=request.user).exists(),
        'swimmer_attendance': swimmer_attendance,
        'swimmer_memberships': (
            ClenstviKlubu.objects.filter(plavec__uzivatel=request.user)
            .select_related("klub__mesto__stat")
            .order_by("-zacatek_clenstvi")
        ),
        'trainer_assignments': (
            TreneriKlubu.objects.filter(trener__uzivatel=request.user)
            .select_related("klub__mesto__stat")
            .order_by("-zacatek_pusobeni")
        ),
        'trainer_swimmers': (
            ClenstviKlubu.objects.filter(
                klub_id__in=TreneriKlubu.objects.filter(
                    trener__uzivatel=request.user,
                    je_aktivni=True,
                    zacatek_pusobeni__lte=today,
                    konec_pusobeni__isnull=True,
                    klub__je_aktivni=True,
                ).values("klub_id"),
                stav=StavClenstvi.AKTIVNI,
                zacatek_clenstvi__lte=today,
            )
            .filter(
                Q(konec_clenstvi__isnull=True)
                | Q(konec_clenstvi__gte=today)
            )
            .select_related("plavec__uzivatel", "klub")
            .order_by("klub__nazev", "plavec__uzivatel__last_name", "plavec__uzivatel__first_name")
        ),
        'profile_clubs': profile_clubs,
    }
    return render(request, 'zavody/profile.html', context)


@login_required(login_url="login")
def coach_dashboard(request):
    if request.user.is_superuser:
        return redirect("admin_management")
    if not Trener.objects.filter(uzivatel=request.user).exists():
        return redirect("profile")

    today = timezone.localdate()
    active_assignments = TreneriKlubu.objects.filter(
        trener__uzivatel=request.user,
        je_aktivni=True,
        zacatek_pusobeni__lte=today,
        konec_pusobeni__isnull=True,
        klub__je_aktivni=True,
    )
    active_clubs = Klub.objects.filter(
        pk__in=active_assignments.values("klub_id"),
        je_aktivni=True,
    )
    now = timezone.now()
    clubs = (
        active_clubs
        .select_related("mesto__stat")
        .annotate(
            active_swimmer_count=Count(
                "clenstvi",
                filter=(
                    Q(
                        clenstvi__stav=StavClenstvi.AKTIVNI,
                        clenstvi__zacatek_clenstvi__lte=today,
                    )
                    & (
                        Q(clenstvi__konec_clenstvi__isnull=True)
                        | Q(clenstvi__konec_clenstvi__gte=today)
                    )
                ),
                distinct=True,
            )
        )
        .order_by("nazev")
    )
    club_races = Zavod.objects.filter(klub__in=active_clubs)
    club_trainings = Trenink.objects.filter(klub__in=active_clubs)
    upcoming_races = (
        club_races.filter(zacatek__gt=now)
        .select_related("klub")
        .order_by("zacatek")[:5]
    )
    upcoming_trainings = (
        club_trainings.filter(zacatek__gt=now)
        .select_related("klub")
        .order_by("zacatek")[:5]
    )
    ongoing_races = (
        club_races.filter(zacatek__lte=now, konec__gte=now)
        .select_related("klub")
        .order_by("zacatek")
    )
    ongoing_trainings = (
        club_trainings.filter(zacatek__lte=now, konec__gte=now)
        .select_related("klub")
        .order_by("zacatek")
    )
    completed_trainings = (
        club_trainings.filter(konec__lt=now)
        .select_related("klub")
        .order_by("-zacatek")[:5]
    )
    return render(
        request,
        "zavody/coach_dashboard.html",
        {
            "clubs": clubs,
            "active_club_count": clubs.count(),
            "upcoming_races": upcoming_races,
            "upcoming_trainings": upcoming_trainings,
            "ongoing_races": ongoing_races,
            "ongoing_trainings": ongoing_trainings,
            "completed_trainings": completed_trainings,
        },
    )


def _active_clubs_for_trainer(trainer):
    active_club_ids = TreneriKlubu.objects.filter(
        trener=trainer,
        je_aktivni=True,
        zacatek_pusobeni__lte=timezone.localdate(),
        konec_pusobeni__isnull=True,
        klub__je_aktivni=True,
    ).values("klub_id")
    return Klub.objects.filter(pk__in=active_club_ids, je_aktivni=True)


def _active_clubs_for_swimmer(swimmer):
    today = timezone.localdate()
    active_club_ids = ClenstviKlubu.objects.filter(
        plavec=swimmer,
        stav=StavClenstvi.AKTIVNI,
        zacatek_clenstvi__lte=today,
        klub__je_aktivni=True,
    ).filter(
        Q(konec_clenstvi__isnull=True) | Q(konec_clenstvi__gte=today)
    ).values("klub_id")
    return Klub.objects.filter(pk__in=active_club_ids, je_aktivni=True)


def _get_current_trainer(request):
    if request.user.is_superuser:
        return None
    return Trener.objects.filter(uzivatel=request.user).first()


def _swimmer_is_eligible_for_discipline(swimmer, discipline, race_year):
    age_category = discipline.vekova_kategorie
    age = race_year - swimmer.rok_narozeni
    age_is_valid = (
        age_category.minimalni_vek is None
        or age >= age_category.minimalni_vek
    ) and (
        age_category.maximalni_vek is None
        or age <= age_category.maximalni_vek
    )
    gender_is_valid = (
        discipline.kategorie_pohlavi not in ("muz", "zena")
        or swimmer.pohlavi == discipline.kategorie_pohlavi
    )
    return age_is_valid and gender_is_valid


@login_required(login_url="login")
@require_POST
def end_swimmer_membership(request, pk):
    trainer = _get_current_trainer(request)
    if trainer is None:
        messages.error(request, "Ukončit členství může pouze trenér.")
        return redirect("profile")

    today = timezone.localdate()
    membership = get_object_or_404(
        ClenstviKlubu.objects.select_related("plavec__uzivatel", "klub"),
        pk=pk,
        klub__in=_active_clubs_for_trainer(trainer),
        stav=StavClenstvi.AKTIVNI,
        zacatek_clenstvi__lte=today,
    )
    if membership.konec_clenstvi and membership.konec_clenstvi < today:
        raise Http404

    membership.stav = StavClenstvi.UKONCENE
    membership.konec_clenstvi = today
    membership.ukoncen_dne = timezone.now()
    membership.save(
        update_fields=("stav", "konec_clenstvi", "ukoncen_dne", "upraveno")
    )
    messages.success(
        request,
        f"Členství plavce {membership.plavec} v klubu {membership.klub} "
        "bylo ukončeno. Účet i historie zůstávají zachované.",
    )
    return redirect("profile")


@login_required(login_url="login")
def trainer_races(request):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    now = timezone.now()
    races = (
        Zavod.objects.filter(klub__in=_active_clubs_for_trainer(trainer))
        .select_related("klub")
        .prefetch_related(
            Prefetch(
                "discipliny",
                queryset=DisciplinyZavodu.objects.select_related(
                    "disciplina", "vekova_kategorie"
                ).order_by("poradi"),
            )
        )
    )
    return render(
        request,
        "zavody/trainer_races.html",
        {
            "race_sections": (
                {
                    "title": "Nadcházející závody",
                    "races": races.filter(zacatek__gt=now).order_by("zacatek"),
                },
                {
                    "title": "Probíhající závody",
                    "races": races.filter(
                        zacatek__lte=now,
                        konec__gte=now,
                    ).order_by("zacatek"),
                },
                {
                    "title": "Proběhlé závody",
                    "races": races.filter(konec__lt=now).order_by("-zacatek"),
                },
            ),
        },
    )


def _save_race_registrations(request, race, trainer, swimmers):
    if race.zacatek <= timezone.now():
        messages.error(
            request,
            "Přihlášky lze měnit pouze před začátkem závodu.",
        )
        return redirect("trainer_race_detail", pk=race.pk)

    discipline = get_object_or_404(
        DisciplinyZavodu,
        pk=request.POST.get("disciplina_zavodu_id"),
        zavod=race,
    )
    try:
        selected_swimmer_ids = {
            int(value) for value in request.POST.getlist("plavci")
        }
    except ValueError:
        messages.error(request, "Výběr plavců není platný.")
        return redirect("trainer_race_detail", pk=race.pk)

    swimmers_by_id = {swimmer.pk: swimmer for swimmer in swimmers}
    if not selected_swimmer_ids.issubset(swimmers_by_id):
        messages.error(
            request,
            "Přihlásit lze pouze plavce s aktivním členstvím v klubu závodu.",
        )
        return redirect("trainer_race_detail", pk=race.pk)

    race_year = timezone.localtime(race.zacatek).year
    age_category = discipline.vekova_kategorie
    entry_values_by_swimmer = {}
    for swimmer_id in selected_swimmer_ids:
        swimmer = swimmers_by_id[swimmer_id]
        age = race_year - swimmer.rok_narozeni
        if not _swimmer_is_eligible_for_discipline(
            swimmer,
            discipline,
            race_year,
        ):
            if (
                age_category.minimalni_vek is not None
                and age < age_category.minimalni_vek
            ) or (
                age_category.maximalni_vek is not None
                and age > age_category.maximalni_vek
            ):
                messages.error(
                    request,
                    f"{swimmer} nesplňuje věkovou hranici kategorie "
                    f"{age_category.nazev} (věk se počítá podle roku závodu).",
                )
            else:
                messages.error(
                    request,
                    f"{swimmer} nesplňuje pohlavní kategorii disciplíny.",
                )
            return redirect("trainer_race_detail", pk=race.pk)

        entry_form = UdajePrihlaskyForm(
            {
                "cislo_rozplavby": request.POST.get(
                    f"rozplavba_{swimmer_id}",
                    "",
                ),
                "cas": request.POST.get(f"prihlaseny_cas_{swimmer_id}", ""),
            }
        )
        if not entry_form.is_valid():
            messages.error(
                request,
                f"Údaje pro plavce {swimmer} nejsou platné: "
                + " ".join(
                    str(error)
                    for errors in entry_form.errors.values()
                    for error in errors
                ),
            )
            return redirect("trainer_race_detail", pk=race.pk)
        entry_values_by_swimmer[swimmer_id] = entry_form.cleaned_data

    eligible_swimmer_ids = [
        swimmer.pk
        for swimmer in swimmers
        if _swimmer_is_eligible_for_discipline(
            swimmer,
            discipline,
            race_year,
        )
    ]
    with transaction.atomic():
        current_registrations = Registrace.objects.filter(
            disciplina_zavodu=discipline,
            plavec_id__in=eligible_swimmer_ids,
        )
        current_registrations.exclude(
            plavec_id__in=selected_swimmer_ids
        ).update(stav=StavRegistrace.ODHLASEN)
        for swimmer_id in selected_swimmer_ids:
            Registrace.objects.update_or_create(
                disciplina_zavodu=discipline,
                plavec_id=swimmer_id,
                defaults={
                    "stafeta": None,
                    "vytvoril_trener": trainer,
                    "stav": StavRegistrace.PRIHLASEN,
                    "cislo_rozplavby": entry_values_by_swimmer[
                        swimmer_id
                    ]["cislo_rozplavby"],
                    "prihlaseny_cas_setiny": entry_values_by_swimmer[
                        swimmer_id
                    ]["cas"],
                },
            )
    messages.success(
        request,
        f"Přihlášky pro disciplínu {discipline.disciplina.nazev} byly uloženy.",
    )
    return redirect("trainer_race_detail", pk=race.pk)


@login_required(login_url="login")
def trainer_race_detail(request, pk):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    race = get_object_or_404(
        Zavod.objects.select_related("klub"),
        pk=pk,
        klub__in=_active_clubs_for_trainer(trainer),
    )
    disciplines = list(
        DisciplinyZavodu.objects.filter(zavod=race)
        .select_related("disciplina", "vekova_kategorie")
        .order_by("poradi")
    )
    today = timezone.localdate()
    swimmers = list(
        Plavec.objects.filter(
            clenstvi__klub=race.klub,
            clenstvi__stav=StavClenstvi.AKTIVNI,
            clenstvi__zacatek_clenstvi__lte=today,
        )
        .filter(
            Q(clenstvi__konec_clenstvi__isnull=True)
            | Q(clenstvi__konec_clenstvi__gte=today)
        )
        .select_related("uzivatel")
        .distinct()
        .order_by("uzivatel__last_name", "uzivatel__first_name")
    )
    result_formset_override = None
    result_discipline_override = None
    if request.method == "POST":
        now = timezone.now()
        action = request.POST.get("action")
        if action == "save_results":
            if race.konec >= now:
                messages.error(
                    request,
                    "Výsledky lze zadat až po skončení závodu.",
                )
                return redirect("trainer_race_detail", pk=race.pk)
            discipline = get_object_or_404(
                DisciplinyZavodu,
                pk=request.POST.get("disciplina_zavodu_id"),
                zavod=race,
            )
            eligible_registrations = list(
                discipline.registrace.filter(
                    stav=StavRegistrace.PRIHLASEN,
                    plavec__isnull=False,
                ).select_related("plavec__uzivatel")
            )
            result_formset = VysledekZavoduFormSet(
                request.POST,
                prefix=f"vysledky-{discipline.pk}",
            )
            if result_formset.is_valid():
                submitted_ids = [
                    form.cleaned_data["registrace_id"]
                    for form in result_formset.forms
                ]
                eligible_ids = {registration.pk for registration in eligible_registrations}
                if (
                    len(submitted_ids) != len(set(submitted_ids))
                    or set(submitted_ids) != eligible_ids
                ):
                    messages.error(
                        request,
                        "Výsledky musí odpovídat přihlášeným plavcům této disciplíny.",
                    )
                    return redirect("trainer_race_detail", pk=race.pk)
                race_part, _ = CastZavodu.objects.get_or_create(
                    disciplina_zavodu=discipline,
                    typ=TypCastiZavodu.FINALE,
                    cislo=1,
                    defaults={"zacatek": race.konec},
                )
                registrations_by_id = {
                    registration.pk: registration
                    for registration in eligible_registrations
                }
                with transaction.atomic():
                    for form in result_formset.forms:
                        values = form.cleaned_data
                        Vysledek.objects.update_or_create(
                            registrace=registrations_by_id[
                                values["registrace_id"]
                            ],
                            cast_zavodu=race_part,
                            defaults={
                                "stav": values["stav"],
                                "cas_setiny": values["cas_setiny"],
                                "umisteni": values["umisteni"],
                                "body": values["body"],
                                "poznamka": values["poznamka"],
                                "zadal_trener": trainer,
                                "je_zverejneny": True,
                            },
                        )
                messages.success(
                    request,
                    f"Výsledky disciplíny {discipline.disciplina.nazev} byly uloženy.",
                )
                return redirect("trainer_race_detail", pk=race.pk)
            result_formset_override = result_formset
            result_discipline_override = discipline.pk
        elif action == "save_registrations":
            return _save_race_registrations(request, race, trainer, swimmers)
        else:
            messages.error(
                request,
                "Neznámý typ akce závodu.",
            )
            return redirect("trainer_race_detail", pk=race.pk)

    race_year = timezone.localtime(race.zacatek).year
    registration_sections = []
    result_sections = []
    for discipline in disciplines:
        registrations_by_swimmer = {
            registration.plavec_id: registration
            for registration in discipline.registrace.filter(
                stav=StavRegistrace.PRIHLASEN,
                plavec__in=swimmers,
            )
        }
        eligible_swimmers = []
        for swimmer in swimmers:
            if not _swimmer_is_eligible_for_discipline(
                swimmer,
                discipline,
                race_year,
            ):
                continue
            eligible_swimmers.append(
                {
                    "swimmer": swimmer,
                    "age": race_year - swimmer.rok_narozeni,
                    "registration": registrations_by_swimmer.get(swimmer.pk),
                }
            )
        registration_sections.append(
            {
                "discipline": discipline,
                "eligible_swimmers": eligible_swimmers,
            }
        )
        if race.konec < timezone.now():
            active_registrations = list(
                discipline.registrace.filter(
                    stav=StavRegistrace.PRIHLASEN,
                    plavec__isnull=False,
                )
                .select_related("plavec__uzivatel")
                .order_by(
                    "plavec__uzivatel__last_name",
                    "plavec__uzivatel__first_name",
                )
            )
            race_part = CastZavodu.objects.filter(
                disciplina_zavodu=discipline,
                typ=TypCastiZavodu.FINALE,
                cislo=1,
            ).first()
            existing_results = {
                result.registrace_id: result
                for result in (
                    Vysledek.objects.filter(
                        cast_zavodu=race_part,
                        registrace__in=active_registrations,
                    )
                    if race_part
                    else ()
                )
            }
            initial_results = []
            for registration in active_registrations:
                result = existing_results.get(registration.pk)
                initial_results.append(
                    {
                        "registrace_id": registration.pk,
                        "stav": result.stav if result else StavVysledku.PLATNY,
                        "cas": result.cas_formatovany if result else "",
                        "umisteni": result.umisteni if result else "",
                        "body": result.body if result else "",
                        "poznamka": result.poznamka if result else "",
                    }
                )
            formset = (
                result_formset_override
                if discipline.pk == result_discipline_override
                else VysledekZavoduFormSet(
                    prefix=f"vysledky-{discipline.pk}",
                    initial=initial_results,
                )
            )
            result_sections.append(
                {
                    "discipline": discipline,
                    "registrations": active_registrations,
                    "formset": formset,
                    "rows": [
                        {"registration": registration, "form": form}
                        for registration, form in zip(
                            active_registrations,
                            formset.forms,
                        )
                    ],
                }
            )
    return render(
        request,
        "zavody/trainer_race_detail.html",
        {
            "race": race,
            "disciplines": disciplines,
            "swimmers": swimmers,
            "registration_sections": registration_sections,
            "can_edit_race": race.zacatek > timezone.now(),
            "can_edit_registrations": race.zacatek > timezone.now(),
            "can_edit_results": race.konec < timezone.now(),
            "result_sections": result_sections,
        },
    )


@login_required(login_url="login")
def create_race(request):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    active_clubs = _active_clubs_for_trainer(trainer)
    form = VytvoritZavodForm(
        request.POST or None,
        active_clubs=active_clubs,
    )
    discipline_formset = DisciplinyZavoduFormSet(
        request.POST or None,
        prefix="discipliny",
    )
    if request.method == "POST":
        form_is_valid = form.is_valid()
        disciplines_are_valid = discipline_formset.is_valid()
        if form_is_valid and disciplines_are_valid:
            with transaction.atomic():
                race = form.save(commit=False)
                race.vytvoril_trener = trainer
                race.save()
                discipline_formset.instance = race
                discipline_formset.save()
            messages.success(request, f"Závod {race.nazev} byl naplánován.")
            return redirect("trainer_races")

    return render(
        request,
        "zavody/create_race.html",
        {
            "form": form,
            "discipline_formset": discipline_formset,
            "has_disciplines": Disciplina.objects.filter(je_aktivni=True).exists(),
        },
    )


@login_required(login_url="login")
def edit_race(request, pk):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    race = get_object_or_404(
        Zavod.objects.select_related("klub"),
        pk=pk,
        klub__in=_active_clubs_for_trainer(trainer),
    )
    if race.zacatek <= timezone.now():
        messages.error(request, "Závod lze upravovat pouze před jeho začátkem.")
        return redirect("trainer_race_detail", pk=race.pk)
    original_race_year = timezone.localtime(race.zacatek).year

    form = VytvoritZavodForm(
        request.POST or None,
        instance=race,
        active_clubs=_active_clubs_for_trainer(trainer),
    )
    discipline_formset = DisciplinyZavoduFormSet(
        request.POST or None,
        instance=race,
        prefix="discipliny",
    )
    if request.method == "POST":
        form_is_valid = form.is_valid()
        disciplines_are_valid = discipline_formset.is_valid()
        if (
            form_is_valid
            and form.cleaned_data["zacatek"] <= timezone.now()
        ):
            form.add_error(
                "zacatek",
                "Začátek závodu musí zůstat v budoucnosti.",
            )
            form_is_valid = False

        if (
            form_is_valid
            and timezone.localtime(form.cleaned_data["zacatek"]).year
            != original_race_year
            and race.discipliny.filter(registrace__isnull=False).exists()
        ):
            form.add_error(
                "zacatek",
                "Rok závodu nelze změnit, pokud už jsou v závodě přihlášení plavci.",
            )
            form_is_valid = False

        if form_is_valid and disciplines_are_valid:
            with transaction.atomic():
                race = form.save()
                _save_race_discipline_formset(discipline_formset)
            messages.success(request, f"Závod {race.nazev} byl upraven.")
            return redirect("trainer_race_detail", pk=race.pk)

    return render(
        request,
        "zavody/create_race.html",
        {
            "form": form,
            "discipline_formset": discipline_formset,
            "has_disciplines": Disciplina.objects.filter(je_aktivni=True).exists(),
            "is_edit": True,
            "race": race,
        },
    )


def _save_race_discipline_formset(formset):
    changed_orders = [
        form
        for form in formset.forms
        if form.instance.pk
        and not form.cleaned_data.get("DELETE")
        and "poradi" in form.changed_data
    ]
    if changed_orders:
        submitted_orders = [
            form.cleaned_data["poradi"]
            for form in formset.forms
            if form.cleaned_data and not form.cleaned_data.get("DELETE")
        ]
        highest_order = max(
            [*submitted_orders, *formset.instance.discipliny.values_list(
                "poradi", flat=True
            )],
            default=0,
        )
        for offset, form in enumerate(changed_orders, start=1):
            DisciplinyZavodu.objects.filter(pk=form.instance.pk).update(
                poradi=highest_order + offset
            )
    formset.save()


@login_required(login_url="login")
def trainer_trainings(request):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    now = timezone.now()
    trainings = (
        Trenink.objects.filter(klub__in=_active_clubs_for_trainer(trainer))
        .select_related("klub")
    )
    return render(
        request,
        "zavody/trainer_trainings.html",
        {
            "now": now,
            "training_sections": (
                {
                    "title": "Nadcházející tréninky",
                    "trainings": trainings.filter(zacatek__gt=now).order_by(
                        "zacatek"
                    ),
                },
                {
                    "title": "Probíhající tréninky",
                    "trainings": trainings.filter(
                        zacatek__lte=now,
                        konec__gte=now,
                    ).order_by("zacatek"),
                },
                {
                    "title": "Proběhlé tréninky",
                    "trainings": trainings.filter(konec__lt=now).order_by(
                        "-zacatek"
                    ),
                },
            ),
        },
    )


@login_required(login_url="login")
def trainer_training_detail(request, pk):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    training = get_object_or_404(
        Trenink.objects.select_related("klub"),
        pk=pk,
        klub__in=_active_clubs_for_trainer(trainer),
    )
    training_date = timezone.localtime(training.zacatek).date()
    memberships = list(
        ClenstviKlubu.objects.filter(
            klub=training.klub,
            stav__in=(StavClenstvi.AKTIVNI, StavClenstvi.UKONCENE),
            zacatek_clenstvi__lte=training_date,
            klub__je_aktivni=True,
        )
        .filter(
            Q(konec_clenstvi__isnull=True)
            | Q(konec_clenstvi__gte=training_date)
        )
        .select_related("plavec__uzivatel")
        .order_by("plavec__uzivatel__last_name", "plavec__uzivatel__first_name")
        .distinct()
    )
    swimmer_ids = [membership.plavec_id for membership in memberships]
    responses = {
        response.plavec_id: response.odpoved
        for response in OdpovedUcastiTreninku.objects.filter(
            trenink=training,
            plavec_id__in=swimmer_ids,
        )
    }
    swimmers_by_id = {
        membership.plavec_id: membership.plavec for membership in memberships
    }
    attending = [
        swimmers_by_id[swimmer_id]
        for swimmer_id, response in responses.items()
        if response == OdpovedNaTrenink.PRIJDU
    ]
    not_attending = [
        swimmers_by_id[swimmer_id]
        for swimmer_id, response in responses.items()
        if response == OdpovedNaTrenink.NEPRIJDU
    ]
    unanswered = [
        membership.plavec
        for membership in memberships
        if membership.plavec_id not in responses
    ]
    attendance_by_swimmer = {
        attendance.plavec_id: attendance
        for attendance in Dochazka.objects.filter(
            trenink=training,
            plavec_id__in=swimmer_ids,
        )
    }
    attendance_initial = [
        {
            "plavec_id": membership.plavec_id,
            "stav": (
                attendance_by_swimmer[membership.plavec_id].stav
                if membership.plavec_id in attendance_by_swimmer
                and attendance_by_swimmer[membership.plavec_id].stav
                != "prihlasen"
                else ""
            ),
        }
        for membership in memberships
    ]
    is_completed = training.konec < timezone.now()
    report_form = SkutecnyPrubehTreninkuForm(instance=training)
    attendance_formset = DochazkaTreninkuFormSet(
        prefix="dochazka",
        initial=attendance_initial,
    )
    if request.method == "POST":
        if not is_completed:
            messages.error(
                request,
                "Skutečný průběh a docházku lze zadat až po skončení tréninku.",
            )
            return redirect("trainer_training_detail", pk=training.pk)
        if request.POST.get("action") == "save_report":
            report_form = SkutecnyPrubehTreninkuForm(
                request.POST,
                instance=training,
            )
            if report_form.is_valid():
                report_form.save()
                messages.success(request, "Skutečný průběh tréninku byl uložen.")
                return redirect("trainer_training_detail", pk=training.pk)
        elif request.POST.get("action") == "save_attendance":
            attendance_formset = DochazkaTreninkuFormSet(
                request.POST,
                prefix="dochazka",
            )
            if attendance_formset.is_valid():
                submitted_swimmer_ids = {
                    form.cleaned_data["plavec_id"]
                    for form in attendance_formset.forms
                }
                if not submitted_swimmer_ids.issubset(set(swimmer_ids)):
                    messages.error(
                        request,
                        "Docházku lze upravit pouze pro aktuální členy tohoto klubu.",
                    )
                    return redirect("trainer_training_detail", pk=training.pk)
                for form in attendance_formset.forms:
                    swimmer_id = form.cleaned_data["plavec_id"]
                    status = form.cleaned_data["stav"]
                    if not status:
                        continue
                    Dochazka.objects.update_or_create(
                        trenink=training,
                        plavec_id=swimmer_id,
                        defaults={
                            "stav": status,
                            "oznacil_trener": trainer,
                            "oznaceno_dne": timezone.now(),
                        },
                    )
                messages.success(request, "Skutečná docházka byla uložena.")
                return redirect("trainer_training_detail", pk=training.pk)
            report_form = SkutecnyPrubehTreninkuForm(instance=training)
        else:
            report_form = SkutecnyPrubehTreninkuForm(instance=training)
            attendance_formset = DochazkaTreninkuFormSet(
                prefix="dochazka",
                initial=attendance_initial,
            )
    else:
        report_form = SkutecnyPrubehTreninkuForm(instance=training)
        attendance_formset = DochazkaTreninkuFormSet(
            prefix="dochazka",
            initial=attendance_initial,
        )
    attendance_rows = [
        {
            "swimmer": membership.plavec,
            "form": attendance_formset.forms[index],
            "record": attendance_by_swimmer.get(membership.plavec_id),
        }
        for index, membership in enumerate(memberships)
    ]
    return render(
        request,
        "zavody/trainer_training_detail.html",
        {
            "training": training,
            "attending": attending,
            "not_attending": not_attending,
            "unanswered": unanswered,
            "attendance_formset": attendance_formset,
            "report_form": report_form,
            "is_completed": is_completed,
            "memberships": memberships,
            "attendance_rows": attendance_rows,
            "attending_ids": [swimmer.pk for swimmer in attending],
            "not_attending_ids": [swimmer.pk for swimmer in not_attending],
        },
    )


@login_required(login_url="login")
def create_training(request):
    trainer = _get_current_trainer(request)
    if trainer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    active_clubs = _active_clubs_for_trainer(trainer)
    form = VytvoritTreninkForm(
        request.POST or None,
        active_clubs=active_clubs,
    )
    if request.method == "POST" and form.is_valid():
        training = form.save(commit=False)
        training.vytvoril_trener = trainer
        training.save()
        messages.success(request, f"Trénink {training.nazev} byl naplánován.")
        return redirect("trainer_trainings")

    return render(request, "zavody/create_training.html", {"form": form})


@login_required(login_url="login")
@require_POST
def respond_to_training(request, pk):
    swimmer = Plavec.objects.filter(uzivatel=request.user).first()
    if swimmer is None:
        return redirect("admin_management" if request.user.is_superuser else "profile")

    training = get_object_or_404(
        Trenink.objects.filter(
            klub__in=_active_clubs_for_swimmer(swimmer),
            zacatek__gt=timezone.now(),
        ),
        pk=pk,
    )
    response_value = request.POST.get("odpoved")
    if response_value not in OdpovedNaTrenink.values:
        messages.error(request, "Vyberte, zda na trénink přijdete.")
        return redirect("swimmer_dashboard")

    OdpovedUcastiTreninku.objects.update_or_create(
        trenink=training,
        plavec=swimmer,
        defaults={"odpoved": response_value},
    )
    messages.success(request, "Vaše odpověď na trénink byla uložena.")
    return redirect("swimmer_dashboard")


@login_required(login_url="login")
def swimmer_races(request):
    if request.user.is_superuser:
        return redirect("admin_management")
    swimmer = Plavec.objects.filter(uzivatel=request.user).first()
    if swimmer is None:
        return redirect("profile")

    now = timezone.now()
    races = (
        Zavod.objects.filter(klub__in=_active_clubs_for_swimmer(swimmer))
        .select_related("klub")
        .prefetch_related(
            Prefetch(
                "discipliny",
                queryset=DisciplinyZavodu.objects.select_related(
                    "disciplina", "vekova_kategorie"
                ).order_by("poradi"),
            )
        )
    )
    return render(
        request,
        "zavody/swimmer_races.html",
        {
            "race_sections": (
                {
                    "title": "Nadcházející závody",
                    "races": races.filter(zacatek__gt=now).order_by("zacatek"),
                },
                {
                    "title": "Probíhající závody",
                    "races": races.filter(
                        zacatek__lte=now,
                        konec__gte=now,
                    ).order_by("zacatek"),
                },
                {
                    "title": "Proběhlé závody",
                    "races": races.filter(konec__lt=now).order_by("-zacatek"),
                },
            ),
        },
    )


@login_required(login_url="login")
def swimmer_race_detail(request, pk):
    if request.user.is_superuser:
        return redirect("admin_management")
    swimmer = Plavec.objects.filter(uzivatel=request.user).first()
    if swimmer is None:
        return redirect("profile")

    race = get_object_or_404(
        Zavod.objects.select_related("klub", "vytvoril_trener__uzivatel"),
        pk=pk,
        klub__in=_active_clubs_for_swimmer(swimmer),
    )
    disciplines = (
        DisciplinyZavodu.objects.filter(zavod=race)
        .select_related("disciplina", "vekova_kategorie")
        .prefetch_related(
            Prefetch(
                "registrace",
                queryset=Registrace.objects.filter(
                    stav=StavRegistrace.PRIHLASEN,
                )
                .select_related(
                    "plavec__uzivatel",
                    "stafeta__klub",
                )
                .order_by(
                    "plavec__uzivatel__last_name",
                    "plavec__uzivatel__first_name",
                ),
                to_attr="aktivni_registrace",
            )
        )
        .order_by("poradi")
    )
    swimmer_results = (
        Vysledek.objects.filter(
            registrace__plavec__isnull=False,
            cast_zavodu__disciplina_zavodu__zavod=race,
            je_zverejneny=True,
        )
        .select_related(
            "registrace__plavec__uzivatel",
            "cast_zavodu__disciplina_zavodu__disciplina",
        )
        .order_by("cast_zavodu__disciplina_zavodu__poradi", "umisteni")
    )
    results_by_discipline = {}
    for result in swimmer_results:
        discipline_id = result.cast_zavodu.disciplina_zavodu_id
        results_by_discipline.setdefault(discipline_id, []).append(result)
    for discipline in disciplines:
        discipline.swimmer_results = results_by_discipline.get(discipline.pk, [])
    return render(
        request,
        "zavody/swimmer_race_detail.html",
        {
            "race": race,
            "disciplines": disciplines,
            "now": timezone.now(),
        },
    )


@login_required(login_url="login")
def swimmer_trainings(request):
    if request.user.is_superuser:
        return redirect("admin_management")
    swimmer = Plavec.objects.filter(uzivatel=request.user).first()
    if swimmer is None:
        return redirect("profile")

    now = timezone.now()
    trainings = (
        Trenink.objects.filter(klub__in=_active_clubs_for_swimmer(swimmer))
        .select_related("klub")
    )
    return render(
        request,
        "zavody/swimmer_trainings.html",
        {
            "now": now,
            "training_sections": (
                {
                    "title": "Nadcházející tréninky",
                    "trainings": trainings.filter(zacatek__gt=now).order_by(
                        "zacatek"
                    ),
                },
                {
                    "title": "Probíhající tréninky",
                    "trainings": trainings.filter(
                        zacatek__lte=now,
                        konec__gte=now,
                    ).order_by("zacatek"),
                },
                {
                    "title": "Proběhlé tréninky",
                    "trainings": trainings.filter(konec__lt=now).order_by(
                        "-zacatek"
                    ),
                },
            ),
        },
    )


@login_required(login_url="login")
def swimmer_training_detail(request, pk):
    if request.user.is_superuser:
        return redirect("admin_management")
    swimmer = Plavec.objects.filter(uzivatel=request.user).first()
    if swimmer is None:
        return redirect("profile")

    training = get_object_or_404(
        Trenink.objects.select_related("klub", "vytvoril_trener__uzivatel"),
        pk=pk,
        klub__in=_active_clubs_for_swimmer(swimmer),
    )
    attending_swimmers = Plavec.objects.filter(
        odpovedi_na_treninky__trenink=training,
        odpovedi_na_treninky__odpoved=OdpovedNaTrenink.PRIJDU,
    ).select_related("uzivatel").order_by(
        "uzivatel__last_name",
        "uzivatel__first_name",
    )
    attendance_records = list(
        Dochazka.objects.filter(trenink=training)
        .select_related("plavec__uzivatel")
        .order_by(
            "plavec__uzivatel__last_name",
            "plavec__uzivatel__first_name",
        )
    )
    attended_swimmers = [
        attendance.plavec
        for attendance in attendance_records
        if attendance.stav == "pritomen"
    ]
    my_attendance = next(
        (
            attendance
            for attendance in attendance_records
            if attendance.plavec_id == swimmer.pk
        ),
        None,
    )
    my_response = OdpovedUcastiTreninku.objects.filter(
        trenink=training,
        plavec=swimmer,
    ).values_list("odpoved", flat=True).first()
    return render(
        request,
        "zavody/swimmer_training_detail.html",
        {
            "training": training,
            "attending_swimmers": attending_swimmers,
            "attended_swimmers": attended_swimmers,
            "my_attendance": my_attendance,
            "my_response": my_response,
            "is_completed": training.konec < timezone.now(),
        },
    )


@login_required(login_url="login")
def swimmer_dashboard(request):
    if request.user.is_superuser:
        return redirect("admin_management")
    if not Plavec.objects.filter(uzivatel=request.user).exists():
        return redirect("profile")

    swimmer = Plavec.objects.get(uzivatel=request.user)
    clubs = (
        _active_clubs_for_swimmer(swimmer)
        .select_related("mesto__stat")
        .distinct()
        .order_by("nazev")
    )
    now = timezone.now()
    club_races = Zavod.objects.filter(klub__in=clubs)
    races = (
        club_races.filter(zacatek__gt=now)
        .select_related("klub")
        .prefetch_related(
            Prefetch(
                "discipliny",
                queryset=DisciplinyZavodu.objects.select_related(
                    "disciplina", "vekova_kategorie"
                ).order_by("poradi"),
            )
        )
        .order_by("zacatek")
    )
    ongoing_races = (
        club_races.filter(zacatek__lte=now, konec__gte=now)
        .select_related("klub")
        .order_by("zacatek")
    )
    completed_races = list(
        club_races.filter(konec__lt=now)
        .select_related("klub")
        .order_by("-zacatek")[:10]
    )
    completed_race_ids = [race.pk for race in completed_races]
    swimmer_results = Vysledek.objects.filter(
        registrace__plavec=swimmer,
        cast_zavodu__disciplina_zavodu__zavod_id__in=completed_race_ids,
        je_zverejneny=True,
    ).select_related(
        "registrace__disciplina_zavodu__disciplina",
        "cast_zavodu",
    ).order_by(
        "cast_zavodu__disciplina_zavodu__poradi",
        "umisteni",
    )
    results_by_race = {}
    for result in swimmer_results:
        race_id = result.cast_zavodu.disciplina_zavodu.zavod_id
        results_by_race.setdefault(race_id, []).append(result)
    for race in completed_races:
        race.swimmer_results = results_by_race.get(race.pk, [])
    response_subquery = OdpovedUcastiTreninku.objects.filter(
        trenink_id=OuterRef("pk"),
        plavec=swimmer,
    ).values("odpoved")[:1]
    club_trainings = Trenink.objects.filter(klub__in=clubs)
    trainings = (
        club_trainings.filter(zacatek__gt=now)
        .select_related("klub")
        .annotate(moje_odpoved=Subquery(response_subquery))
        .order_by("zacatek")
    )
    ongoing_trainings = (
        club_trainings.filter(zacatek__lte=now, konec__gte=now)
        .select_related("klub")
        .order_by("zacatek")
    )
    completed_trainings = list(
        club_trainings.filter(konec__lt=now)
        .select_related("klub")
        .order_by("-zacatek")[:10]
    )
    completed_training_ids = [training.pk for training in completed_trainings]
    attendance_by_training = {
        attendance.trenink_id: attendance
        for attendance in Dochazka.objects.filter(
            trenink_id__in=completed_training_ids,
            plavec=swimmer,
        )
    }
    for training in completed_trainings:
        training.moje_dochazka = attendance_by_training.get(training.pk)
    return render(
        request,
        "zavody/swimmer_dashboard.html",
        {
            "clubs": clubs,
            "races": races,
            "ongoing_races": ongoing_races,
            "completed_races": completed_races,
            "trainings": trainings,
            "ongoing_trainings": ongoing_trainings,
            "completed_trainings": completed_trainings,
        },
    )


# Seznam trenérů
@superuser_required
def treneri_list(request):
    treneri = Trener.objects.all().select_related('klub', 'stat')
    
    query = request.GET.get('q')
    klub_filter = request.GET.get('klub')
    
    if query:
        treneri = treneri.filter(Q(jmeno__icontains=query) | Q(prijmeni__icontains=query))
    if klub_filter:
        treneri = treneri.filter(klub_id=klub_filter)
    
    kluby = Klub.objects.all()
    
    context = {
        'treneri': treneri,
        'kluby': kluby,
        'query': query,
        'klub_filter': klub_filter,
    }
    return render(request, 'zavody/treneri_list.html', context)

# Detail trenéra
@superuser_required
def trener_detail(request, pk):
    trener = get_object_or_404(Trener, trener_id=pk)
    plavci = trener.plavci.all()
    
    context = {
        'trener': trener,
        'plavci': plavci,
    }
    return render(request, 'zavody/trener_detail.html', context)

# Přidání svěřence trenérem
@superuser_required
@login_required(login_url='login')
def add_sverenek(request):
    # Zkontroluj, zda je uživatel trenér
    try:
        # Kontroluj roli přes UserProfile
        if not hasattr(request.user, 'profile') or request.user.profile.role != 'trener':
            messages.error(request, 'Nejste zaregistrován/a jako trenér.')
            return redirect('home')
        
        # Najdi trenéra asociovaného s tímto uživatelem
        treneri = Trener.objects.filter(jmeno__icontains=request.user.first_name) if request.user.first_name else Trener.objects.filter(jmeno__icontains=request.user.username)
        if not treneri.exists():
            # Pokud neexistuje, vytvoř nový Trener záznam
            trener = Trener.objects.create(
                jmeno=request.user.first_name or request.user.username,
                prijmeni=request.user.last_name or '',
                klub_id=1  # Default klub (měl by existovat)
            )
        else:
            trener = treneri.first()
        
        if request.method == 'POST':
            plavec_id = request.POST.get('plavec_id')
            plavec = get_object_or_404(Plavec, plavec_id=plavec_id)
            
            if trener.plavci.filter(plavec_id=plavec_id).exists():
                messages.warning(request, 'Tento plavec je již ve vašem seznamu.')
            else:
                trener.plavci.add(plavec)
                messages.success(request, f'Plavec {plavec.jmeno} {plavec.prijmeni} byl přidán do vašeho seznamu.')
            
            return redirect('add_sverenek')
        
        # Vyber všechny plavce, které trenér nemá
        visi_plavci = Plavec.objects.exclude(treneri__trener_id=trener.trener_id)
        
        context = {
            'trener': trener,
            'visi_plavci': visi_plavci,
            'soucasni_plavci': trener.plavci.all(),
        }
        return render(request, 'zavody/add_sverenek.html', context)
    except Exception as e:
        messages.error(request, 'Došlo k chybě. Kontaktujte administrátora.')
        return redirect('profile')


# Zápis plavců trenéra na závody
@superuser_required
@login_required(login_url='login')
def zapsat_plavce_na_zavod(request):
    """Stránka pro zápis vlastních plavců na závody"""
    try:
        # Kontroluj roli přes UserProfile
        if not hasattr(request.user, 'profile') or request.user.profile.role != 'trener':
            messages.error(request, 'Nejste zaregistrován/a jako trenér.')
            return redirect('home')
        
        # Najít trenéra podle user.first_name
        treneri = Trener.objects.filter(jmeno__icontains=request.user.first_name) if request.user.first_name else Trener.objects.filter(jmeno__icontains=request.user.username)
        if not treneri.exists():
            # Pokud neexistuje, vytvoř nový Trener záznam
            trener = Trener.objects.create(
                jmeno=request.user.first_name or request.user.username,
                prijmeni=request.user.last_name or '',
                klub_id=1  # Default klub (měl by existovat)
            )
        else:
            trener = treneri.first()
        
        if request.method == 'POST':
            zavod_id = request.POST.get('zavod_id')
            plavci_ids = request.POST.getlist('plavci')
            discipliny_ids = request.POST.getlist('discipliny')
            
            if not zavod_id:
                messages.error(request, 'Vyberte prosím závod.')
                return redirect('zapsat_plavce_na_zavod')
            
            if not discipliny_ids:
                messages.error(request, 'Vyberte prosím alespoň jednu disciplinu.')
                return redirect('zapsat_plavce_na_zavod')
            
            zavod = get_object_or_404(Zavod, zavod_id=zavod_id)
            
            # Přidat plavce na závod
            if plavci_ids:
                for plavec_id in plavci_ids:
                    try:
                        plavec = get_object_or_404(Plavec, plavec_id=plavec_id)
                        # Zkontrolovat, zda je plavec ve svěřencích trenéra
                        if trener.plavci.filter(plavec_id=plavec_id).exists():
                            # Přidat do závodu - vytvoř Vysledek POUZE pro vybrané discipliny
                            for disciplina_id in discipliny_ids:
                                try:
                                    disciplina = Disciplina.objects.get(disciplina_id=disciplina_id)
                                    # Zkontrolovat, zda už existuje záznam
                                    if not Vysledek.objects.filter(zavod=zavod, plavec=plavec, disciplina=disciplina).exists():
                                        Vysledek.objects.create(
                                            zavod=zavod,
                                            plavec=plavec,
                                            disciplina=disciplina,
                                            umisteni=999  # Default placeholder
                                        )
                                except Disciplina.DoesNotExist:
                                    pass
                            messages.success(request, f'Plavec {plavec.jmeno} {plavec.prijmeni} byl zapsán na {len(discipliny_ids)} disciplin.')
                        else:
                            messages.warning(request, f'{plavec.jmeno} {plavec.prijmeni} není ve vašem seznamu svěřenců.')
                    except Exception as e:
                        messages.error(request, f'Chyba při zápisu plavce: {str(e)}')
                
                messages.info(request, 'Zápis plavců byl zaregistrován.')
            else:
                messages.warning(request, 'Vyberte alespoň jednoho plavce.')
            
            return redirect('zapsat_plavce_na_zavod')
        
        # Všechny budoucí závody
        from datetime import datetime
        budouci_zavody = Zavod.objects.filter(datum__gte=datetime.now().date()).order_by('datum')
        
        # Připrav discipliny pro každý závod
        zavody_with_disciplines = []
        for zavod in budouci_zavody:
            disciplines = DisciplinyZavodu.objects.filter(zavod=zavod).select_related('disciplina').order_by('zacatek')
            zavody_with_disciplines.append({
                'zavod': zavod,
                'disciplines': disciplines
            })
        
        context = {
            'trener': trener,
            'budouci_zavody': budouci_zavody,
            'zavody_with_disciplines': zavody_with_disciplines,
            'soucasni_plavci': trener.plavci.all(),
        }
        return render(request, 'zavody/zapsat_plavce_na_zavod.html', context)
    except Exception as e:
        messages.error(request, 'Došlo k chybě. Kontaktujte administrátora.')
        return redirect('profile')

# Přidání plavce do klubu trenérem
@superuser_required
@login_required
def add_plavec_to_klub(request):
    if request.user.profile.role != 'trener':
        messages.error(request, 'Přístup pouze pro trenéry.')
        return redirect('home')
    
    try:
        # Získej trenéra a jeho klub
        trener = Trener.objects.get(
            jmeno=request.user.first_name or '',
            prijmeni=request.user.last_name or ''
        )
        klub = trener.klub
        
        if not klub:
            messages.error(request, 'Trenér nemá přiřazený klub.')
            return redirect('profile')
        
        if request.method == 'POST':
            plavec_id = request.POST.get('plavec_id')
            
            if plavec_id:
                try:
                    plavec = Plavec.objects.get(plavec_id=plavec_id)
                    # Přiřaď plavce do klubu
                    plavec.klub = klub
                    plavec.save()
                    messages.success(request, f'{plavec.jmeno} {plavec.prijmeni} byl/a přidán/a do klubu {klub.nazev}.')
                    return redirect('profile')
                except Plavec.DoesNotExist:
                    messages.error(request, 'Plavec nebyl nalezen.')
            else:
                messages.error(request, 'Vyberte plavce.')
        
        # Zobraz seznam plavců bez klubu nebo s jiným klubem
        plavci_bez_klubu = Plavec.objects.filter(klub__isnull=True)
        plavci_jiny_klub = Plavec.objects.exclude(klub=klub)
        
        context = {
            'klub': klub,
            'trener': trener,
            'plavci_bez_klubu': plavci_bez_klubu,
            'plavci_jiny_klub': plavci_jiny_klub,
        }
        return render(request, 'zavody/add_plavec_to_klub.html', context)
    except Trener.DoesNotExist:
        messages.error(request, 'Trenér nebyl nalezen v systému.')
        return redirect('profile')
    except Exception as e:
        messages.error(request, 'Došlo k chybě.')
        return redirect('profile')


@login_required(login_url="login")
def create_swimmer(request):
    trener = Trener.objects.filter(uzivatel=request.user).first()
    if trener is None:
        messages.error(request, "Vytvářet účty plavců může pouze trenér.")
        return redirect("profile")

    active_clubs = _active_clubs_for_trainer(trener)
    if not active_clubs.exists():
        messages.error(request, "Nemáte žádný aktivní klub, ve kterém můžete vytvořit plavce.")
        return redirect("profile")

    action = request.POST.get("action", "create_one") if request.method == "POST" else None
    form = VytvoritPlavceForm(
        request.POST if action == "create_one" else None,
        trener=trener,
    )
    csv_form = ImportPlavcuCsvForm(
        request.POST if action == "preview_csv" else None,
        request.FILES if action == "preview_csv" else None,
        active_clubs=active_clubs,
    )
    session_key = "swimmer_csv_import_preview"

    def render_page(preview=None):
        return render(
            request,
            "zavody/create_swimmer.html",
            {
                "form": form,
                "csv_form": csv_form,
                "csv_preview": preview,
            },
        )

    if action == "preview_csv":
        request.session.pop(session_key, None)
        if csv_form.is_valid():
            try:
                valid_rows, row_errors = csv_form.parse_rows()
            except DjangoValidationError as error:
                csv_form.add_error("csv_soubor", error)
            else:
                club = csv_form.cleaned_data["klub"]
                preview = {
                    "id": uuid.uuid4().hex,
                    "user_id": request.user.pk,
                    "club_id": club.pk,
                    "created_at": timezone.now().timestamp(),
                    "rows": valid_rows,
                    "errors": row_errors,
                }
                request.session[session_key] = preview
                return render_page(
                    {
                        **preview,
                        "club": club,
                        "valid_count": len(valid_rows),
                        "invalid_count": len(
                            {error["row"] for error in row_errors}
                        ),
                    }
                )
        return render_page()

    if action == "confirm_csv":
        preview = request.session.get(session_key)
        import_id = request.POST.get("import_id")
        if (
            not preview
            or preview.get("id") != import_id
            or preview.get("user_id") != request.user.pk
            or timezone.now().timestamp() - preview.get("created_at", 0) > 900
        ):
            request.session.pop(session_key, None)
            messages.error(
                request,
                "Náhled importu vypršel nebo už není platný. Nahrajte CSV znovu.",
            )
            return redirect("create_swimmer")

        club = active_clubs.filter(pk=preview.get("club_id")).first()
        if club is None:
            request.session.pop(session_key, None)
            messages.error(
                request,
                "Do tohoto klubu už nemáte oprávnění. Import nebyl proveden.",
            )
            return redirect("create_swimmer")

        if not preview.get("rows"):
            messages.error(request, "V náhledu není žádný platný účet k vytvoření.")
            return redirect("create_swimmer")

        conflicting_usernames = [
            row["username"]
            for row in preview["rows"]
            if User.objects.filter(username=row["username"]).exists()
        ]
        if conflicting_usernames:
            preview["errors"].extend(
                {
                    "row": "—",
                    "message": f"Uživatelské jméno {username} mezitím začal používat jiný účet.",
                }
                for username in conflicting_usernames
            )
            preview["rows"] = [
                row for row in preview["rows"]
                if row["username"] not in conflicting_usernames
            ]
            preview["id"] = uuid.uuid4().hex
            request.session[session_key] = preview
            return render_page(
                {
                    **preview,
                    "club": club,
                    "valid_count": len(preview["rows"]),
                    "invalid_count": len(
                        {error["row"] for error in preview["errors"]}
                    ),
                }
            )

        credentials = []
        try:
            with transaction.atomic():
                for row in preview["rows"]:
                    user = User(
                        username=row["username"],
                        first_name=row["first_name"],
                        last_name=row["last_name"],
                        email=row["email"],
                    )
                    for _ in range(5):
                        password = f"Sw!{secrets.token_urlsafe(18)}"
                        try:
                            validate_password(password, user=user)
                        except DjangoValidationError:
                            continue
                        break
                    else:
                        raise RuntimeError(
                            "Nepodařilo se vytvořit heslo splňující nastavené požadavky."
                        )

                    user.set_password(password)
                    user.save()
                    ProfilUctu.objects.create(
                        uzivatel=user,
                        vytvoril_uzivatel=request.user,
                        vyzaduje_zmenu_hesla=True,
                    )
                    plavec = Plavec.objects.create(
                        uzivatel=user,
                        pohlavi=row["gender"],
                        rok_narozeni=row["year"],
                    )
                    ClenstviKlubu.objects.create(
                        klub=club,
                        plavec=plavec,
                        vytvoril_trener=trener,
                        stav=StavClenstvi.AKTIVNI,
                        zacatek_clenstvi=timezone.localdate(),
                    )
                    credentials.append(
                        {
                            "username": user.username,
                            "password": password,
                            "first_name": user.first_name,
                            "last_name": user.last_name,
                        }
                    )
        except IntegrityError:
            messages.error(
                request,
                "Import se nepodařilo dokončit, protože některý účet mezitím vznikl. "
                "Nahrajte CSV znovu pro aktuální kontrolu.",
            )
            return redirect("create_swimmer")

        request.session.pop(session_key, None)
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(("uzivatelske_jmeno", "docasne_heslo", "jmeno", "prijmeni"))
        for credential in credentials:
            writer.writerow(
                (
                    credential["username"],
                    credential["password"],
                    _spreadsheet_safe(credential["first_name"]),
                    _spreadsheet_safe(credential["last_name"]),
                )
            )

        response = HttpResponse(
            "\ufeff" + output.getvalue(),
            content_type="text/csv; charset=utf-8",
        )
        response["Content-Disposition"] = (
            'attachment; filename="plavci-pristupove-udaje.csv"'
        )
        response["Cache-Control"] = "no-store"
        return response

    if action == "create_one" and form.is_valid():
        with transaction.atomic():
            user = form.save(commit=False)
            user.save()
            ProfilUctu.objects.create(
                uzivatel=user,
                vytvoril_uzivatel=request.user,
                vyzaduje_zmenu_hesla=True,
            )
            plavec = Plavec.objects.create(
                uzivatel=user,
                pohlavi=form.cleaned_data["pohlavi"],
                rok_narozeni=form.cleaned_data["rok_narozeni"],
            )
            ClenstviKlubu.objects.create(
                klub=form.cleaned_data["klub"],
                plavec=plavec,
                vytvoril_trener=trener,
                stav=StavClenstvi.AKTIVNI,
                zacatek_clenstvi=timezone.localdate(),
            )

        messages.success(
            request,
            f"Účet plavce {user.get_full_name()} byl vytvořen. "
            "Předejte mu uživatelské jméno a dočasné heslo bezpečným způsobem.",
        )
        return redirect("create_swimmer")

    preview = request.session.get(session_key)
    if preview and timezone.now().timestamp() - preview.get("created_at", 0) > 900:
        request.session.pop(session_key, None)
        preview = None
    if preview and preview.get("user_id") == request.user.pk:
        preview["club"] = active_clubs.filter(pk=preview.get("club_id")).first()
        preview["valid_count"] = len(preview.get("rows", []))
        preview["invalid_count"] = len(
            {error["row"] for error in preview.get("errors", [])}
        )
    else:
        preview = None
    return render_page(preview)


def _spreadsheet_safe(value):
    if value.startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


@login_required(login_url="login")
def change_password(request):
    form = PasswordChangeForm(
        user=request.user,
        data=request.POST or None,
    )
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        ProfilUctu.objects.filter(uzivatel=user).update(
            vyzaduje_zmenu_hesla=False,
            upraveno=timezone.now(),
        )
        messages.success(request, "Heslo bylo změněno.")
        return redirect("profile")

    return render(request, "zavody/change_password.html", {"form": form})


def registration_closed(request):
    messages.info(
        request,
        "Veřejná registrace není povolena. Účet vám vytvoří administrátor nebo trenér klubu.",
    )
    return redirect("login")


@login_required(login_url="login")
@user_passes_test(lambda user: user.is_superuser, login_url="profile")
def admin_management(request):
    form_classes = {
        "create_club": VytvoritKlubForm,
        "create_trainer": VytvoritTreneraForm,
        "assign_trainer": PriraditTreneraForm,
    }

    if request.method == "POST":
        action = request.POST.get("action")
        form_class = form_classes.get(action)
        if form_class is None:
            messages.error(request, "Neznámá administrátorská akce.")
            return redirect("admin_management")

        form = form_class(request.POST)
        if form.is_valid():
            if action == "create_club":
                club = form.save(creator=request.user)
                messages.success(request, f"Klub {club.nazev} byl vytvořen.")
            elif action == "create_trainer":
                trainer = form.save(creator=request.user)
                messages.success(
                    request,
                    f"Účet trenéra {trainer} byl vytvořen. "
                    "Předejte mu uživatelské jméno a dočasné heslo bezpečným způsobem.",
                )
            else:
                assignment = form.save(assigned_by=request.user)
                messages.success(
                    request,
                    f"Trenér {assignment.trener} byl přiřazen ke klubu {assignment.klub}.",
                )
            return redirect("admin_management")

        forms = {
            key: form if key == action else form_type()
            for key, form_type in form_classes.items()
        }
    else:
        forms = {key: form_type() for key, form_type in form_classes.items()}

    clubs = Klub.objects.select_related("mesto__stat").order_by("nazev")
    assignments = (
        TreneriKlubu.objects.filter(je_aktivni=True, konec_pusobeni__isnull=True)
        .select_related("trener__uzivatel", "klub")
        .order_by("klub__nazev", "trener__uzivatel__last_name")
    )
    return render(
        request,
        "zavody/admin_management.html",
        {
            "club_form": forms["create_club"],
            "trainer_form": forms["create_trainer"],
            "assignment_form": forms["assign_trainer"],
            "clubs": clubs,
            "assignments": assignments,
        },
    )
