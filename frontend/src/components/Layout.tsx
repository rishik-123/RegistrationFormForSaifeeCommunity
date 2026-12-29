import { BookOpen } from "lucide-react";
import { NavLink } from "react-router-dom";
import type { ReactNode } from "react";

export function Layout({ children }: { children: ReactNode }) {
  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="site-header">
        <div className="container header-inner">
          <NavLink to="/" className="brand">
            <div className="brand-emblem" aria-hidden="true">
              <BookOpen size={22} />
            </div>
            <div>
              <div className="brand-title">Maktabat Hamidiyah – Marol</div>
              <div className="brand-subtitle">Membership Enrollment Portal</div>
            </div>
          </NavLink>

          <nav className="nav-links" aria-label="Primary Navigation">
            <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              Home
            </NavLink>
            <NavLink to="/status" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              Application Status
            </NavLink>
            <NavLink to="/receipt-upload" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              Upload Receipt
            </NavLink>
            <NavLink to="/register" className="nav-link cta">
              Apply for Membership
            </NavLink>
          </nav>
        </div>
      </header>

      <main style={{ flex: 1 }}>{children}</main>

      <footer className="site-footer">
        <div
          className="container"
          style={{
            display: "flex",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "0.75rem",
          }}
        >
          <span>Maktabat Hamidiyah – Marol • Community Library Membership Portal</span>
          <span>
            Payments via official iJamaat App / Portal •{" "}
            <NavLink to="/admin/login" style={{ textDecoration: "underline" }}>
              Admin Portal
            </NavLink>
          </span>
        </div>
      </footer>
    </div>
  );
}
