# -*- coding: utf-8 -*-
"""
gui.py — Nova Market "Legendary Edition" dashboard.

A sidebar-navigated, single-window dashboard application (not a plain
tab strip): Dashboard / Customers / Catalog / Checkout / Orders /
Activity / Data. Every button here calls into the model layer through
the design patterns added in models/patterns/:

    - Store()                          -> Singleton
    - ProductFactory / CustomerFactory
      / PaymentFactory / DeliveryFactory
      / DiscountFactory                -> Factory Method
    - OrderBuilder                     -> Builder
    - order.attach(observer)           -> Observer
    - StartProcessingCommand / ...
      + CommandInvoker.undo_last()     -> Command (with real undo)
    - StoreRepository.save/load_into   -> Repository (JSON persistence)
    - PaymentMethod / DeliveryMethod
      / Discount polymorphism          -> Strategy

The GUI itself still contains NO business logic -- it only calls
models and renders the result, exactly like the previous edition.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from models import (
    Store, OrderStatus, ECommerceError,
    PhysicalProduct, DigitalProduct, SubscriptionProduct,
)
from models.patterns import (
    ProductFactory, CustomerFactory, PaymentFactory, DeliveryFactory, DiscountFactory,
    OrderBuilder, ActivityLogObserver, CustomerNotifierObserver,
    StartProcessingCommand, ShipOrderCommand, DeliverOrderCommand, CancelOrderCommand,
    CommandInvoker, StoreRepository,
)

# ------------------------------------------------------------- palette
BG = "#0b1120"
SIDEBAR = "#0a0f1d"
SIDEBAR_HOVER = "#141f38"
SIDEBAR_ACTIVE = "#1b2a4a"
CARD = "#121a2e"
CARD_BORDER = "#1f2c4d"
ACCENT = "#22c55e"
GOLD = "#f59e0b"
BLUE = "#3b82f6"
PURPLE = "#a855f7"
RED = "#ef4444"
TEXT = "#e8ecf3"
MUTED = "#8b96ad"

FONT = "Segoe UI"


def seed_store(store: Store):
    if store.products:
        return store   # already seeded (singleton survives page rebuilds)
    store.add_product(ProductFactory.create("physical", name="Wireless Mouse",
        description="Ergonomic 2.4GHz mouse", base_price=25.00, category="Electronics", stock=40, weight_kg=0.3))
    store.add_product(ProductFactory.create("physical", name="Mechanical Keyboard",
        description="RGB hot-swappable keyboard", base_price=89.99, category="Electronics", stock=15, weight_kg=1.1))
    store.add_product(ProductFactory.create("physical", name="Office Chair",
        description="Ergonomic mesh chair", base_price=249.00, category="Furniture", stock=8, weight_kg=14.5))
    store.add_product(ProductFactory.create("digital", name="Python Mastery (eBook)",
        description="Full Python OOP course book", base_price=19.99, category="Books",
        download_url="https://example.com/dl/py"))
    store.add_product(ProductFactory.create("digital", name="UI Icon Pack",
        description="1000 vector icons", base_price=9.99, category="Design",
        download_url="https://example.com/dl/icons"))
    store.add_product(ProductFactory.create("subscription", name="Cloud Storage Plus",
        description="100GB monthly cloud storage", base_price=4.99, category="Subscriptions",
        duration_months=1, auto_renew=True))
    store.add_product(ProductFactory.create("subscription", name="Music Streaming Pro",
        description="Ad-free music streaming", base_price=9.99, category="Subscriptions",
        duration_months=12, auto_renew=True))
    return store


# ============================================================ TOASTS
class ToastManager:
    """Small, self-dismissing notification popups stacked bottom-right of
    the main window -- replaces blocking messagebox popups for routine
    feedback so the app never interrupts the user's flow."""

    COLORS = {"success": ACCENT, "error": RED, "info": BLUE, "warning": GOLD}
    ICONS = {"success": "OK", "error": "X", "info": "i", "warning": "!"}

    def __init__(self, root: tk.Tk):
        self.root = root
        self._active = []

    def show(self, message: str, kind: str = "info", duration: int = 2800):
        color = self.COLORS.get(kind, BLUE)
        icon = self.ICONS.get(kind, "i")

        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.attributes("-alpha", 0.97)
        except tk.TclError:
            pass

        frame = tk.Frame(win, bg=color, padx=2, pady=2)
        frame.pack(fill="both", expand=True)
        inner = tk.Frame(frame, bg="#111827", padx=14, pady=10)
        inner.pack(fill="both", expand=True)
        tk.Label(inner, text=icon, bg="#111827", fg=color, font=(FONT, 13, "bold")).pack(side="left", padx=(0, 10))
        tk.Label(inner, text=message, bg="#111827", fg="white", font=(FONT, 10),
                 wraplength=300, justify="left").pack(side="left")

        self.root.update_idletasks()
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
        rw, rh = self.root.winfo_width(), self.root.winfo_height()
        stack_offset = sum(t.winfo_height() + 10 for t in self._active if t.winfo_exists())
        x = rx + rw - w - 24
        y = ry + rh - h - 24 - stack_offset
        win.geometry(f"{w}x{h}+{x}+{y}")

        self._active.append(win)

        def dismiss():
            if win.winfo_exists():
                win.destroy()
            if win in self._active:
                self._active.remove(win)

        win.after(duration, dismiss)
        win.bind("<Button-1>", lambda e: dismiss())


# ============================================================ WIDGET HELPERS
def _lighten(hex_color, amount=24):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (min(255, c + amount) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def styled_button(parent, text, command, bg=ACCENT, fg="white", width=None, font_size=10):
    b = tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                  activebackground=_lighten(bg), activeforeground="white",
                  font=(FONT, font_size, "bold"), relief="flat", bd=0,
                  cursor="hand2", padx=14, pady=8)
    if width:
        b.configure(width=width)
    b.bind("<Enter>", lambda e: b.configure(bg=_lighten(bg)))
    b.bind("<Leave>", lambda e: b.configure(bg=bg))
    return b


def card_frame(parent, **kwargs):
    return tk.Frame(parent, bg=CARD, highlightbackground=CARD_BORDER, highlightthickness=1, **kwargs)


