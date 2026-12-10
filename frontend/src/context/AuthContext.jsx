import React, { createContext, useContext, useState, useEffect } from 'react';
import { api } from '../services/api';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('emosense_user');
    try {
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem('emosense_token'));
  const [loading, setLoading] = useState(true);
  const [isAdmin, setIsAdmin] = useState(false);

  const refreshAdminAccess = async () => {
    try {
      await api.getAdminOverview();
      setIsAdmin(true);
      return true;
    } catch (err) {
      setIsAdmin(false);
      if (err.status !== 403) {
        console.warn('Administrator access verification failed:', err.message);
      }
      return false;
    }
  };

  useEffect(() => {
    const verifyUser = async () => {
      const storedToken = localStorage.getItem('emosense_token');
      if (storedToken) {
        try {
          const freshUser = await api.getMe();
          setUser(freshUser);
          localStorage.setItem('emosense_user', JSON.stringify(freshUser));
          await refreshAdminAccess();
        } catch (err) {
          console.warn('Session verification failed:', err.message);
          logout();
        }
      }
      setLoading(false);
    };

    verifyUser();

    const handleUnauthorized = () => {
      logout();
    };

    window.addEventListener('auth:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('auth:unauthorized', handleUnauthorized);
  }, []);

  const login = async (email, password) => {
    const data = await api.login({ email, password });
    localStorage.setItem('emosense_token', data.access_token);
    localStorage.setItem('emosense_user', JSON.stringify(data.user));
    setToken(data.access_token);
    setUser(data.user);
    await refreshAdminAccess();
    return data;
  };

  const register = async (formData) => {
    const data = await api.register(formData);
    localStorage.setItem('emosense_token', data.access_token);
    localStorage.setItem('emosense_user', JSON.stringify(data.user));
    setToken(data.access_token);
    setUser(data.user);
    await refreshAdminAccess();
    return data;
  };

  const logout = () => {
    localStorage.removeItem('emosense_token');
    localStorage.removeItem('emosense_user');
    setToken(null);
    setUser(null);
    setIsAdmin(false);
  };

  return (
    <AuthContext.Provider value={{
      user,
      token,
      isAuthenticated: !!token,
      isAdmin,
      loading,
      login,
      register,
      logout,
      refreshAdminAccess,
    }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
