import React from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Sparkles,
  LayoutDashboard,
  PenTool,
  History,
  ClipboardCheck,
  LogOut,
  UserCheck,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const Navbar = () => {
  const { user, isAuthenticated, isAdmin, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <nav className="navbar">
      <Link to={isAuthenticated ? '/dashboard' : '/'} className="nav-brand">
        <div className="brand-icon">
          <Sparkles size={20} />
        </div>
        <span>EmoSense AI</span>
      </Link>

      <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
        {isAuthenticated ? (
          <>
            <ul className="nav-links">
              <li>
                <NavLink to="/dashboard" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <LayoutDashboard size={16} /> Dashboard
                  </span>
                </NavLink>
              </li>
              <li>
                <NavLink to="/analyze" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <PenTool size={16} /> Analyze Text
                  </span>
                </NavLink>
              </li>
              <li>
                <NavLink to="/history" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <History size={16} /> History
                  </span>
                </NavLink>
              </li>
              <li>
                <NavLink to="/pilot-evaluation" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <ClipboardCheck size={16} /> Pilot feedback
                  </span>
                </NavLink>
              </li>
              {isAdmin && (
                <li>
                  <NavLink to="/admin" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                      <ShieldCheck size={16} /> Admin
                    </span>
                  </NavLink>
                </li>
              )}
            </ul>

            <div className="nav-user">
              <div className="user-pill" title={user?.email}>
                <UserCheck size={15} />
                <span>{user?.name || 'User'}</span>
              </div>
              <button onClick={handleLogout} className="btn-outline" style={{ padding: '0.4rem 0.9rem', fontSize: '0.85rem' }} title="Log out">
                <LogOut size={15} />
                <span>Logout</span>
              </button>
            </div>
          </>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <Link to="/login" className="btn-outline" style={{ padding: '0.5rem 1.2rem', fontSize: '0.9rem' }}>
              Login
            </Link>
            <Link to="/register" className="btn-primary" style={{ padding: '0.5rem 1.4rem', fontSize: '0.9rem' }}>
              Get Started
            </Link>
          </div>
        )}
      </div>
    </nav>
  );
};

export default Navbar;