def section_title(parent, text, subtitle=None):
    wrap = tk.Frame(parent, bg=BG)
    wrap.pack(fill="x", pady=(0, 16))
    tk.Label(wrap, text=text, bg=BG, fg="white", font=(FONT, 20, "bold")).pack(anchor="w")
    if subtitle:
        tk.Label(wrap, text=subtitle, bg=BG, fg=MUTED, font=(FONT, 10)).pack(anchor="w", pady=(2, 0))
    return wrap


# ============================================================ SIDEBAR
NAV_ITEMS = [
    ("dashboard", "Dashboard"),
    ("customers", "Customers"),
    ("catalog", "Catalog"),
    ("checkout", "Cart & Checkout"),
    ("orders", "Orders / Admin"),
    ("activity", "Live Activity"),
    ("data", "Data (Save/Load)"),
]


class Sidebar(tk.Frame):
    def __init__(self, parent, on_select):
        super().__init__(parent, bg=SIDEBAR, width=210)
        self.pack_propagate(False)
        self._on_select = on_select
        self._buttons = {}
        self._active_key = None

        brand = tk.Frame(self, bg=SIDEBAR)
        brand.pack(fill="x", pady=(22, 26), padx=18)
        tk.Label(brand, text="NOVA MARKET", bg=SIDEBAR, fg="white",
                 font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(brand, text="Legendary Edition", bg=SIDEBAR, fg=ACCENT,
                 font=(FONT, 8, "bold")).pack(anchor="w")

        for key, label in NAV_ITEMS:
            self._buttons[key] = self._make_nav_button(key, label)

        bottom = tk.Frame(self, bg=SIDEBAR)
        bottom.pack(side="bottom", fill="x", pady=16, padx=18)
        tk.Label(bottom, text="Design Patterns Live:", bg=SIDEBAR, fg=MUTED,
                 font=(FONT, 8, "bold")).pack(anchor="w")
        for tag, color in [("Singleton", BLUE), ("Factory", ACCENT), ("Builder", GOLD),
                            ("Observer", PURPLE), ("Command", RED), ("Repository", "#06b6d4")]:
            row = tk.Frame(bottom, bg=SIDEBAR)
            row.pack(anchor="w", pady=1)
            tk.Label(row, text="●", bg=SIDEBAR, fg=color, font=(FONT, 8)).pack(side="left")
            tk.Label(row, text=" " + tag, bg=SIDEBAR, fg=MUTED, font=(FONT, 8)).pack(side="left")

    def _make_nav_button(self, key, label):
        btn = tk.Frame(self, bg=SIDEBAR, cursor="hand2")
        btn.pack(fill="x", padx=10, pady=2)
        bar = tk.Frame(btn, bg=SIDEBAR, width=3)
        bar.pack(side="left", fill="y")
        lbl = tk.Label(btn, text=label, bg=SIDEBAR, fg=MUTED, font=(FONT, 10),
                        anchor="w", padx=14, pady=10)
        lbl.pack(side="left", fill="x", expand=True)

        def enter(e):
            if self._active_key != key:
                btn.configure(bg=SIDEBAR_HOVER); lbl.configure(bg=SIDEBAR_HOVER)

        def leave(e):
            if self._active_key != key:
                btn.configure(bg=SIDEBAR); lbl.configure(bg=SIDEBAR)

        def click(e=None):
            self._on_select(key)

        for w in (btn, lbl):
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
            w.bind("<Button-1>", click)

        btn._bar = bar
        btn._lbl = lbl
        return btn

    def set_active(self, key):
        for k, btn in self._buttons.items():
            active = (k == key)
            bg = SIDEBAR_ACTIVE if active else SIDEBAR
            btn.configure(bg=bg)
            btn._lbl.configure(bg=bg, fg="white" if active else MUTED,
                                font=(FONT, 10, "bold" if active else "normal"))
            btn._bar.configure(bg=ACCENT if active else SIDEBAR)
        self._active_key = key


# ============================================================ MAIN APP
class ECommerceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Nova Market — Legendary Edition (OOP + Design Patterns Demo)")
        self.geometry("1320x820")
        self.configure(bg=BG)
        self.minsize(1150, 700)

        # ---- domain objects, built through the new design patterns ----
        self.store = seed_store(Store("Nova Market"))          # Singleton
        self.activity_log = ActivityLogObserver()               # Observer
        self.notifier = CustomerNotifierObserver()               # Observer
        self.invoker = CommandInvoker()                          # Command
        self.repo = StoreRepository("/tmp/nova_market_snapshot.json")  # Repository

        self.current_customer = None
        self.current_cart_order = None
        self.toasts = ToastManager(self)

        self._style()
        self._build_shell()
        self._update_cart_badge()
        self.show_page("dashboard")

    # -------------------------------------------------------- style
    def _style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TCombobox", padding=4)
        style.configure("Treeview", background="#1b2540", fieldbackground="#1b2540",
                         foreground=TEXT, rowheight=26, font=(FONT, 9), borderwidth=0)
        style.configure("Treeview.Heading", background="#22304f", foreground=TEXT,
                         font=(FONT, 9, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#2563eb")])

    def _build_shell(self):
        self.sidebar = Sidebar(self, self.show_page)
        self.sidebar.pack(side="left", fill="y")

        right = tk.Frame(self, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        topbar = tk.Frame(right, bg=BG, height=54)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)
        self.page_title_label = tk.Label(topbar, text="Dashboard", bg=BG, fg="white", font=(FONT, 13, "bold"))
        self.page_title_label.pack(side="left", padx=24)

        self.customer_badge = tk.Label(topbar, text="No active customer", bg=BG, fg=MUTED, font=(FONT, 10))
        self.customer_badge.pack(side="right", padx=(0, 24))

        # ---- persistent cart indicator, visible on every page ----
        self.cart_badge = tk.Label(topbar, text="Cart: 0 items", bg="#16233f", fg="white",
                                    font=(FONT, 10, "bold"), padx=14, pady=6, cursor="hand2")
        self.cart_badge.pack(side="right", padx=(0, 14))
        self.cart_badge.bind("<Button-1>", lambda e: self.show_page("checkout"))
        self.cart_badge.bind("<Enter>", lambda e: self.cart_badge.configure(bg="#1e3a6a"))
        self.cart_badge.bind("<Leave>", lambda e: self.cart_badge.configure(bg="#16233f"))

        self.content = tk.Frame(right, bg=BG)
        self.content.pack(fill="both", expand=True, padx=24, pady=(4, 20))

        self.pages = {}
        builders = {
            "dashboard": self._build_dashboard_page,
            "customers": self._build_customers_page,
            "catalog": self._build_catalog_page,
            "checkout": self._build_checkout_page,
            "orders": self._build_orders_page,
            "activity": self._build_activity_page,
            "data": self._build_data_page,
        }
        for key, builder in builders.items():
            frame = tk.Frame(self.content, bg=BG)
            frame.place(x=0, y=0, relwidth=1, relheight=1)
            builder(frame)
            self.pages[key] = frame

    def show_page(self, key):
        titles = dict(NAV_ITEMS)
        self.page_title_label.configure(text=titles.get(key, key.title()))
        self.sidebar.set_active(key)
        self.pages[key].tkraise()
        refresh = getattr(self, f"_refresh_{key}", None)
        if refresh:
            refresh()

    def _update_customer_badge(self):
        if self.current_customer:
            c = self.current_customer
            self.customer_badge.configure(
                text=f"Shopping as {c.name}  •  {c.membership_tier()} tier",
                fg=ACCENT)
        else:
            self.customer_badge.configure(text="No active customer", fg=MUTED)

    def _update_cart_badge(self):
        order = self.current_cart_order
        if order is None or not order.items:
            self.cart_badge.configure(text="🛒 Cart: 0 items", fg=MUTED)
            return
        count = sum(item.quantity for item in order.items)
        subtotal = order.subtotal()
        self.cart_badge.configure(text=f"🛒 Cart: {count} item{'s' if count != 1 else ''}  •  ${subtotal:.2f}",
                                   fg="white")


    # ==================================================== DASHBOARD PAGE
    def _build_dashboard_page(self, parent):
        section_title(parent, "Store Dashboard", "Live metrics computed from the Store singleton's data.")

        self.kpi_frame = tk.Frame(parent, bg=BG)
        self.kpi_frame.pack(fill="x", pady=(0, 18))

        lower = tk.Frame(parent, bg=BG)
        lower.pack(fill="both", expand=True)

        chart_card = card_frame(lower)
        chart_card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        tk.Label(chart_card, text="Orders by Status", bg=CARD, fg="white",
                 font=(FONT, 11, "bold")).pack(anchor="w", padx=16, pady=(14, 0))
        self.chart_holder = tk.Frame(chart_card, bg=CARD)
        self.chart_holder.pack(fill="both", expand=True, padx=10, pady=10)

        feed_card = card_frame(lower, width=340)
        feed_card.pack(side="left", fill="y")
        feed_card.pack_propagate(False)
        tk.Label(feed_card, text="Recent Activity", bg=CARD, fg="white",
                 font=(FONT, 11, "bold")).pack(anchor="w", padx=16, pady=(14, 6))
        self.dash_activity_list = tk.Listbox(feed_card, bg="#0e1526", fg=TEXT, bd=0,
                                              highlightthickness=0, font=("Consolas", 9),
                                              selectbackground="#1e3a8a")
        self.dash_activity_list.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _kpi_card(self, parent, label, value, color, icon):
        c = card_frame(parent)
        c.pack(side="left", fill="both", expand=True, padx=6)
        top = tk.Frame(c, bg=CARD)
        top.pack(fill="x", padx=16, pady=(14, 0))
        tk.Label(top, text=icon, bg=CARD, fg=color, font=(FONT, 16, "bold")).pack(side="left")
        tk.Label(c, text=value, bg=CARD, fg="white", font=(FONT, 20, "bold")).pack(anchor="w", padx=16, pady=(6, 0))
        tk.Label(c, text=label, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", padx=16, pady=(0, 14))
        return c

    def _refresh_dashboard(self):
        for w in self.kpi_frame.winfo_children():
            w.destroy()
        orders = self.store.orders
        revenue_statuses = {OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.SHIPPED, OrderStatus.DELIVERED}
        total_revenue = sum(o.calculate_total() for o in orders if o.status in revenue_statuses)
        stock_units = sum(p.stock for p in self.store.products if isinstance(p, PhysicalProduct))

        self._kpi_card(self.kpi_frame, "Total Revenue", f"${total_revenue:,.2f}", ACCENT, "$")
        self._kpi_card(self.kpi_frame, "Orders Placed", str(len(orders)), BLUE, "#")
        self._kpi_card(self.kpi_frame, "Registered Customers", str(len(self.store.customers)), PURPLE, "@")
        self._kpi_card(self.kpi_frame, "Units in Stock", str(stock_units), GOLD, "%")

        self._render_status_chart()

        self.dash_activity_list.delete(0, "end")
        for line in self.activity_log.entries[:12]:
            self.dash_activity_list.insert("end", "  " + line)
        if not self.activity_log.entries:
            self.dash_activity_list.insert("end", "  No activity yet — place an order to see live events.")

    def _render_status_chart(self):
        for w in self.chart_holder.winfo_children():
            w.destroy()

        counts = {s: 0 for s in OrderStatus}
        for o in self.store.orders:
            counts[o.status] += 1

        plt.rcParams.update({
            "text.color": TEXT, "axes.labelcolor": TEXT, "xtick.color": MUTED, "ytick.color": MUTED,
        })
        fig = plt.Figure(figsize=(6.0, 3.6), dpi=100, facecolor=CARD)
        ax = fig.add_subplot(111)
        ax.set_facecolor(CARD)
        labels = [s.name for s in OrderStatus]
        values = [counts[s] for s in OrderStatus]
        colors_list = [ACCENT, BLUE, "#0ea5e9", GOLD, PURPLE, "#10b981", RED, "#f43f5e"]
        bars = ax.bar(labels, values, color=colors_list[:len(labels)])
        ax.set_ylabel("Orders", fontsize=8)
        ax.tick_params(axis="x", labelrotation=35, labelsize=7.5)
        ax.tick_params(axis="y", labelsize=7.5)
        for spine in ax.spines.values():
            spine.set_color("#2b3a5e")
        ax.yaxis.grid(True, color="#22304f", linewidth=0.6)
        ax.set_axisbelow(True)
        max_v = max(values) if any(values) else 1
        for bar, v in zip(bars, values):
            if v > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, v + max_v * 0.02, str(v),
                         ha="center", va="bottom", color=TEXT, fontsize=8)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.chart_holder)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        plt.close(fig)

    # ==================================================== CUSTOMERS PAGE
    def _build_customers_page(self, parent):
        section_title(parent, "Customers", "Registered via CustomerFactory.create(kind, ...) — the Factory Method pattern.")

        body = tk.Frame(parent, bg=BG)
        body.pack(fill="both", expand=True)

        left = card_frame(body, width=340)
        left.pack(side="left", fill="y", padx=(0, 14))
        left.pack_propagate(False)
        inner = tk.Frame(left, bg=CARD, padx=18, pady=18)
        inner.pack(fill="both", expand=True)
        tk.Label(inner, text="Register a Customer", bg=CARD, fg="white", font=(FONT, 12, "bold")).pack(anchor="w", pady=(0, 12))

        self.cust_name = self._field(inner, "Full Name")
        self.cust_email = self._field(inner, "Email")
        self.cust_password = self._field(inner, "Password", show="*")

        tk.Label(inner, text="Membership Type", bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(8, 3))
        self.cust_type = tk.StringVar(value="regular")
        combo = ttk.Combobox(inner, textvariable=self.cust_type, state="readonly",
                              values=CustomerFactory.available_kinds())
        combo.pack(fill="x", pady=(0, 8))
        combo.bind("<<ComboboxSelected>>", lambda e: self._toggle_company_field())

        self.company_wrap = tk.Frame(inner, bg=CARD)
        tk.Label(self.company_wrap, text="Company Name", bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(4, 3))
        self.company_entry = tk.Entry(self.company_wrap, bg="#0e1526", fg=TEXT, insertbackground=TEXT,
                                       relief="flat", highlightthickness=1, highlightbackground=CARD_BORDER)
        self.company_entry.pack(fill="x", ipady=5)

        styled_button(inner, "Register Customer", self._register_customer, bg=ACCENT).pack(fill="x", pady=(16, 4))

        tk.Label(inner, text="Regular: 0% off, paid shipping\nPremium: 10% off, free shipping\n"
                              "Business: 15% off, free shipping ≥ $200",
                 bg=CARD, fg=MUTED, font=(FONT, 8), justify="left").pack(anchor="w", pady=(14, 0))

        right = card_frame(body)
        right.pack(side="left", fill="both", expand=True)
        rinner = tk.Frame(right, bg=CARD, padx=16, pady=16)
        rinner.pack(fill="both", expand=True)
        tk.Label(rinner, text="Select Active Customer", bg=CARD, fg="white", font=(FONT, 12, "bold")).pack(anchor="w", pady=(0, 10))

        self.customer_tree = ttk.Treeview(rinner, columns=("name", "tier", "email", "wallet"), show="headings", height=14)
        for c, w, t in [("name", 170, "Name"), ("tier", 90, "Tier"), ("email", 190, "Email"), ("wallet", 90, "Wallet")]:
            self.customer_tree.heading(c, text=t)
            self.customer_tree.column(c, width=w)
        self.customer_tree.pack(fill="both", expand=True)

        styled_button(rinner, "Use Selected Customer for Shopping", self._activate_selected_customer,
                      bg=BLUE).pack(fill="x", pady=(12, 0))

    def _field(self, parent, label, show=None):
        tk.Label(parent, text=label, bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(6, 3))
        e = tk.Entry(parent, show=show, bg="#0e1526", fg=TEXT, insertbackground=TEXT,
                     relief="flat", highlightthickness=1, highlightbackground=CARD_BORDER)
        e.pack(fill="x", ipady=5)
        return e

    def _toggle_company_field(self):
        if self.cust_type.get() == "business":
            self.company_wrap.pack(fill="x")
        else:
            self.company_wrap.pack_forget()

    def _register_customer(self):
        name = self.cust_name.get().strip()
        email = self.cust_email.get().strip()
        pw = self.cust_password.get().strip()
        if not (name and email and pw):
            self.toasts.show("Please fill name, email and password.", "warning")
            return
        kwargs = dict(name=name, email=email, password=pw)
        if self.cust_type.get() == "business":
            kwargs["company_name"] = self.company_entry.get().strip()
        try:
            # ---- Factory Method pattern: one call, any customer kind ----
            customer = CustomerFactory.create(self.cust_type.get(), **kwargs)
        except ValueError as e:
            self.toasts.show(str(e), "error")
            return
        self.store.register_customer(customer)
        self._refresh_customers()
        self.toasts.show(f"{customer.name} registered as {customer.membership_tier()} customer.", "success")
        for e in (self.cust_name, self.cust_email, self.cust_password):
            e.delete(0, "end")

    def _refresh_customers(self):
        self.customer_tree.delete(*self.customer_tree.get_children())
        for c in self.store.customers:
            self.customer_tree.insert("", "end", iid=str(c.id),
                                       values=(c.name, c.membership_tier(), c.email, f"${c.wallet_balance:.2f}"))

    def _activate_selected_customer(self):
        sel = self.customer_tree.selection()
        if not sel:
            self.toasts.show("Select a customer first.", "warning")
            return
        cid = int(sel[0])
        customer = next((c for c in self.store.customers if c.id == cid), None)
        if not customer:
            return
        self.current_customer = customer
        # ---- Builder pattern: start a fresh order/cart fluently ----
        self.current_cart_order = OrderBuilder(customer).build()
        self.current_cart_order.attach(self.activity_log)     # Observer
        self.current_cart_order.attach(self.notifier)          # Observer
        self._update_customer_badge()
        self._update_cart_badge()
        self._refresh_checkout()
        self.toasts.show(f"Now shopping as {customer.name}. Your cart is ready — add items from the Catalog page.", "success")

    # ==================================================== CATALOG PAGE
    def _build_catalog_page(self, parent):
        section_title(parent, "Product Catalog", "Products created via ProductFactory.create(kind, ...).")

        top = card_frame(parent)
        top.pack(fill="x", pady=(0, 14))
        tinner = tk.Frame(top, bg=CARD, padx=16, pady=14)
        tinner.pack(fill="x")
        tk.Label(tinner, text="Add a New Product (Admin)", bg=CARD, fg="white", font=(FONT, 11, "bold")).grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 10))

        def labeled(col, text):
            tk.Label(tinner, text=text, bg=CARD, fg=MUTED, font=(FONT, 8)).grid(row=1, column=col, sticky="w", padx=4)

        self.p_kind = tk.StringVar(value="physical")
        labeled(0, "Kind")
        ttk.Combobox(tinner, textvariable=self.p_kind, state="readonly",
                     values=ProductFactory.available_kinds(), width=12).grid(row=2, column=0, padx=4)

        def entry(col, width=14):
            e = tk.Entry(tinner, width=width, bg="#0e1526", fg=TEXT, insertbackground=TEXT,
                         relief="flat", highlightthickness=1, highlightbackground=CARD_BORDER)
            e.grid(row=2, column=col, padx=4, ipady=4)
            return e

        labeled(1, "Name"); self.p_name = entry(1, 18)
        labeled(2, "Price"); self.p_price = entry(2, 8)
        labeled(3, "Category"); self.p_category = entry(3, 12)
        labeled(4, "Stock / Months"); self.p_extra = entry(4, 12)
        styled_button(tinner, "Add Product", self._add_product, bg=ACCENT).grid(row=2, column=5, padx=8)

        body = tk.Frame(parent, bg=BG)
        body.pack(fill="both", expand=True)

        mid = card_frame(body)
        mid.pack(side="left", fill="both", expand=True, padx=(0, 14))
        minner = tk.Frame(mid, bg=CARD, padx=16, pady=14)
        minner.pack(fill="both", expand=True)
        tk.Label(minner, text="Catalog", bg=CARD, fg="white", font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 8))

        self.product_tree = ttk.Treeview(minner, columns=("name", "kind", "price", "category", "extra"),
                                          show="headings", height=10)
        for c, w, t in [("name", 200, "Name"), ("kind", 120, "Kind"), ("price", 90, "Price"),
                         ("category", 120, "Category"), ("extra", 220, "Details")]:
            self.product_tree.heading(c, text=t)
            self.product_tree.column(c, width=w)

        # ---- reserve space for the Qty/Add-to-Cart row FIRST, anchored to
        # the bottom, so it can never be squeezed out of view by the table
        # expanding on a shorter window (this was the actual bug) ----
        btns = tk.Frame(minner, bg=CARD)
        btns.pack(side="bottom", fill="x", pady=(10, 0))
        tk.Label(btns, text="Qty:", bg=CARD, fg=MUTED, font=(FONT, 9)).pack(side="left")
        self.add_qty = tk.Spinbox(btns, from_=1, to=99, width=5, bg="#0e1526", fg=TEXT,
                                   relief="flat", highlightthickness=1, highlightbackground=CARD_BORDER)
        self.add_qty.pack(side="left", padx=8)
        styled_button(btns, "Add to Cart", self._add_selected_to_cart, bg=BLUE).pack(side="left")

        self.product_tree.pack(fill="both", expand=True)

        # ---- live mini-cart panel: the visible "shopping cart" system ----
        cart_card = card_frame(body, width=300)
        cart_card.pack(side="left", fill="both")
        cart_card.pack_propagate(False)
        cinner = tk.Frame(cart_card, bg=CARD, padx=16, pady=14)
        cinner.pack(fill="both", expand=True)
        tk.Label(cinner, text="🛒 Your Cart", bg=CARD, fg="white", font=(FONT, 11, "bold")).pack(anchor="w")
        tk.Label(cinner, text="Updates live as you add items.",
                 bg=CARD, fg=MUTED, font=(FONT, 8), justify="left").pack(anchor="w", pady=(2, 10))

        self.mini_cart_list = tk.Listbox(cinner, bg="#0e1526", fg=TEXT, bd=0, highlightthickness=0,
                                          font=(FONT, 9), height=12, selectbackground="#1e3a8a")
        self.mini_cart_list.pack(fill="both", expand=True)

        self.mini_cart_total = tk.Label(cinner, text="Subtotal: $0.00", bg=CARD, fg=ACCENT,
                                         font=(FONT, 11, "bold"))
        self.mini_cart_total.pack(anchor="w", pady=(10, 8))
        styled_button(cinner, "Go to Checkout", lambda: self.show_page("checkout"), bg=ACCENT).pack(fill="x")

    def _refresh_mini_cart(self):
        self.mini_cart_list.delete(0, "end")
        order = self.current_cart_order
        if order is None:
            self.mini_cart_list.insert("end", "  Select a customer to start a cart.")
            self.mini_cart_total.configure(text="Subtotal: $0.00")
            return
        if not order.items:
            self.mini_cart_list.insert("end", "  Cart is empty — add a product ->")
        for item in order.items:
            self.mini_cart_list.insert(
                "end", f"  {item.quantity}x {item.product.name}  (${item.line_total():.2f})")
        self.mini_cart_total.configure(text=f"Subtotal: ${order.subtotal():.2f}")

    def _add_product(self):
        try:
            name = self.p_name.get().strip()
            price = float(self.p_price.get().strip())
            category = self.p_category.get().strip() or "General"
            extra = self.p_extra.get().strip()
            kind = self.p_kind.get()
            kwargs = dict(name=name, description=f"{name} ({kind})", base_price=price, category=category)
            if kind == "physical":
                kwargs["stock"] = int(extra) if extra else 0
                kwargs["weight_kg"] = 1.0
            elif kind == "subscription":
                kwargs["duration_months"] = int(extra) if extra else 1
            # ---- Factory Method pattern again: no if/elif on the caller's side ----
            product = ProductFactory.create(kind, **kwargs)
            self.store.add_product(product)
            self._refresh_catalog()
            for e in (self.p_name, self.p_price, self.p_category, self.p_extra):
                e.delete(0, "end")
            self.toasts.show(f"Added '{product.name}' to the catalog.", "success")
        except ValueError:
            self.toasts.show("Enter a valid price and stock/months (numbers).", "error")

    def _refresh_catalog(self):
        self.product_tree.delete(*self.product_tree.get_children())
        for p in self.store.products:
            if isinstance(p, PhysicalProduct):
                extra = f"Stock: {p.stock}"
            elif isinstance(p, SubscriptionProduct):
                extra = f"{p._duration_months} month(s), auto-renew={p.auto_renew}"
            else:
                extra = "Instant download"
            self.product_tree.insert("", "end", iid=str(p.id),
                                      values=(p.name, p.__class__.__name__, f"${p.base_price:.2f}", p.category, extra))
        self._refresh_mini_cart()

    def _add_selected_to_cart(self):
        if not self.current_customer or not self.current_cart_order:
            self.toasts.show("Select a customer on the Customers page first, then come back here to shop.", "warning", 3600)
            self.show_page("customers")
            return
        sel = self.product_tree.selection()
        if not sel:
            self.toasts.show("Select a product first.", "warning")
            return
        product = self.store.find_product(int(sel[0]))
        qty = int(self.add_qty.get())
        try:
            self.current_cart_order.add_item(product, qty)
            self._refresh_checkout()
            self._refresh_mini_cart()
            self._update_cart_badge()
            self.toasts.show(f"Added {qty}x {product.name} to cart.", "success")
        except ECommerceError as e:
            self.toasts.show(str(e), "error")

    # ==================================================== CHECKOUT PAGE
    def _build_checkout_page(self, parent):
        section_title(parent, "Cart & Checkout",
                      "Delivery/Payment/Discount built via their Factories — pure Strategy objects underneath.")

        body = tk.Frame(parent, bg=BG)
        body.pack(fill="both", expand=True)

        left = card_frame(body)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        linner = tk.Frame(left, bg=CARD, padx=16, pady=14)
        linner.pack(fill="both", expand=True)
        tk.Label(linner, text="Cart Items", bg=CARD, fg="white", font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 8))

        self.cart_tree = ttk.Treeview(linner, columns=("name", "qty", "unit", "total"), show="headings", height=10)
        for c, w, t in [("name", 200, "Product"), ("qty", 60, "Qty"), ("unit", 90, "Unit"), ("total", 90, "Total")]:
            self.cart_tree.heading(c, text=t)
            self.cart_tree.column(c, width=w)
        self.cart_tree.pack(fill="both", expand=True)
        styled_button(linner, "Remove Selected Item", self._remove_cart_item, bg=RED).pack(fill="x", pady=(10, 0))

        right = card_frame(body, width=360)
        right.pack(side="left", fill="both")
        right.pack_propagate(False)
        rinner = tk.Frame(right, bg=CARD, padx=16, pady=14)
        rinner.pack(fill="both", expand=True)
        tk.Label(rinner, text="Checkout", bg=CARD, fg="white", font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 10))

        tk.Label(rinner, text="Delivery Method", bg=CARD, fg=MUTED, font=(FONT, 8)).pack(anchor="w")
        self.delivery_var = tk.StringVar(value="standard")
        ttk.Combobox(rinner, textvariable=self.delivery_var, state="readonly",
                     values=DeliveryFactory.available_kinds()).pack(fill="x", pady=(2, 8))

        tk.Label(rinner, text="Payment Method", bg=CARD, fg=MUTED, font=(FONT, 8)).pack(anchor="w")
        self.payment_var = tk.StringVar(value="credit_card")
        ttk.Combobox(rinner, textvariable=self.payment_var, state="readonly",
                     values=PaymentFactory.available_kinds()).pack(fill="x", pady=(2, 8))

        tk.Label(rinner, text="Promo Code", bg=CARD, fg=MUTED, font=(FONT, 8)).pack(anchor="w")
        self.promo_var = tk.StringVar(value="none")
        ttk.Combobox(rinner, textvariable=self.promo_var, state="readonly",
                     values=["none"] + DiscountFactory.available_kinds()).pack(fill="x", pady=(2, 8))

        styled_button(rinner, "Recalculate", self._refresh_checkout, bg=BLUE).pack(fill="x", pady=(2, 10))

        self.breakdown_box = tk.Text(rinner, height=10, width=30, bg="#0e1526", fg=TEXT, relief="flat",
                                      font=("Consolas", 9), highlightthickness=1, highlightbackground=CARD_BORDER)
        self.breakdown_box.pack(fill="both", expand=True)
        self.breakdown_box.configure(state="disabled")

        styled_button(rinner, "Place Order (Confirm + Pay)", self._place_order, bg=ACCENT).pack(fill="x", pady=(10, 0))

    def _selected_delivery(self):
        return DeliveryFactory.create(self.delivery_var.get())

    def _selected_payment(self):
        kind = self.payment_var.get()
        if kind == "credit_card":
            return PaymentFactory.create(kind, card_number="4111111111111234", expiry="12/29", cvv="123")
        if kind == "bank_transfer":
            return PaymentFactory.create(kind, account_number="00998877", bank_name="Nova Bank")
        return PaymentFactory.create(kind, wallet_id=self.current_customer.email if self.current_customer else "guest@wallet")

    def _selected_promo(self):
        kind = self.promo_var.get()
        if kind == "none":
            return None
        if kind == "percentage":
            return DiscountFactory.create(kind, code="PROMO10", percent=10)
        if kind == "fixed":
            return DiscountFactory.create(kind, code="PROMO15", amount=15)
        if kind == "bogo":
            return DiscountFactory.create(kind, code="BOGO")
        return DiscountFactory.create(kind, code="SUMMER20", season_name="Summer Sale", percent=20, max_amount=50)

    def _remove_cart_item(self):
        if not self.current_cart_order:
            return
        sel = self.cart_tree.selection()
        if not sel:
            return
        self.current_cart_order.remove_item(int(sel[0]))
        self._refresh_checkout()

    def _refresh_checkout(self):
        self.cart_tree.delete(*self.cart_tree.get_children())
        order = self.current_cart_order
        self.breakdown_box.configure(state="normal")
        self.breakdown_box.delete("1.0", "end")
        if order is None:
            self.breakdown_box.insert("end", "Select a customer to start shopping.")
            self.breakdown_box.configure(state="disabled")
            self._update_cart_badge()
            return

        for item in order.items:
            self.cart_tree.insert("", "end", iid=str(item.product.id),
                                   values=(item.product.name, item.quantity, f"${item.unit_price():.2f}", f"${item.line_total():.2f}"))

        order.set_delivery_method(self._selected_delivery())
        order._promo_discounts = []
        promo = self._selected_promo()
        if promo is not None and order.items:
            order.add_promo_discount(promo)

        if order.items:
            b = order.price_breakdown()
            text = (
                f"{'Subtotal':<18}${b['subtotal']:>9.2f}\n"
                f"{'Shipping':<18}${b['shipping']:>9.2f}\n"
                f"{'Tax (7%)':<18}${b['tax']:>9.2f}\n"
                f"{'Customer Discount':<18}-${b['customer_discount']:>8.2f}\n"
                f"{'Promo Discount':<18}-${b['promo_discount']:>8.2f}\n"
                f"{'Extra Charges':<18}${b['additional_charges']:>9.2f}\n"
                f"{'-'*30}\n"
                f"{'FINAL TOTAL':<18}${b['total']:>9.2f}\n"
            )
        else:
            text = "Cart is empty."
        self.breakdown_box.insert("end", text)
        self.breakdown_box.configure(state="disabled")
        self._update_cart_badge()
        self._refresh_mini_cart()

    def _place_order(self):
        order = self.current_cart_order
        if order is None or not order.items:
            self.toasts.show("Add at least one item before placing an order.", "warning")
            return
        order.set_delivery_method(self._selected_delivery())
        order.set_payment_method(self._selected_payment())
        try:
            order.confirm()
            txn = order.pay()
            self.store.register_order(order)
            self.toasts.show(f"Order #{order.id} confirmed & paid — ${order.calculate_total():.2f} ({txn})", "success", 3600)
            self.current_cart_order = OrderBuilder(self.current_customer).build()
            self.current_cart_order.attach(self.activity_log)
            self.current_cart_order.attach(self.notifier)
            self._refresh_checkout()
        except ECommerceError as e:
            self.toasts.show(str(e), "error")

    # ==================================================== ORDERS PAGE
    def _build_orders_page(self, parent):
        section_title(parent, "Orders / Admin",
                      "Lifecycle actions run through Command objects — Undo reverses the last one.")

        body = tk.Frame(parent, bg=BG)
        body.pack(fill="both", expand=True)

        left = card_frame(body)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        linner = tk.Frame(left, bg=CARD, padx=16, pady=14)
        linner.pack(fill="both", expand=True)
        tk.Label(linner, text="All Orders", bg=CARD, fg="white", font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 8))

        self.order_tree = ttk.Treeview(linner, columns=("customer", "status", "total"), show="headings", height=16)
        for c, w, t in [("customer", 150, "Customer"), ("status", 110, "Status"), ("total", 90, "Total")]:
            self.order_tree.heading(c, text=t)
            self.order_tree.column(c, width=w)
        self.order_tree.pack(fill="both", expand=True)
        self.order_tree.bind("<<TreeviewSelect>>", lambda e: self._on_select_order())

        right = card_frame(body, width=380)
        right.pack(side="left", fill="both")
        right.pack_propagate(False)
        rinner = tk.Frame(right, bg=CARD, padx=16, pady=14)
        rinner.pack(fill="both", expand=True)
        tk.Label(rinner, text="Lifecycle Actions (Command Pattern)", bg=CARD, fg="white",
                 font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 10))

        grid = tk.Frame(rinner, bg=CARD)
        grid.pack(fill="x")
        actions = [
            ("Start Processing", lambda: self._run_command(StartProcessingCommand), ACCENT),
            ("Ship", lambda: self._run_command(ShipOrderCommand), BLUE),
            ("Deliver", lambda: self._run_command(DeliverOrderCommand), PURPLE),
            ("Cancel", lambda: self._run_command(CancelOrderCommand), RED),
        ]
        for i, (label, cmd, color) in enumerate(actions):
            b = styled_button(grid, label, cmd, bg=color, font_size=9)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=4, pady=4)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self.undo_btn = styled_button(rinner, "Undo Last Action", self._undo_last_command, bg="#334155")
        self.undo_btn.pack(fill="x", pady=(8, 4))
        styled_button(rinner, "Approve Refund", self._refund_order, bg=GOLD).pack(fill="x", pady=(0, 10))

        tk.Label(rinner, text="Invoice", bg=CARD, fg="white", font=(FONT, 11, "bold")).pack(anchor="w", pady=(6, 4))
        self.invoice_box = tk.Text(rinner, height=15, bg="#0e1526", fg=TEXT, relief="flat",
                                    font=("Consolas", 9), highlightthickness=1, highlightbackground=CARD_BORDER)
        self.invoice_box.pack(fill="both", expand=True)
        self.invoice_box.configure(state="disabled")

    def _refresh_orders(self):
        previously_selected = self.order_tree.selection()
        self.order_tree.delete(*self.order_tree.get_children())
        for o in self.store.orders:
            self.order_tree.insert("", "end", iid=str(o.id),
                                    values=(o.customer.name, o.status.name, f"${o.calculate_total():.2f}"))
        # re-inserting clears the selection, so restore it when the same
        # order id still exists (keeps the invoice/action panel in sync)
        if previously_selected and self.order_tree.exists(previously_selected[0]):
            self.order_tree.selection_set(previously_selected[0])
        self.undo_btn.configure(text=f"Undo Last Action ({len(self.invoker.history)} in history)")

    def _selected_order(self):
        sel = self.order_tree.selection()
        if not sel:
            return None
        oid = int(sel[0])
        return next((o for o in self.store.orders if o.id == oid), None)

    def _on_select_order(self):
        from models import Invoice
        order = self._selected_order()
        self.invoice_box.configure(state="normal")
        self.invoice_box.delete("1.0", "end")
        if order:
            self.invoice_box.insert("end", Invoice(order).as_text())
            self.invoice_box.insert("end", f"\n\nStatus history: {' -> '.join(s.name for s in order.status_history)}")
        self.invoice_box.configure(state="disabled")

    def _run_command(self, command_cls):
        order = self._selected_order()
        if order is None:
            self.toasts.show("Select an order first.", "warning")
            return
        try:
            # ---- Command pattern: build + run through the invoker ----
            self.invoker.run(command_cls(order))
            self._refresh_orders()
            self._on_select_order()
            self._refresh_catalog()
            self.toasts.show(f"Order #{order.id} -> {order.status.name}", "success")
        except ECommerceError as e:
            self.toasts.show(str(e), "error")

    def _undo_last_command(self):
        cmd = self.invoker.undo_last()
        if cmd is None:
            self.toasts.show("Nothing to undo.", "info")
            return
        self._refresh_orders()
        self._on_select_order()
        self.toasts.show(f"Undone: {cmd.label()}", "info")

    def _refund_order(self):
        from models import Refund
        order = self._selected_order()
        if order is None:
            self.toasts.show("Select an order first.", "warning")
            return
        try:
            refund = Refund(order, "Customer requested refund")
            refund.approve()
            self.toasts.show(f"Refund #{refund.id} approved for ${refund.amount:.2f}.", "success")
            self._refresh_orders()
            self._on_select_order()
        except ECommerceError as e:
            self.toasts.show(str(e), "error")

    # ==================================================== ACTIVITY PAGE
    def _build_activity_page(self, parent):
        section_title(parent, "Live Activity Feed",
                      "Every order status change is pushed here by the Observer pattern (ActivityLogObserver).")

        body = tk.Frame(parent, bg=BG)
        body.pack(fill="both", expand=True)

        left = card_frame(body)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        linner = tk.Frame(left, bg=CARD, padx=16, pady=14)
        linner.pack(fill="both", expand=True)
        tk.Label(linner, text="Admin Activity Log (ActivityLogObserver)", bg=CARD, fg="white",
                 font=(FONT, 11, "bold")).pack(anchor="w", pady=(0, 8))
        self.activity_listbox = tk.Listbox(linner, bg="#0e1526", fg=TEXT, bd=0, highlightthickness=0,
                                            font=("Consolas", 9), selectbackground="#1e3a8a")
        self.activity_listbox.pack(fill="both", expand=True)

        right = card_frame(body, width=380)
        right.pack(side="left", fill="both")
        right.pack_propagate(False)
        rinner = tk.Frame(right, bg=CARD, padx=16, pady=14)
        rinner.pack(fill="both", expand=True)
        tk.Label(rinner, text="Customer Notifications (CustomerNotifierObserver)", bg=CARD, fg="white",
                 font=(FONT, 11, "bold"), wraplength=340, justify="left").pack(anchor="w", pady=(0, 8))
        self.notify_listbox = tk.Listbox(rinner, bg="#0e1526", fg=TEXT, bd=0, highlightthickness=0,
                                          font=("Consolas", 9), selectbackground="#1e3a8a")
        self.notify_listbox.pack(fill="both", expand=True)

    def _refresh_activity(self):
        self.activity_listbox.delete(0, "end")
        for line in self.activity_log.entries:
            self.activity_listbox.insert("end", "  " + line)
        if not self.activity_log.entries:
            self.activity_listbox.insert("end", "  No events yet.")

        self.notify_listbox.delete(0, "end")
        for oid, msg in reversed(self.notifier.sent_messages):
            self.notify_listbox.insert("end", f"  #{oid}: {msg}")
        if not self.notifier.sent_messages:
            self.notify_listbox.insert("end", "  No notifications sent yet.")

    # ==================================================== DATA PAGE
    def _build_data_page(self, parent):
        section_title(parent, "Data — Repository Pattern",
                      "StoreRepository serializes the catalog & customers to JSON and back, independent of the domain classes.")

        card = card_frame(parent)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=CARD, padx=20, pady=20)
        inner.pack(fill="x")

        tk.Label(inner, text=f"Snapshot file: {self.repo._filepath}", bg=CARD, fg=MUTED,
                 font=("Consolas", 9)).pack(anchor="w", pady=(0, 14))

        row = tk.Frame(inner, bg=CARD)
        row.pack(fill="x")
        styled_button(row, "Save Snapshot Now", self._save_snapshot, bg=ACCENT).pack(side="left", padx=(0, 10))
        styled_button(row, "Load Snapshot Into This Store", self._load_snapshot, bg=BLUE).pack(side="left")

        self.data_status = tk.Text(inner, height=10, bg="#0e1526", fg=TEXT, relief="flat",
                                    font=("Consolas", 9), highlightthickness=1, highlightbackground=CARD_BORDER)
        self.data_status.pack(fill="both", expand=True, pady=(16, 0))
        self.data_status.configure(state="disabled")

    def _refresh_data(self):
        pass

    def _set_data_status(self, text):
        self.data_status.configure(state="normal")
        self.data_status.delete("1.0", "end")
        self.data_status.insert("end", text)
        self.data_status.configure(state="disabled")

    def _save_snapshot(self):
        path = self.repo.save(self.store)
        self._set_data_status(
            f"Saved {len(self.store.products)} products and {len(self.store.customers)} customers to:\n{path}"
        )
        self.toasts.show("Snapshot saved.", "success")

    def _load_snapshot(self):
        try:
            history, saved_at = self.repo.load_into(self.store)
        except FileNotFoundError:
            self.toasts.show("No snapshot file found yet — save one first.", "warning")
            return
        self._refresh_customers()
        self._refresh_catalog()
        lines = [f"Loaded snapshot from {saved_at}.",
                 f"Store now has {len(self.store.products)} products and {len(self.store.customers)} customers.",
                 "", "Order history export (read-only, not restored as live orders):"]
        for h in history:
            lines.append(f"  Order #{h['order_id']} — {h['customer']} — {h['status']} — ${h['total']:.2f}")
        self._set_data_status("\n".join(lines))
        self.toasts.show("Snapshot loaded.", "success")


if __name__ == "__main__":
    app = ECommerceApp()
    app.mainloop()