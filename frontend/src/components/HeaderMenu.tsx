import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  EllipsisVertical,
  LayoutDashboard,
  LogIn,
  LogOut,
  RotateCcw,
  UserPlus,
  UserRound,
} from "lucide-react";
import { useAuth } from "../lib/auth";
import { useTour } from "../lib/intro";

/**
 * Side-of-bar three-dot menu for returning visitors.
 * Login/logout and adding a new account live inside this menu.
 */
export function HeaderMenu() {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const { user, logout } = useAuth();
  const { startTour } = useTour();
  const navigate = useNavigate();

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        toggleRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const close = () => setOpen(false);

  const handleLogout = async () => {
    close();
    await logout();
  };

  const handleAddAccount = async () => {
    close();
    if (user) await logout();
    navigate("/admin/login?add=1");
  };

  const handleReplayIntro = () => {
    close();
    startTour("/");
  };

  return (
    <div className="header-menu" ref={rootRef}>
      <button
        ref={toggleRef}
        type="button"
        className="header-menu-toggle"
        aria-label="More options"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls="public-header-menu"
        onClick={() => setOpen((value) => !value)}
      >
        <EllipsisVertical size={20} aria-hidden="true" />
      </button>

      {open && (
        <div id="public-header-menu" className="header-menu-dropdown" role="menu">
          {user ? (
            <>
              <Link to="/admin" role="menuitem" className="header-menu-item" onClick={close}>
                <LayoutDashboard size={16} aria-hidden="true" /> Admin dashboard
              </Link>
              <Link to="/admin/account" role="menuitem" className="header-menu-item" onClick={close}>
                <UserRound size={16} aria-hidden="true" /> My account
              </Link>
              <button type="button" role="menuitem" className="header-menu-item" onClick={handleAddAccount}>
                <UserPlus size={16} aria-hidden="true" /> Add new account
              </button>
              <button type="button" role="menuitem" className="header-menu-item" onClick={handleLogout}>
                <LogOut size={16} aria-hidden="true" /> Sign out
              </button>
            </>
          ) : (
            <>
              <Link to="/admin/login" role="menuitem" className="header-menu-item" onClick={close}>
                <LogIn size={16} aria-hidden="true" /> Admin sign in
              </Link>
              <button type="button" role="menuitem" className="header-menu-item" onClick={handleAddAccount}>
                <UserPlus size={16} aria-hidden="true" /> Add new account
              </button>
            </>
          )}
          <button type="button" role="menuitem" className="header-menu-item" onClick={handleReplayIntro}>
            <RotateCcw size={16} aria-hidden="true" /> Replay intro
          </button>
        </div>
      )}
    </div>
  );
}
