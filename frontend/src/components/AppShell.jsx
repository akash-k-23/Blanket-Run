import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Flame,
  LogOut,
  Menu,
  ShieldCheck,
  UserCheck,
  Building2,
  X,
  LogIn,
  UserPlus,
  MapPin,
  Package,
  ClipboardList,
  Snowflake,
  CloudSnow,
  Inbox,
  Scale,
  BookOpenCheck,
  ClockAlert,
} from "lucide-react";
import { useAuth } from "../features/identity/AuthContext";
import { getHomePathForRole, getInitials, getRoleLabel } from "../utils/format";
import { Badge } from "./Badge";
import { Button } from "./Button";

function getNavItems(role) {
  if (role === "DONOR") {
    return [
      { to: "/donor/profile", label: "Profile", icon: UserCheck },
      { to: "/donor/needs-board", label: "Needs Board", icon: Flame },
      { to: "/donor/collection-points", label: "Points", icon: MapPin },
      { to: "/donor/inventory", label: "Inventory", icon: Package },
      { to: "/donor/reservations", label: "Reservations", icon: ClipboardList },
    ];
  }
  if (role === "SHELTER") {
    return [
      { to: "/shelter/profile", label: "Profile", icon: Building2 },
      { to: "/shelter/requirements", label: "Requests", icon: Snowflake },
      { to: "/shelter/weather", label: "Weather", icon: CloudSnow },
      { to: "/shelter/incoming", label: "Incoming", icon: Inbox },
    ];
  }
  if (role === "ADMIN") {
    return [
      { to: "/admin/verifications", label: "Verify", icon: ShieldCheck },
      { to: "/admin/requests", label: "Requests", icon: Snowflake },
      { to: "/admin/inventory", label: "Inventory", icon: Package },
      { to: "/admin/investigations", label: "Disputes", icon: Scale },
      { to: "/admin/ledger", label: "Ledger", icon: BookOpenCheck },
      { to: "/admin/sla-overdue", label: "SLA", icon: ClockAlert },
    ];
  }
  return [
    { to: "/login", label: "Sign In", icon: LogIn },
    { to: "/register", label: "Register", icon: UserPlus },
  ];
}

export function AppShell({ children }) {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = getNavItems(user?.role);
  const homePath = isAuthenticated ? getHomePathForRole(user?.role) : "/login";

  const handleLogout = () => {
    logout();
    setMobileOpen(false);
    navigate("/login", { replace: true });
  };

  return (
    <div className="app-shell">
      <header className="navbar">
        <div className="container navbar-inner">
          <Link to={homePath} className="brand" onClick={() => setMobileOpen(false)}>
            <span className="brand-mark" aria-hidden="true">
              <Flame size={20} strokeWidth={2} />
            </span>
            <span>
              Blanket Run
              <span className="brand-sub">Warm Chain</span>
            </span>
          </Link>

          <nav className="nav-links" aria-label="Primary navigation">
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
              >
                <Icon size={16} aria-hidden="true" />
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="nav-actions">
            {isAuthenticated && user ? (
              <>
                <div className="nav-user-chip">
                  <span className="nav-avatar" aria-hidden="true">
                    {getInitials(user.full_name)}
                  </span>
                  <span className="font-semibold" style={{ color: "var(--color-charcoal)" }}>
                    {user.full_name}
                  </span>
                  <Badge variant="role" dot={false}>
                    {getRoleLabel(user.role)}
                  </Badge>
                </div>
                <Button variant="ghost" size="sm" onClick={handleLogout}>
                  <LogOut size={15} aria-hidden="true" />
                  Sign out
                </Button>
              </>
            ) : (
              <>
                <Link to="/admin/login" className="nav-link text-xs">
                  Admin sign in
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            className="nav-mobile-toggle"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </header>

      <div className={`mobile-menu${mobileOpen ? " open" : ""}`}>
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
            onClick={() => setMobileOpen(false)}
          >
            <Icon size={16} aria-hidden="true" />
            {label}
          </NavLink>
        ))}
        {isAuthenticated && user ? (
          <>
            <div
              style={{
                borderTop: "1px solid var(--color-border)",
                paddingTop: "0.75rem",
                marginTop: "0.25rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "0.75rem",
              }}
            >
              <div>
                <div className="text-sm font-semibold">{user.full_name}</div>
                <div className="text-xs text-muted">{user.email}</div>
              </div>
              <Badge variant="role" dot={false}>
                {getRoleLabel(user.role)}
              </Badge>
            </div>
            <Button variant="secondary" size="sm" fullWidth onClick={handleLogout}>
              <LogOut size={15} aria-hidden="true" />
              Sign out
            </Button>
          </>
        ) : (
          <Link
            to="/admin/login"
            className="nav-link"
            onClick={() => setMobileOpen(false)}
          >
            <ShieldCheck size={16} aria-hidden="true" />
            Admin sign in
          </Link>
        )}
      </div>

      <main className="app-main">
        <div className="container">{children}</div>
      </main>

      <footer className="app-footer">
        <div className="container footer-inner">
          <span>Blanket Run — Warm Chain · Identity & Verification Portal</span>
          <span>Connecting verified donors, winter shelters, and administrators.</span>
        </div>
      </footer>
    </div>
  );
}
