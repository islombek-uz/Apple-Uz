import json
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import (
    CheckoutForm,
    LoginForm,
    PasswordResetCodeForm,
    PasswordResetRequestForm,
    ProfileAvatarForm,
    RegisterForm,
    VerificationCodeForm,
    VerificationResendForm,
)
from .models import (
    Category,
    Order,
    OrderItem,
    Product,
    get_profile_for_user,
    notify_registration_to_admin,
)

User = get_user_model()

CODE_PURPOSE_REGISTER = "register"
CODE_PURPOSE_PASSWORD = "password_reset"


class CodeRateLimited(Exception):
    pass


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def _rate_limited(key, limit, window_seconds):
    count = cache.get(key, 0)
    if count >= limit:
        return True
    cache.set(key, count + 1, window_seconds)
    return False


def _enforce_code_send_limit(request, recipient):
    email_key = f"code-email:{recipient.strip().casefold()}"
    ip_key = f"code-ip:{_client_ip(request)}"
    if _rate_limited(email_key, 1, 60) or _rate_limited(ip_key, 5, 3600):
        raise CodeRateLimited()


def _send_code_to_email(user, recipient, subject, purpose_label, purpose_key, request=None):
    if request is not None:
        _enforce_code_send_limit(request, recipient)
    profile = get_profile_for_user(user)
    activation_code = str(secrets.randbelow(900000) + 100000)
    send_mail(
        subject=subject,
        message=(
            f"Salom {user.username}!\n\n"
            f"{purpose_label} uchun kodingiz: {activation_code}\n"
            "Kod 10 daqiqa davomida amal qiladi."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient],
        fail_silently=False,
    )
    profile.set_activation_code(activation_code, purpose_key)
    profile.save(
        update_fields=(
            "activation_code",
            "code_purpose",
            "code_created_at",
            "code_attempts",
        )
    )


def _send_verification_code(user, request=None):
    _send_code_to_email(
        user,
        user.email,
        "Apple Store hisobini tasdiqlash",
        "Hisobni tasdiqlash",
        CODE_PURPOSE_REGISTER,
        request=request,
    )


def _clear_code(profile):
    profile.clear_activation_code()
    profile.save(
        update_fields=(
            "activation_code",
            "code_purpose",
            "code_created_at",
            "code_attempts",
        )
    )


def home(request):
    selected_category = request.GET.get("category", "")
    search_query = request.GET.get("q", "").strip()
    products = Product.objects.select_related("category")
    if selected_category:
        products = products.filter(category__slug=selected_category)
    if search_query:
        products = products.filter(name__icontains=search_query)
    products = list(products)
    hero_product = next(
        (product for product in products if product.slug == "iphone-17-pro"),
        products[0] if products else None,
    )
    return render(
        request,
        "store/storefront.html",
        {
            "products": products,
            "categories": Category.objects.all(),
            "selected_category": selected_category,
            "search_query": search_query,
            "hero_product": hero_product,
        },
    )


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("category"), slug=slug
    )
    return render(request, "store/product_detail.html", {"product": product})


