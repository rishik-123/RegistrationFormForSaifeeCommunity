import { AlertCircle, Lock, LogIn } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { adminLogin } from "../api/client";

export const ADMIN_TOKEN_KEY = "mhm_admin_token";
export const ADMIN_USER_KEY = "mhm_admin_user";

export function AdminLoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await adminLogin(username.trim(), password);
      sessionStorage.setItem(ADMIN_TOKEN_KEY, res.access_token);
      sessionStorage.setItem(ADMIN_USER_KEY, res.username);
      navigate("/admin/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid administrator credentials.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="page-section">
      <div className="container" style={{ maxWidth: "480px" }}>
        <div className="card">
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "0.5rem" }}>
            <div className="brand-emblem" style={{ width: "38px", height: "38px" }}>
              <Lock size={18} />
            </div>
            <h1 style={{ fontSize: "2rem", marginBottom: 0 }}>Admin Portal Login</h1>
          </div>
          <p style={{ color: "var(--brown-muted)", marginTop: "0.35rem", marginBottom: "1.5rem" }}>
            Sign in with authorised Maktabat Hamidiyah – Marol administrator credentials to manage
            membership applications and exports.
          </p>

          {error && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: "grid", gap: "1.1rem" }}>
            <div className="form-field">
              <label className="form-label" htmlFor="admin_username">
                ADMINISTRATOR USERNAME *
              </label>
              <input
                id="admin_username"
                className="form-input"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                required
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="admin_password">
                PASSWORD *
              </label>
              <input
                id="admin_password"
                type="password"
                className="form-input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={loading}>
              <LogIn size={17} />
              <span>{loading ? "Signing in..." : "Sign In to Dashboard"}</span>
            </button>
          </form>
        </div>
      </div>
    </section>
  );
}
