import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, ArrowRight, Eye, EyeOff, Loader2 } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { Button, Card } from "@/components/ui/Primitives";
import { useAuth } from "@/hooks/useAuth";

interface AuthPageProps {
  mode: "login" | "register";
}

export function AuthPage({ mode }: AuthPageProps) {
  const isRegister = mode === "register";
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, login, register } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const from = (location.state as { from?: string } | null)?.from || "/app";

  if (isAuthenticated) {
    return <Navigate to={from} replace />;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (isRegister && fullName.trim().length < 2) {
      setError("Please enter your full name (at least 2 characters).");
      return;
    }
    if (!email.includes("@") || !email.includes(".")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < (isRegister ? 8 : 1)) {
      setError(
        isRegister ? "Password must be at least 8 characters." : "Please enter your password."
      );
      return;
    }
    if (new TextEncoder().encode(password).length > 72) {
      setError("Password cannot exceed 72 UTF-8 bytes.");
      return;
    }
    if (isRegister && password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      if (isRegister) {
        await register(fullName, email, password);
      } else {
        await login(email, password);
      }
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#09090B] px-4 py-12">
      <Link to="/" className="mb-8">
        <BrandLogo />
      </Link>

      <Card className="w-full max-w-md p-6 md:p-7">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight text-[#FAFAFA]">
            {isRegister ? "Create your CYVORA account" : "Sign in to CYVORA"}
          </h1>
          <p className="text-xs text-[#A1A1AA]">
            {isRegister
              ? "Register with a secure PostgreSQL-backed account to save your scans and settings."
              : "Access your private scam detection workspace and persisted scan history."}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4" noValidate>
          {isRegister && (
            <div className="space-y-1.5">
              <label htmlFor="auth-name" className="text-xs font-medium text-[#FAFAFA]">
                Full name
              </label>
              <input
                id="auth-name"
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Priya Sharma"
                className="h-10 w-full rounded-lg border border-[#27272A] bg-[#111114] px-3 text-sm text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
              />
            </div>
          )}

          <div className="space-y-1.5">
            <label htmlFor="auth-email" className="text-xs font-medium text-[#FAFAFA]">
              Email address
            </label>
            <input
              id="auth-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="h-10 w-full rounded-lg border border-[#27272A] bg-[#111114] px-3 text-sm text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="auth-password" className="text-xs font-medium text-[#FAFAFA]">
              Password
            </label>
            <div className="relative">
              <input
                id="auth-password"
                type={showPassword ? "text" : "password"}
                autoComplete={isRegister ? "new-password" : "current-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isRegister ? "At least 8 characters" : "Enter your password"}
                className="h-10 w-full rounded-lg border border-[#27272A] bg-[#111114] pl-3 pr-10 text-sm text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#A1A1AA] hover:text-[#FAFAFA]"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {isRegister && (
            <div className="space-y-1.5">
              <label htmlFor="auth-confirm" className="text-xs font-medium text-[#FAFAFA]">
                Confirm password
              </label>
              <input
                id="auth-confirm"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter password"
                className="h-10 w-full rounded-lg border border-[#27272A] bg-[#111114] px-3 text-sm text-[#FAFAFA] placeholder:text-[#71717A] focus:border-[#10B981]/60 focus:outline-none"
              />
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-[#EF4444]/30 bg-[#EF4444]/10 p-3 text-xs text-[#FCA5A5]">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <Button type="submit" size="lg" className="w-full" disabled={submitting}>
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                {isRegister ? "Creating account..." : "Signing in..."}
              </>
            ) : (
              <>
                {isRegister ? "Create Account" : "Sign In"}
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </Button>
        </form>

        <p className="mt-5 text-center text-xs text-[#A1A1AA]">
          {isRegister ? "Already have an account? " : "Need an account? "}
          <Link
            to={isRegister ? "/login" : "/register"}
            className="font-medium text-[#10B981] hover:underline"
          >
            {isRegister ? "Sign in" : "Create one"}
          </Link>
        </p>
      </Card>
    </div>
  );
}