def register_page(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        try:
            _send_verification_code(user, request=request)
        except CodeRateLimited:
            user.delete()
            messages.error(
                request,
                "Kod yuborish limiti tugadi. Bir daqiqadan so‘ng qayta urinib ko‘ring.",
            )
        except Exception:
            user.delete()
            messages.error(
                request,
                "Tasdiqlash xatini yuborib bo‘lmadi. Email sozlamalarini tekshirib, qayta urinib ko‘ring.",
            )
        else:
            notify_registration_to_admin(user, source="site")
            request.session["verify_email"] = user.email
            messages.info(request, "Email manzilingizga tasdiqlash kodi yuborildi.")
            return redirect("verify_code")

    return render(request, "store/register.html", {"form": form})


def verify_code_page(request):
    email = request.session.get("verify_email")
    if not email:
        return redirect("register")

    user = User.objects.filter(email__iexact=email, is_active=False).first()
    if user is None:
        request.session.pop("verify_email", None)
        return redirect("register")

    profile = get_profile_for_user(user)
    form = VerificationCodeForm(request.POST or None)

    if request.method == "POST" and request.POST.get("action") == "resend":
        try:
            _send_verification_code(user, request=request)
        except CodeRateLimited:
            messages.error(
                request,
                "Yangi kodni hozircha yuborib bo‘lmaydi. Biroz kutib, qayta urinib ko‘ring.",
            )
        except Exception:
            messages.error(request, "Yangi kod yuborilmadi. Email sozlamalarini tekshiring.")
        else:
            messages.success(request, "Yangi tasdiqlash kodi yuborildi.")
        form = VerificationCodeForm()
    elif request.method == "POST" and form.is_valid():
        if profile.code_attempts >= profile.MAX_CODE_ATTEMPTS:
            messages.error(request, "Urinishlar limiti tugadi. Yangi kod yuboring.")
        elif not profile.is_code_valid():
            messages.error(request, "Kod muddati tugagan. Yangi kod yuboring.")
        elif profile.check_activation_code(
            form.cleaned_data["code"], CODE_PURPOSE_REGISTER
        ):
            user.is_active = True
            user.save(update_fields=("is_active",))
            _clear_code(profile)
            request.session.pop("verify_email", None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "Hisobingiz faollashtirildi. Xush kelibsiz!")
            return redirect("home")
        else:
            profile.code_attempts += 1
            profile.save(update_fields=("code_attempts",))
            if profile.code_attempts >= profile.MAX_CODE_ATTEMPTS:
                messages.error(request, "Urinishlar limiti tugadi. Yangi kod yuboring.")
            else:
                messages.error(request, "Tasdiqlash kodi noto‘g‘ri.")

    return render(
        request,
        "store/verify_code.html",
        {
            "form": form,
            "email": email,
        },
    )


def resend_verification_page(request):
    form = VerificationResendForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip()
        user = User.objects.filter(email__iexact=email, is_active=False).first()
        if user is not None:
            try:
                _send_verification_code(user, request=request)
            except CodeRateLimited:
                messages.error(
                    request,
                    "Kod yuborish limiti tugadi. Biroz kutib, qayta urinib ko‘ring.",
                )
            except Exception:
                messages.error(
                    request,
                    "Kod yuborilmadi. Email server sozlamalarini tekshiring.",
                )
            else:
                request.session["verify_email"] = user.email
                messages.success(request, "Yangi tasdiqlash kodi yuborildi.")
                return redirect("verify_code")
        else:
            messages.info(
                request,
                "Agar hisob tasdiqlanmagan bo‘lsa, yangi kod yuboriladi.",
            )
    return render(
        request,
        "store/resend_verification.html",
        {
            "form": form,
            "email_uses_console": (
                settings.EMAIL_BACKEND
                == "django.core.mail.backends.console.EmailBackend"
            ),
        },
    )


def password_reset_request_page(request):
    if request.method == "POST":
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"].strip()
            request.session["password_reset_email"] = email
            user = User.objects.filter(email__iexact=email, is_active=True).first()
            if user is not None:
                try:
                    _send_code_to_email(
                        user,
                        user.email,
                        "Apple Store parolni tiklash",
                        "Parolni tiklash",
                        CODE_PURPOSE_PASSWORD,
                        request=request,
                    )
                except Exception:
                    pass
            messages.info(
                request,
                "Agar bu email hisobga bog‘langan bo‘lsa, tasdiqlash kodi yuboriladi.",
            )
            return redirect("password_reset_verify")
    else:
        form = PasswordResetRequestForm()
    return render(
        request,
        "store/password_reset_request.html",
        {
            "form": form,
            "email_uses_console": (
                settings.EMAIL_BACKEND
                == "django.core.mail.backends.console.EmailBackend"
            ),
        },
    )


def password_reset_verify_page(request):
    email = request.session.get("password_reset_email")
    if not email:
        return redirect("password_reset_request")

    user = User.objects.filter(email__iexact=email, is_active=True).first()
    profile = get_profile_for_user(user) if user is not None else None
    form = PasswordResetCodeForm(request.POST or None, user=user)

    if request.method == "POST" and request.POST.get("action") == "resend":
        if user is not None:
            try:
                _send_code_to_email(
                    user,
                    user.email,
                    "Apple Store parolni tiklash",
                    "Parolni tiklash",
                    CODE_PURPOSE_PASSWORD,
                    request=request,
                )
            except Exception:
                pass
        messages.info(
            request,
            "Agar bu email hisobga bog‘langan bo‘lsa, yangi kod yuboriladi.",
        )
        form = PasswordResetCodeForm(user=user)
    elif request.method == "POST" and form.is_valid():
        if (
            user is None
            or profile is None
            or profile.code_attempts >= profile.MAX_CODE_ATTEMPTS
            or not profile.is_code_valid()
            or not profile.check_activation_code(
                form.cleaned_data["code"], CODE_PURPOSE_PASSWORD
            )
        ):
            if profile is not None and profile.code_attempts < profile.MAX_CODE_ATTEMPTS:
                profile.code_attempts += 1
                profile.save(update_fields=("code_attempts",))
            messages.error(request, "Tasdiqlash kodi noto‘g‘ri yoki muddati tugagan.")
        else:
            user.set_password(form.cleaned_data["new_password1"])
            user.save(update_fields=("password",))
            _clear_code(profile)
            request.session.pop("password_reset_email", None)
            messages.success(request, "Parolingiz yangilandi. Yangi parol bilan kiring.")
            return redirect("login")

    return render(
        request,
        "store/password_reset_verify.html",
        {"form": form, "email": email},
    )


@login_required(login_url="login")
def profile_page(request):
    profile = get_profile_for_user(request.user)
    if request.method == "POST":
        form = ProfileAvatarForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Hisob ma’lumotlari saqlandi.")
            return redirect("profile")
    else:
        form = ProfileAvatarForm(instance=profile)

    orders = list(
        request.user.orders.select_related("user").prefetch_related("items").all()
    )
    total_spent = sum(
        order.total_price for order in orders if order.status != "cancelled"
    )
    return render(
        request,
        "store/profile.html",
        {
            "form": form,
            "profile": profile,
            "orders": orders,
            "orders_count": len(orders),
            "total_spent_display": f"{total_spent:,}".replace(",", " "),
            "last_order_date": orders[0].created_at if orders else None,
        },
    )


def login_page(request):
    if request.user.is_authenticated:
        return redirect("home")

    login_key = f"login-ip:{_client_ip(request)}"
    if request.method == "POST" and _rate_limited(login_key, 20, 900):
        form = LoginForm(request, data=request.POST)
        messages.error(
            request,
            "Kirish urinishlari limiti tugadi. 15 daqiqadan so‘ng qayta urinib ko‘ring.",
        )
        return render(request, "store/login.html", {"form": form}, status=429)

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        messages.success(request, "Hisobingizga muvaffaqiyatli kirdingiz.")
        return redirect("home")
    return render(request, "store/login.html", {"form": form})


def social_login_start(request, provider):
    providers = {
        "google": ("Google", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"),
        "telegram": ("Telegram", "TELEGRAM_BOT_ID", "TELEGRAM_BOT_TOKEN"),
    }
    if provider not in providers:
        return redirect("login")

    provider_name, client_id_env, secret_env = providers[provider]
    app = settings.SOCIALACCOUNT_PROVIDERS[provider]["APP"]
    if not app["client_id"] or not app["secret"]:
        return render(
            request,
            "store/social_setup_required.html",
            {
                "provider_name": provider_name,
                "client_id_env": client_id_env,
                "secret_env": secret_env,
                "callback_url": request.build_absolute_uri(
                    reverse(f"{provider}_callback")
                ),
            },
        )

    return redirect(f"{reverse(f'{provider}_login')}?process=login")


def cart_page(request):
    initial = {}
    if request.user.is_authenticated:
        profile = get_profile_for_user(request.user)
        initial = {
            "first_name": profile.first_name or request.user.first_name,
            "last_name": profile.last_name or request.user.last_name,
            "email": request.user.email,
            "phone": profile.phone,
        }
    form = CheckoutForm(initial=initial)
    clear_cart = request.session.pop("clear_cart_after_order", False)
    return render(
        request,
        "store/cart.html",
        {
            "form": form,
            "clear_cart": clear_cart,
            "cart_catalog": list(
                Product.objects.values("id", "name", "price")
            ),
        },
    )


def checkout_page(request):
    if request.method != "POST":
        return redirect("cart")

    form = CheckoutForm(request.POST)
    raw_items = request.POST.get("cart_items", "")
    try:
        submitted_items = json.loads(raw_items)
    except (TypeError, ValueError):
        submitted_items = None

    quantities = {}
    valid_items = False
    if isinstance(submitted_items, list) and 0 < len(submitted_items) <= 50:
        valid_items = True
        for item in submitted_items:
            if not isinstance(item, dict):
                valid_items = False
                break
            product_id = item.get("id")
            quantity = item.get("quantity")
            if (
                not isinstance(product_id, int)
                or isinstance(product_id, bool)
                or not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or not 1 <= quantity <= 99
            ):
                valid_items = False
                break
            quantities[product_id] = quantities.get(product_id, 0) + quantity
            if quantities[product_id] > 99:
                valid_items = False
                break

    products = list(Product.objects.filter(pk__in=quantities)) if valid_items else []
    if not valid_items or len(products) != len(quantities) or not form.is_valid():
        if not valid_items or len(products) != len(quantities):
            messages.error(request, "Savat ma’lumotlari noto‘g‘ri yoki mahsulot endi mavjud emas.")
        return render(
            request,
            "store/cart.html",
            {
                "form": form,
                "clear_cart": False,
                "cart_catalog": list(
                    Product.objects.values("id", "name", "price")
                ),
            },
            status=400,
        )

    products_by_id = {product.pk: product for product in products}
    total_price = sum(
        products_by_id[product_id].price * quantity
        for product_id, quantity in quantities.items()
    )
    order_data = form.cleaned_data
    with transaction.atomic():
        order = Order.objects.create(
            user=request.user if request.user.is_authenticated else None,
            first_name=order_data["first_name"],
            last_name=order_data["last_name"],
            email=order_data["email"],
            phone=order_data["phone"],
            address=order_data["address"],
            payment_method=order_data["payment_method"],
            total_price=total_price,
            notes=order_data["notes"],
        )
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=products_by_id[product_id],
                    product_name=products_by_id[product_id].name,
                    product_price=products_by_id[product_id].price,
                    quantity=quantity,
                )
                for product_id, quantity in quantities.items()
            ]
        )

    request.session["clear_cart_after_order"] = True
    messages.success(request, f"Buyurtma #{order.pk} saqlandi. To‘lov demo rejimida simulyatsiya qilindi.")
    return redirect("cart")


@require_POST
def logout_page(request):
    logout(request)
    messages.info(request, "Hisobingizdan chiqdingiz.")
    return redirect("home")
