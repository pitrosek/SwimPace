from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import ListView, DetailView
from django.db import transaction
from django.db.models import Count, Q
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Prefetch
from django.utils import timezone

from .forms import (
    PriraditTreneraForm,
    VytvoritKlubForm,
    VytvoritPlavceForm,
    VytvoritTreneraForm,
)
from .models import (
    ClenstviKlubu,
    Disciplina,
    DisciplinyZavodu,
    Klub,
    Plavec,
    ProfilUctu,
    StavClenstvi,
    Stat,
    Trener,
    TreneriKlubu,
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
    return redirect("profile")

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
            return redirect("profile")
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
    profile_clubs = (
        Klub.objects.filter(
            Q(
                clenstvi__plavec__uzivatel=request.user,
                clenstvi__stav=StavClenstvi.AKTIVNI,
            )
            | Q(
                působeni_treneru__trener__uzivatel=request.user,
                působeni_treneru__je_aktivni=True,
                působeni_treneru__konec_pusobeni__isnull=True,
            ),
            je_aktivni=True,
        )
        .select_related("mesto__stat")
        .prefetch_related(
            Prefetch(
                "clenstvi",
                queryset=ClenstviKlubu.objects.filter(
                    stav=StavClenstvi.AKTIVNI,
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
                    konec_pusobeni__isnull=True,
                    klub__je_aktivni=True,
                ).values("klub_id"),
                stav=StavClenstvi.AKTIVNI,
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

    active_assignments = TreneriKlubu.objects.filter(
        trener__uzivatel=request.user,
        je_aktivni=True,
        konec_pusobeni__isnull=True,
        klub__je_aktivni=True,
    )
    clubs = (
        Klub.objects.filter(pk__in=active_assignments.values("klub_id"))
        .select_related("mesto__stat")
        .annotate(
            active_swimmer_count=Count(
                "clenstvi",
                filter=Q(clenstvi__stav=StavClenstvi.AKTIVNI),
                distinct=True,
            )
        )
        .order_by("nazev")
    )
    return render(
        request,
        "zavody/coach_dashboard.html",
        {
            "clubs": clubs,
            "active_club_count": clubs.count(),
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

    active_club_ids = TreneriKlubu.objects.filter(
        trener=trener,
        je_aktivni=True,
        konec_pusobeni__isnull=True,
        klub__je_aktivni=True,
    ).values("klub_id")
    active_clubs = Klub.objects.filter(pk__in=active_club_ids)
    if not active_clubs.exists():
        messages.error(request, "Nemáte žádný aktivní klub, ve kterém můžete vytvořit plavce.")
        return redirect("profile")

    form = VytvoritPlavceForm(
        request.POST or None,
        trener=trener,
    )
    if request.method == "POST" and form.is_valid():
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

    return render(request, "zavody/create_swimmer.html", {"form": form})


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
